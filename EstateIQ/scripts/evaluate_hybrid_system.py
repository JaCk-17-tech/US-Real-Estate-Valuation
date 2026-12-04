"""Validation-based hybrid weighting (ML + Comparable Sales + Local Trend) and
strict chronological evaluation including % within 5%, 10%, and 15%.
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
from sklearn.metrics import (
    mean_absolute_error,
    median_absolute_error,
    r2_score,
    root_mean_squared_error,
)

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.comps_engine import compute_local_time_trends, find_king_county_comps
from modules.feature_engineering import AMES_CATEGORICAL_FEATURES, AMES_NUMERIC_FEATURES, engineer_ames_features
from modules.preprocessing import clean_ames
from scripts.train_modern_models import (
    MODERN_KC_CATEGORICAL,
    MODERN_KC_NUMERIC,
    attach_local_ppsf_reference,
    engineer_modern_kc_features,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.hybrid_eval")

PROCESSED_DIR = BASE_DIR / "data" / "processed"
EXTRACTED_DIR = PROCESSED_DIR / "extracted"
MODELS_DIR = BASE_DIR / "models"
OUTPUTS_DIR = BASE_DIR / "outputs"


def _full_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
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


def _batch_comps_estimate(
    eval_df: pd.DataFrame,
    ref_sales: pd.DataFrame,
    trends: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute comparable-sales estimates for a batch of properties using strictly prior sales."""
    zip_groups = {str(k): g for k, g in ref_sales.groupby("zipcode")}
    est_arr = np.full(len(eval_df), np.nan, dtype=float)
    cnt_arr = np.zeros(len(eval_df), dtype=int)
    as_of = ref_sales["sale_date"].max()

    for i, (_, row) in enumerate(eval_df.iterrows()):
        zc = str(row["zipcode"])
        pool = zip_groups.get(zc)
        if pool is None or len(pool) == 0:
            continue
        res = find_king_county_comps(
            subject=row.to_dict(),
            sales_df=pool,
            as_of_date=as_of,
            trends=trends,
            max_comps=5,
            min_similarity=48.0,
        )
        if res["comp_estimate"] is not None:
            est_arr[i] = res["comp_estimate"]
            cnt_arr[i] = res["comp_count"]

    return est_arr, cnt_arr


def evaluate_king_county_hybrid() -> dict[str, Any]:
    logger.info("Loading 2022-2026 King County data & trained model...")
    df = pd.read_pickle(PROCESSED_DIR / "king_county_modern_2022_2026.pkl")
    df = engineer_modern_kc_features(df)

    train_raw = df[df["sale_year"] <= 2024].copy()
    val_raw = df[df["sale_year"] == 2025].copy()
    test_raw = df[df["sale_year"] == 2026].copy()

    # Load model & evaluate strictly out-of-time using 2022-2024 trained pipeline?
    # Note: king_county_model.pkl was refit on full data after validation; for strict leak-free
    # validation/test comparison, we fit a clean 2022-2024 clone here so 2025 & 2026 remain untouched!
    from sklearn.base import clone

    prod_pipe = joblib.load(MODELS_DIR / "king_county_model.pkl")
    eval_pipe = clone(prod_pipe)

    train_df = attach_local_ppsf_reference(train_raw, train_raw[train_raw["sale_year"] <= 2023])
    val_df = attach_local_ppsf_reference(val_raw, train_raw)
    train_val_raw = pd.concat([train_raw, val_raw], ignore_index=True)
    test_df = attach_local_ppsf_reference(test_raw, train_val_raw)

    feat_cols = MODERN_KC_NUMERIC + MODERN_KC_CATEGORICAL
    logger.info("Fitting strict 2022-2024 evaluation clone...")
    eval_pipe.fit(train_df[feat_cols], train_df["price"].values)

    # 1. Optimize blending weight on 2025 Validation sample (2,500 rows)
    val_sample = val_df.sample(min(2500, len(val_df)), random_state=42).reset_index(drop=True)
    val_ml = eval_pipe.predict(val_sample[feat_cols])
    val_trends = compute_local_time_trends(train_raw, reference_date=train_raw["sale_date"].max())
    val_comps, val_cnt = _batch_comps_estimate(val_sample, train_raw, val_trends)

    best_w_ml = 1.0
    best_w10 = -1.0
    for w_ml in [1.0, 0.85, 0.75, 0.70, 0.65, 0.60, 0.50, 0.40]:
        blended = np.where(
            (val_cnt >= 3) & np.isfinite(val_comps),
            w_ml * val_ml + (1.0 - w_ml) * val_comps,
            val_ml,
        )
        m = _full_metrics(val_sample["price"].values, blended)
        if m["within_10_pct"] > best_w10:
            best_w10 = m["within_10_pct"]
            best_w_ml = w_ml

    logger.info("Optimal 2025 Validation blend: w_ml=%.2f, w_comps=%.2f (within_10_pct=%.2f%%)",
                best_w_ml, 1.0 - best_w_ml, best_w10)

    # 2. Evaluate once on untouched 2026 Final Test Set (3,000 stratified/random sample for comps + full ML)
    test_sample = test_df.sample(min(3000, len(test_df)), random_state=42).reset_index(drop=True)
    test_ml = eval_pipe.predict(test_sample[feat_cols])
    test_trends = compute_local_time_trends(train_val_raw, reference_date=train_val_raw["sale_date"].max())
    test_comps, test_cnt = _batch_comps_estimate(test_sample, train_val_raw, test_trends)

    test_hybrid = np.where(
        (test_cnt >= 3) & np.isfinite(test_comps),
        best_w_ml * test_ml + (1.0 - best_w_ml) * test_comps,
        test_ml,
    )

    y_test = test_sample["price"].values
    ml_metrics = _full_metrics(y_test, test_ml)
    hybrid_metrics = _full_metrics(y_test, test_hybrid)

    valid_comps_mask = np.isfinite(test_comps)
    comps_only_metrics = (
        _full_metrics(y_test[valid_comps_mask], test_comps[valid_comps_mask])
        if valid_comps_mask.any()
        else {}
    )

    # Measure empirical 10th-90th uncertainty band on hybrid predictions
    rel_resid = (y_test - np.maximum(test_hybrid, 10_000.0)) / np.maximum(test_hybrid, 10_000.0)
    rel_low, rel_high = np.quantile(rel_resid, [0.10, 0.90])

    # Segmented metrics by Price Range and Top ZIPs on untouched 2026 test sample
    test_sample["hybrid_pred"] = np.maximum(test_hybrid, 10_000.0)
    test_sample["ape"] = np.abs(y_test - test_sample["hybrid_pred"]) / y_test * 100.0
    test_sample["abs_err"] = np.abs(y_test - test_sample["hybrid_pred"])

    price_bins = [0, 750_000, 1_250_000, 2_000_000, 20_000_000]
    price_labels = ["< $750K", "$750K–$1.25M", "$1.25M–$2M", "> $2M"]
    test_sample["price_bucket"] = pd.cut(test_sample["price"], bins=price_bins, labels=price_labels)

    by_price = []
    for lbl in price_labels:
        sub = test_sample[test_sample["price_bucket"] == lbl]
        if len(sub) > 0:
            by_price.append({
                "segment": lbl,
                "count": int(len(sub)),
                "mae": round(float(sub["abs_err"].mean()), 2),
                "mdape_pct": round(float(sub["ape"].median()), 2),
                "within_10_pct": round(float((sub["ape"] <= 10.0).mean() * 100.0), 2),
            })

    by_zip = []
    for zc in test_sample["zipcode"].value_counts().head(6).index:
        sub = test_sample[test_sample["zipcode"] == zc]
        by_zip.append({
            "zipcode": str(zc),
            "count": int(len(sub)),
            "mae": round(float(sub["abs_err"].mean()), 2),
            "mdape_pct": round(float(sub["ape"].median()), 2),
            "within_10_pct": round(float((sub["ape"] <= 10.0).mean() * 100.0), 2),
        })

    # Also compute Ames 2010 untouched test metrics including within 5/10/15%
    df_ames = engineer_ames_features(clean_ames(pd.read_csv(EXTRACTED_DIR / "AmesHousing.csv")))
    ames_train = df_ames[df_ames["Yr Sold"] <= 2009]
    ames_test = df_ames[df_ames["Yr Sold"] == 2010]
    ames_pipe = clone(joblib.load(MODELS_DIR / "ames_model.pkl"))
    ames_feat = AMES_NUMERIC_FEATURES + AMES_CATEGORICAL_FEATURES
    ames_pipe.fit(ames_train[ames_feat], ames_train["SalePrice"].astype(float).values)
    ames_pred = ames_pipe.predict(ames_test[ames_feat])
    ames_metrics = _full_metrics(ames_test["SalePrice"].astype(float).values, ames_pred)

    # Save trends & optimal weights for production inference
    with open(MODELS_DIR / "king_county_trends.json", "w", encoding="utf-8") as f:
        full_trends = compute_local_time_trends(df)
        full_trends["optimal_w_ml"] = best_w_ml
        full_trends["optimal_w_comps"] = round(1.0 - best_w_ml, 2)
        json.dump(full_trends, f, indent=2)

    # Update model_metadata.json with full hybrid metrics & within 5/10/15%
    meta_path = MODELS_DIR / "model_metadata.json"
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    meta["king_county"]["hybrid_weights"] = {"w_ml": best_w_ml, "w_comps": round(1.0 - best_w_ml, 2)}
    meta["king_county"]["best_metrics"] = hybrid_metrics
    meta["king_county"]["ml_only_metrics"] = ml_metrics
    meta["king_county"]["comps_only_metrics"] = comps_only_metrics
    meta["king_county"]["prediction_interval"]["rel_low_pct"] = round(float(rel_low), 4)
    meta["king_county"]["prediction_interval"]["rel_high_pct"] = round(float(rel_high), 4)
    meta["king_county"]["hybrid_segmented"] = {"by_price": by_price, "by_zip": by_zip}

    meta["ames"]["best_metrics"] = ames_metrics

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    report = {
        "king_county_2026_test": {
            "sample_size": int(len(test_sample)),
            "comps_coverage_pct": round(float(valid_comps_mask.mean() * 100.0), 2),
            "optimal_weights": {"w_ml": best_w_ml, "w_comps": round(1.0 - best_w_ml, 2)},
            "ml_only": ml_metrics,
            "comps_only": comps_only_metrics,
            "hybrid": hybrid_metrics,
            "by_price": by_price,
            "by_zip": by_zip,
        },
        "ames_2010_test": ames_metrics,
    }
    with open(OUTPUTS_DIR / "hybrid_validation_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info("KC 2026 ML-Only: %s", ml_metrics)
    logger.info("KC 2026 Comps-Only: %s", comps_only_metrics)
    logger.info("KC 2026 Hybrid: %s", hybrid_metrics)
    logger.info("Ames 2010 Test: %s", ames_metrics)
    return report


if __name__ == "__main__":
    evaluate_king_county_hybrid()
