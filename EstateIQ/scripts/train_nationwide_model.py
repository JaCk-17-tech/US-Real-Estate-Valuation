"""Train and chronologically validate the Nationwide Base Valuation Model (50 States + DC).

Strictly uses completed-sale records (status == 'sold' with prev_sold_date),
never asking/listing prices, and evaluates independently per state on an
untouched chronological test set.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, median_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.data_loader import US_STATE_ABBREV

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.train_nationwide")

PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
OUTPUTS_DIR = BASE_DIR / "outputs"
FIFTY_STATES_DC = {k for k, v in US_STATE_ABBREV.items() if v not in {"PR", "VI", "GU"}}

NW_NUMERIC = [
    "bed",
    "bath",
    "house_size",
    "acre_lot",
    "log_house_size",
    "log_acre_lot",
    "bath_per_bed",
    "zip_ref_ppsf",
    "state_ref_ppsf",
]
NW_CATEGORICAL = ["state"]


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_pred = np.maximum(y_pred, 10_000.0)
    ape = np.abs(y_true - y_pred) / np.maximum(y_true, 1.0) * 100.0
    return {
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 2),
        "medae": round(float(median_absolute_error(y_true, y_pred)), 2),
        "mdape_pct": round(float(np.median(ape)), 2),
        "within_5_pct": round(float((ape <= 5.0).mean() * 100.0), 2),
        "within_10_pct": round(float((ape <= 10.0).mean() * 100.0), 2),
        "within_15_pct": round(float((ape <= 15.0).mean() * 100.0), 2),
    }


def _engineer_nw_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["log_house_size"] = np.log1p(out["house_size"].astype(float))
    out["log_acre_lot"] = np.log1p(out["acre_lot"].fillna(0.2).clip(lower=0.0).astype(float))
    out["bath_per_bed"] = out["bath"].astype(float) / np.maximum(out["bed"].astype(float), 1.0)
    return out


def _attach_ppsf_lookup(df: pd.DataFrame, ref_df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    global_med = float(ref_df["price_per_sqft"].median())
    state_med = ref_df.groupby("state", observed=True)["price_per_sqft"].median().to_dict()
    zip_med = ref_df.groupby("zip_code", observed=True)["price_per_sqft"].median().to_dict()
    out["state_ref_ppsf"] = out["state"].astype(str).map(state_med).fillna(global_med).astype(float)
    out["zip_ref_ppsf"] = out["zip_code"].astype(str).map(zip_med).fillna(out["state_ref_ppsf"]).astype(float)
    return out


def train_nationwide() -> dict[str, Any]:
    logger.info("Loading USA Real Estate sold transactions...")
    df_all = pd.read_pickle(PROCESSED_DIR / "usa_listings_clean.pkl")
    sold = df_all[
        (df_all["status"] == "sold")
        & (df_all["state"].astype(str).isin(FIFTY_STATES_DC))
        & (df_all["prev_sold_date"].notna())
        & (df_all["price"].between(30_000, 10_000_000))
        & (df_all["house_size"].between(300, 15_000))
        & (df_all["bed"].between(1, 12))
        & (df_all["bath"].between(0.5, 10))
        & (df_all["zip_code"].notna())
    ].copy()

    sold["state"] = sold["state"].astype(str)
    sold["zip_code"] = sold["zip_code"].astype(str).str.zfill(5)
    sold["price_per_sqft"] = sold["price"].astype(float) / sold["house_size"].astype(float)
    sold = sold[(sold["price_per_sqft"] >= 30.0) & (sold["price_per_sqft"] <= 3_000.0)].copy()
    sold = _engineer_nw_features(sold)

    # Save cleaned nationwide sold records for comparable-sales search
    sold_keep = [
        "price", "price_per_sqft", "bed", "bath", "house_size", "acre_lot",
        "city", "state", "zip_code", "prev_sold_date",
    ]
    sold[sold_keep].to_pickle(PROCESSED_DIR / "nationwide_sold_clean.pkl")
    logger.info("Cleaned nationwide sold records: %d across %d states.", len(sold), sold["state"].nunique())

    # Chronological Split
    train_raw = sold[sold["prev_sold_date"] <= "2022-03-15"].copy()
    val_raw = sold[(sold["prev_sold_date"] > "2022-03-15") & (sold["prev_sold_date"] <= "2022-04-15")].copy()
    test_raw = sold[sold["prev_sold_date"] > "2022-04-15"].copy()

    logger.info("Chronological split -> Train: %d | Val: %d | Test: %d", len(train_raw), len(val_raw), len(test_raw))

    # Attach leak-free ZIP/State $/sqft references strictly from Train
    train_df = _attach_ppsf_lookup(train_raw, train_raw)
    val_df = _attach_ppsf_lookup(val_raw, train_raw)
    test_df = _attach_ppsf_lookup(test_raw, pd.concat([train_raw, val_raw], ignore_index=True))

    # Sample train/val for fast multi-model benchmarking while preserving full test evaluation
    tr_sub = train_df.sample(min(120_000, len(train_df)), random_state=42)
    va_sub = val_df.sample(min(40_000, len(val_df)), random_state=42)

    feat_cols = NW_NUMERIC + NW_CATEGORICAL
    X_tr, y_tr = tr_sub[feat_cols], tr_sub["price"].astype(float).values
    X_va, y_va = va_sub[feat_cols], va_sub["price"].astype(float).values
    X_te, y_te = test_df[feat_cols], test_df["price"].astype(float).values

    def _pre(scale: bool) -> ColumnTransformer:
        num_steps = [("imp", SimpleImputer(strategy="median"))]
        if scale:
            num_steps.append(("sc", StandardScaler()))
        return ColumnTransformer(
            [
                ("num", Pipeline(num_steps), NW_NUMERIC),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), NW_CATEGORICAL),
            ],
            remainder="drop",
        )

    candidates = [
        ("ridge", "Ridge Regression", Ridge(alpha=25.0, random_state=42), True),
        (
            "hist_gb",
            "HistGradientBoosting (Log-Target)",
            TransformedTargetRegressor(
                regressor=HistGradientBoostingRegressor(
                    max_iter=350, learning_rate=0.05, max_leaf_nodes=63, min_samples_leaf=30, random_state=42
                ),
                func=np.log1p,
                inverse_func=np.expm1,
            ),
            False,
        ),
        (
            "extra_trees",
            "Extra Trees (Log-Target)",
            TransformedTargetRegressor(
                regressor=ExtraTreesRegressor(
                    n_estimators=80, max_depth=20, min_samples_leaf=5, n_jobs=-1, random_state=42
                ),
                func=np.log1p,
                inverse_func=np.expm1,
            ),
            False,
        ),
        (
            "random_forest",
            "Random Forest (Log-Target)",
            TransformedTargetRegressor(
                regressor=RandomForestRegressor(
                    n_estimators=80, max_depth=20, min_samples_leaf=5, n_jobs=-1, random_state=42
                ),
                func=np.log1p,
                inverse_func=np.expm1,
            ),
            False,
        ),
    ]

    val_comp = []
    best_mae = np.inf
    best_name = ""
    best_pipe: Pipeline | None = None

    for key, name, est, sc in candidates:
        pipe = Pipeline([("pre", _pre(sc)), ("model", est)])
        pipe.fit(X_tr, y_tr)
        vp = pipe.predict(X_va)
        m = _metrics(y_va, vp)
        val_comp.append({"key": key, "model": name, **m})
        logger.info("  [NW Val] %s -> R2=%.4f, MAE=$%.0f, MdAPE=%.2f%%, W10=%.2f%%", name, m["r2"], m["mae"], m["mdape_pct"], m["within_10_pct"])
        if m["mae"] < best_mae:
            best_mae = m["mae"]
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None
    test_pred = best_pipe.predict(X_te)
    overall_test = _metrics(y_te, test_pred)
    logger.info("  [NW Untouched Test] %s -> %s", best_name, overall_test)

    # Per-state independent test evaluation
    test_eval_df = test_df[["state", "price"]].copy()
    test_eval_df["pred"] = np.maximum(test_pred, 10_000.0)

    with open(MODELS_DIR / "fhfa_state_factors.json", "r", encoding="utf-8") as f:
        fhfa_factors = json.load(f)

    state_counts_all = sold["state"].value_counts().to_dict()
    state_latest_dt = sold.groupby("state")["prev_sold_date"].max().dt.strftime("%Y-%m-%d").to_dict()

    coverage_registry: dict[str, Any] = {}
    for st in sorted(FIFTY_STATES_DC):
        sub = test_eval_df[test_eval_df["state"] == st]
        total_sold = int(state_counts_all.get(st, 0))
        fhfa = fhfa_factors.get(st)

        if len(sub) >= 100:
            st_m = _metrics(sub["price"].values, sub["pred"].values)
            tier = "tier_2_hpi_indexed" if (st_m["r2"] >= 0.45 and fhfa is not None) else "tier_3_insufficient"
        else:
            st_m = None
            tier = "tier_3_insufficient"

        # Washington King County has Tier 1 2022-2026 County Assessor coverage
        coverage_registry[st] = {
            "state": st,
            "tier": tier,
            "total_sold_records_2021_2022": total_sold,
            "test_records": int(len(sub)),
            "latest_sold_date": state_latest_dt.get(st),
            "fhfa_hpi_latest": fhfa["latest_period"] if fhfa else None,
            "fhfa_factor_2022_to_latest": fhfa["factor_2022_to_latest"] if fhfa else None,
            "test_metrics": st_m,
        }

    # Independent 2026 Cross-Check: Nationwide Base Model * FHFA WA HPI vs actual 2026 King County sales
    kc_2026 = pd.read_pickle(PROCESSED_DIR / "king_county_modern_2022_2026.pkl")
    kc_2026 = kc_2026[kc_2026["sale_year"] == 2026].sample(min(3000, len(kc_2026[kc_2026["sale_year"] == 2026])), random_state=42)
    kc_as_nw = pd.DataFrame({
        "bed": kc_2026["bedrooms"].values,
        "bath": kc_2026["bathrooms"].values,
        "house_size": kc_2026["sqft_living"].values,
        "acre_lot": (kc_2026["sqft_lot"].values / 43560.0),
        "state": "Washington",
        "zip_code": kc_2026["zipcode"].values,
    })
    kc_as_nw = _engineer_nw_features(kc_as_nw)
    kc_as_nw = _attach_ppsf_lookup(kc_as_nw, pd.concat([train_raw, val_raw], ignore_index=True))
    wa_factor = float(fhfa_factors["Washington"]["factor_2022_to_latest"])
    kc_nw_pred_2026 = best_pipe.predict(kc_as_nw[feat_cols]) * wa_factor
    kc_2026_crosscheck = _metrics(kc_2026["price"].values, kc_nw_pred_2026)
    logger.info("  [Independent 2026 WA Cross-Check: NW Base * FHFA WA HPI (%.4f)] -> %s", wa_factor, kc_2026_crosscheck)

    # Refit winning Nationwide Base Model on full clean sold dataset (up to 180k stratified/random sample) + save inference ref
    full_ref = _attach_ppsf_lookup(sold, sold)
    fit_sample = full_ref.sample(min(180_000, len(full_ref)), random_state=42)
    best_pipe.fit(fit_sample[feat_cols], fit_sample["price"].astype(float).values)
    joblib.dump(best_pipe, MODELS_DIR / "nationwide_base_model.pkl", compress=3)

    nw_ref_lookup = {
        "global_ppsf": round(float(sold["price_per_sqft"].median()), 2),
        "state_ppsf": {str(k): round(float(v), 2) for k, v in sold.groupby("state")["price_per_sqft"].median().items()},
        "zip_ppsf": {str(k): round(float(v), 2) for k, v in sold.groupby("zip_code")["price_per_sqft"].median().items()},
        "state_medians": {str(k): round(float(v), 2) for k, v in sold.groupby("state")["price"].median().items()},
    }
    with open(MODELS_DIR / "nationwide_inference_ref.json", "w", encoding="utf-8") as f:
        json.dump(nw_ref_lookup, f)

    rel_resid = (y_te - np.maximum(test_pred, 10_000.0)) / np.maximum(test_pred, 10_000.0)
    rel_low, rel_high = np.quantile(rel_resid, [0.10, 0.90])

    report = {
        "best_model_name": best_name,
        "total_clean_sold_records": int(len(sold)),
        "date_coverage": f"{sold['prev_sold_date'].min().date()} to {sold['prev_sold_date'].max().date()}",
        "validation_comparison": sorted(val_comp, key=lambda x: x["mae"]),
        "overall_untouched_test": overall_test,
        "wa_2026_hpi_crosscheck": kc_2026_crosscheck,
        "prediction_interval": {
            "rel_low_pct": round(float(rel_low), 4),
            "rel_high_pct": round(float(rel_high), 4),
        },
        "state_coverage_registry": coverage_registry,
    }
    with open(OUTPUTS_DIR / "nationwide_coverage_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    with open(MODELS_DIR / "nationwide_coverage_registry.json", "w", encoding="utf-8") as f:
        json.dump(coverage_registry, f, indent=2)

    logger.info("Saved nationwide_base_model.pkl and nationwide_coverage_report.json.")
    return report


if __name__ == "__main__":
    train_nationwide()
