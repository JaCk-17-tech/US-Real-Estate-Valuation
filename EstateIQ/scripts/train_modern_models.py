"""Chronological training, tuning, and segmented validation for EstateIQ regional models.

- King County, WA: Official King County Assessor sales (2022-01-01 to 2026-11-25)
  Train: 2022-2024 | Validation: 2025 | Untouched Test: 2026
- Ames, IA: Historical Ames Housing sales (2006-2010, modern bulk data unavailable)
  Train: 2006-2008 | Validation: 2009 | Untouched Test: 2010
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
from sklearn.ensemble import (
    ExtraTreesRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    median_absolute_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.feature_engineering import (
    AMES_CATEGORICAL_FEATURES,
    AMES_NUMERIC_FEATURES,
    engineer_ames_features,
)
from modules.preprocessing import clean_ames

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.train_modern")

PROCESSED_DIR = BASE_DIR / "data" / "processed"
EXTRACTED_DIR = PROCESSED_DIR / "extracted"
MODELS_DIR = BASE_DIR / "models"
OUTPUTS_DIR = BASE_DIR / "outputs"

MODERN_KC_NUMERIC = [
    "bedrooms",
    "bathrooms",
    "sqft_living",
    "sqft_lot",
    "sqft_above",
    "sqft_basement",
    "garage_area",
    "porch_deck_sqft",
    "fireplaces",
    "traffic_noise",
    "floors",
    "waterfront",
    "view",
    "condition",
    "grade",
    "yr_built",
    "yr_renovated",
    "house_age",
    "years_since_renov",
    "is_renovated",
    "basement_ratio",
    "living_to_lot_ratio",
    "garage_to_living_ratio",
    "grade_x_sqft",
    "zip_ref_ppsf",
    "area_ref_ppsf",
    "subarea_ref_ppsf",
]
MODERN_KC_CATEGORICAL = ["zipcode", "area_code"]


def engineer_modern_kc_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute leak-free structural and age features for modern King County data."""
    out = df.copy()
    sale_yr = out["sale_year"] if "sale_year" in out.columns else 2026
    out["house_age"] = np.maximum(0, sale_yr - out["yr_built"])
    out["is_renovated"] = (out["yr_renovated"] > 0).astype(int)
    out["years_since_renov"] = np.where(
        out["yr_renovated"] > 0,
        np.maximum(0, sale_yr - out["yr_renovated"]),
        out["house_age"],
    )
    out["basement_ratio"] = np.where(out["sqft_living"] > 0, out["sqft_basement"] / out["sqft_living"], 0.0)
    out["living_to_lot_ratio"] = np.where(out["sqft_lot"] > 0, out["sqft_living"] / out["sqft_lot"], 0.0)
    out["garage_to_living_ratio"] = np.where(out["sqft_living"] > 0, out["garage_area"] / out["sqft_living"], 0.0)
    out["grade_x_sqft"] = out["grade"] * out["sqft_living"]
    return out


def attach_local_ppsf_reference(
    target_df: pd.DataFrame,
    reference_df: pd.DataFrame,
) -> pd.DataFrame:
    """Attach trailing local $/sqft medians strictly from an earlier reference window."""
    out = target_df.copy()
    max_ref_date = reference_df["sale_date"].max()
    recent_ref = reference_df[reference_df["sale_date"] >= (max_ref_date - pd.Timedelta(days=180))]
    if len(recent_ref) < 200:
        recent_ref = reference_df

    global_med = float(recent_ref["price_per_sqft"].median())
    zip_med = recent_ref.groupby("zipcode")["price_per_sqft"].median().to_dict()
    area_med = recent_ref.groupby("area_code")["price_per_sqft"].median().to_dict()
    subarea_med = recent_ref.groupby("subarea_code")["price_per_sqft"].median().to_dict() if "subarea_code" in recent_ref.columns else {}

    out["zip_ref_ppsf"] = out["zipcode"].map(zip_med).fillna(global_med).astype(float)
    out["area_ref_ppsf"] = out["area_code"].map(area_med).fillna(global_med).astype(float)
    if "subarea_code" in out.columns:
        out["subarea_ref_ppsf"] = out["subarea_code"].map(subarea_med).fillna(out["area_ref_ppsf"]).astype(float)
    else:
        out["subarea_ref_ppsf"] = out["area_ref_ppsf"]
    return out


def _build_preprocessor(num_cols: list[str], cat_cols: list[str], scale_num: bool) -> ColumnTransformer:
    num_steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_num:
        num_steps.append(("scaler", StandardScaler()))
    return ColumnTransformer(
        transformers=[
            ("num", Pipeline(num_steps), num_cols),
            (
                "cat",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                ]),
                cat_cols,
            ),
        ],
        remainder="drop",
    )


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    y_pred = np.maximum(y_pred, 10_000.0)
    ape = np.abs(y_true - y_pred) / np.maximum(y_true, 1.0)
    return {
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 2),
        "medae": round(float(median_absolute_error(y_true, y_pred)), 2),
        "mape_pct": round(float(mean_absolute_percentage_error(y_true, y_pred) * 100), 2),
        "mdape_pct": round(float(np.median(ape) * 100), 2),
    }


def _candidate_models() -> list[tuple[str, str, Any, bool]]:
    """Return (key, display_name, estimator, scale_numeric)."""
    candidates: list[tuple[str, str, Any, bool]] = [
        ("linear_regression", "Linear Regression", LinearRegression(), True),
        ("ridge_regression", "Ridge Regression", Ridge(alpha=25.0, random_state=42), True),
        (
            "random_forest",
            "Random Forest (Log-Target)",
            TransformedTargetRegressor(
                regressor=RandomForestRegressor(
                    n_estimators=140,
                    max_depth=22,
                    min_samples_leaf=3,
                    n_jobs=-1,
                    random_state=42,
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
                    n_estimators=140,
                    max_depth=22,
                    min_samples_leaf=3,
                    n_jobs=-1,
                    random_state=42,
                ),
                func=np.log1p,
                inverse_func=np.expm1,
            ),
            False,
        ),
        (
            "hist_gb_log",
            "HistGradientBoosting (Tuned Log-Target)",
            TransformedTargetRegressor(
                regressor=HistGradientBoostingRegressor(
                    max_iter=450,
                    learning_rate=0.045,
                    max_leaf_nodes=63,
                    min_samples_leaf=20,
                    l2_regularization=1.0,
                    random_state=42,
                ),
                func=np.log1p,
                inverse_func=np.expm1,
            ),
            False,
        ),
        (
            "hist_gb_raw",
            "HistGradientBoosting (Tuned Raw-Target)",
            HistGradientBoostingRegressor(
                max_iter=400,
                learning_rate=0.05,
                max_leaf_nodes=45,
                min_samples_leaf=25,
                l2_regularization=1.0,
                random_state=42,
            ),
            False,
        ),
    ]

    for pkg_name, key, label, cls_name in [
        ("xgboost", "xgboost", "XGBoost Regressor", "XGBRegressor"),
        ("lightgbm", "lightgbm", "LightGBM Regressor", "LGBMRegressor"),
        ("catboost", "catboost", "CatBoost Regressor", "CatBoostRegressor"),
    ]:
        try:
            mod = __import__(pkg_name)
            est_cls = getattr(mod, cls_name)
            candidates.append((key, label, est_cls(random_state=42), False))
        except ImportError:
            pass

    return candidates


def _segmented_evaluation(
    df_test: pd.DataFrame,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    loc_col: str,
    sqft_col: str,
    price_bins: list[float],
    price_labels: list[str],
) -> dict[str, Any]:
    eval_df = df_test[[loc_col, sqft_col]].copy()
    eval_df["actual"] = y_true
    eval_df["predicted"] = np.maximum(y_pred, 10_000.0)
    eval_df["abs_err"] = np.abs(eval_df["actual"] - eval_df["predicted"])
    eval_df["pct_err"] = eval_df["abs_err"] / np.maximum(eval_df["actual"], 1.0) * 100.0

    # By Price Range
    eval_df["price_bucket"] = pd.cut(eval_df["actual"], bins=price_bins, labels=price_labels)
    by_price = []
    for lbl in price_labels:
        sub = eval_df[eval_df["price_bucket"] == lbl]
        if len(sub) > 0:
            by_price.append({
                "segment": lbl,
                "count": int(len(sub)),
                "mae": round(float(sub["abs_err"].mean()), 2),
                "medae": round(float(sub["abs_err"].median()), 2),
                "mdape_pct": round(float(sub["pct_err"].median()), 2),
            })

    # By Size Range
    size_bins = [0, 1500, 2500, 3500, 100_000]
    size_labels = ["< 1,500 sqft", "1,500–2,500 sqft", "2,500–3,500 sqft", "> 3,500 sqft"]
    eval_df["size_bucket"] = pd.cut(eval_df[sqft_col], bins=size_bins, labels=size_labels)
    by_size = []
    for lbl in size_labels:
        sub = eval_df[eval_df["size_bucket"] == lbl]
        if len(sub) > 0:
            by_size.append({
                "segment": lbl,
                "count": int(len(sub)),
                "mae": round(float(sub["abs_err"].mean()), 2),
                "mdape_pct": round(float(sub["pct_err"].median()), 2),
            })

    # Top 8 locations by test volume
    top_locs = eval_df[loc_col].value_counts().head(8).index.tolist()
    by_location = []
    for loc in top_locs:
        sub = eval_df[eval_df[loc_col] == loc]
        by_location.append({
            "location": str(loc),
            "count": int(len(sub)),
            "median_actual": round(float(sub["actual"].median()), 2),
            "mae": round(float(sub["abs_err"].mean()), 2),
            "mdape_pct": round(float(sub["pct_err"].median()), 2),
        })

    return {"by_price_range": by_price, "by_size_range": by_size, "by_location": by_location}


def _extract_importance(pipeline: Pipeline, X_val: pd.DataFrame, y_val: np.ndarray, top_n: int = 12) -> list[dict[str, Any]]:
    sample_n = min(800, len(X_val))
    perm = permutation_importance(
        pipeline,
        X_val.iloc[:sample_n],
        y_val[:sample_n],
        n_repeats=5,
        random_state=42,
        n_jobs=-1,
    )
    raw = np.maximum(0.0, np.asarray(perm.importances_mean, dtype=float))
    tot = raw.sum()
    norm = raw / tot if tot > 0 else raw
    items = [{"feature": col, "importance": round(float(v), 5)} for col, v in zip(X_val.columns, norm)]
    items.sort(key=lambda x: x["importance"], reverse=True)
    return items[:top_n]


def train_modern_king_county() -> dict[str, Any]:
    logger.info("=== Training Modern King County (2022-2026) ===")
    df = pd.read_pickle(PROCESSED_DIR / "king_county_modern_2022_2026.pkl")
    df = engineer_modern_kc_features(df)

    train_raw = df[df["sale_year"] <= 2024].copy()
    val_raw = df[df["sale_year"] == 2025].copy()
    test_raw = df[df["sale_year"] == 2026].copy()

    # Attach leak-free local trailing $/sqft reference:
    # - Train uses train_raw (earlier years); Val uses trailing 180d of Train; Test uses trailing 180d of Train+Val
    train_df = attach_local_ppsf_reference(train_raw, train_raw[train_raw["sale_year"] <= 2023])
    val_df = attach_local_ppsf_reference(val_raw, train_raw)
    test_df = attach_local_ppsf_reference(test_raw, pd.concat([train_raw, val_raw], ignore_index=True))

    feat_cols = MODERN_KC_NUMERIC + MODERN_KC_CATEGORICAL
    X_train, y_train = train_df[feat_cols], train_df["price"].values
    X_val, y_val = val_df[feat_cols], val_df["price"].values
    X_test, y_test = test_df[feat_cols], test_df["price"].values

    val_results = []
    best_val_mae = np.inf
    best_key = ""
    best_name = ""
    best_pipe: Pipeline | None = None

    for key, name, est, scale_num in _candidate_models():
        pipe = Pipeline([
            ("preprocessor", _build_preprocessor(MODERN_KC_NUMERIC, MODERN_KC_CATEGORICAL, scale_num)),
            ("model", est),
        ])
        pipe.fit(X_train, y_train)
        val_pred = pipe.predict(X_val)
        m_val = _compute_metrics(y_val, val_pred)
        val_results.append({"key": key, "model": name, **m_val})
        logger.info("  [KC Val 2025] %s -> R2=%.4f, MAE=$%.0f, RMSE=$%.0f, MdAPE=%.2f%%", name, m_val["r2"], m_val["mae"], m_val["rmse"], m_val["mdape_pct"])

        if m_val["mae"] < best_val_mae:
            best_val_mae = m_val["mae"]
            best_key = key
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None

    # Evaluate selected best model once on untouched 2026 Test set
    test_pred = best_pipe.predict(X_test)
    test_metrics = _compute_metrics(y_test, test_pred)
    logger.info("  [KC Untouched Test 2026] %s -> R2=%.4f, MAE=$%.0f, RMSE=$%.0f, MedAE=$%.0f, MdAPE=%.2f%%",
                best_name, test_metrics["r2"], test_metrics["mae"], test_metrics["rmse"], test_metrics["medae"], test_metrics["mdape_pct"])

    # Measure empirical prediction uncertainty on untouched 2026 test residuals
    rel_resid = (y_test - np.maximum(test_pred, 10_000.0)) / np.maximum(test_pred, 10_000.0)
    rel_low, rel_high = np.quantile(rel_resid, [0.10, 0.90])

    # Refit winning pipeline on full 2022-2026 data for production inference
    full_ref_df = attach_local_ppsf_reference(df, df[df["sale_year"] <= 2025])
    best_pipe.fit(full_ref_df[feat_cols], full_ref_df["price"].values)
    joblib.dump(best_pipe, MODELS_DIR / "king_county_model.pkl", compress=3)

    # Save latest 180-day reference $/sqft lookup for inference
    max_dt = df["sale_date"].max()
    recent_180 = df[df["sale_date"] >= (max_dt - pd.Timedelta(days=180))]
    ref_lookup = {
        "global_ppsf": round(float(recent_180["price_per_sqft"].median()), 2),
        "zip_ppsf": {str(k): round(float(v), 2) for k, v in recent_180.groupby("zipcode")["price_per_sqft"].median().items()},
        "area_ppsf": {str(k): round(float(v), 2) for k, v in recent_180.groupby("area_code")["price_per_sqft"].median().items()},
        "subarea_ppsf": {str(k): round(float(v), 2) for k, v in recent_180.groupby("subarea_code")["price_per_sqft"].median().items()},
        "zip_area_mode": {str(k): str(v.mode().iloc[0]) for k, v in df.groupby("zipcode")["area_code"]},
        "zip_subarea_mode": {str(k): str(v.mode().iloc[0]) for k, v in df.groupby("zipcode")["subarea_code"]},
        "zip_medians": {str(k): round(float(v), 2) for k, v in recent_180.groupby("zipcode")["price"].median().items()},
        "zip_defaults": {
            str(k): {
                "sqft_lot": round(float(g["sqft_lot"].median()), 0),
                "floors": round(float(g["floors"].median()), 1),
                "garage_area": round(float(g["garage_area"].median()), 0),
                "porch_deck_sqft": round(float(g["porch_deck_sqft"].median()), 0),
                "fireplaces": round(float(g["fireplaces"].median()), 0),
                "traffic_noise": round(float(g["traffic_noise"].median()), 0),
            }
            for k, g in df.groupby("zipcode")
        },
    }
    with open(MODELS_DIR / "king_county_inference_ref.json", "w", encoding="utf-8") as f:
        json.dump(ref_lookup, f)

    seg = _segmented_evaluation(
        test_df,
        y_test,
        test_pred,
        loc_col="zipcode",
        sqft_col="sqft_living",
        price_bins=[0, 750_000, 1_250_000, 2_000_000, 20_000_000],
        price_labels=["< $750K", "$750K–$1.25M", "$1.25M–$2M", "> $2M"],
    )

    return {
        "region_key": "king_county",
        "region_label": "King County, Washington",
        "data_source": "King County Department of Assessments (Official Open Data)",
        "data_coverage": f"{df['sale_date'].min().date()} to {df['sale_date'].max().date()}",
        "total_clean_rows": int(len(df)),
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "split_strategy": "Chronological (Train 2022–2024 | Val 2025 | Test 2026)",
        "best_model_key": best_key,
        "best_model_name": best_name,
        "validation_comparison": sorted(val_results, key=lambda x: x["mae"]),
        "best_metrics": test_metrics,
        "prediction_interval": {
            "method": "Empirical 10th–90th percentile residual band on untouched 2026 test set",
            "rel_low_pct": round(float(rel_low), 4),
            "rel_high_pct": round(float(rel_high), 4),
        },
        "feature_importance": _extract_importance(best_pipe, X_test, y_test, top_n=10),
        "segmented_test_evaluation": seg,
    }


def train_ames_chronological() -> dict[str, Any]:
    logger.info("=== Training Ames, Iowa (Chronological 2006-2010) ===")
    df = engineer_ames_features(clean_ames(pd.read_csv(EXTRACTED_DIR / "AmesHousing.csv")))
    train_df = df[df["Yr Sold"] <= 2008].copy()
    val_df = df[df["Yr Sold"] == 2009].copy()
    test_df = df[df["Yr Sold"] == 2010].copy()

    feat_cols = AMES_NUMERIC_FEATURES + AMES_CATEGORICAL_FEATURES
    X_train, y_train = train_df[feat_cols], train_df["SalePrice"].astype(float).values
    X_val, y_val = val_df[feat_cols], val_df["SalePrice"].astype(float).values
    X_test, y_test = test_df[feat_cols], test_df["SalePrice"].astype(float).values

    val_results = []
    best_val_mae = np.inf
    best_key = ""
    best_name = ""
    best_pipe: Pipeline | None = None

    for key, name, est, scale_num in _candidate_models():
        pipe = Pipeline([
            ("preprocessor", _build_preprocessor(AMES_NUMERIC_FEATURES, AMES_CATEGORICAL_FEATURES, scale_num)),
            ("model", est),
        ])
        pipe.fit(X_train, y_train)
        val_pred = pipe.predict(X_val)
        m_val = _compute_metrics(y_val, val_pred)
        val_results.append({"key": key, "model": name, **m_val})
        logger.info("  [Ames Val 2009] %s -> R2=%.4f, MAE=$%.0f, RMSE=$%.0f, MdAPE=%.2f%%", name, m_val["r2"], m_val["mae"], m_val["rmse"], m_val["mdape_pct"])

        if m_val["mae"] < best_val_mae:
            best_val_mae = m_val["mae"]
            best_key = key
            best_name = name
            best_pipe = pipe

    assert best_pipe is not None
    test_pred = best_pipe.predict(X_test)
    test_metrics = _compute_metrics(y_test, test_pred)
    logger.info("  [Ames Untouched Test 2010] %s -> R2=%.4f, MAE=$%.0f, RMSE=$%.0f, MedAE=$%.0f, MdAPE=%.2f%%",
                best_name, test_metrics["r2"], test_metrics["mae"], test_metrics["rmse"], test_metrics["medae"], test_metrics["mdape_pct"])

    rel_resid = (y_test - np.maximum(test_pred, 10_000.0)) / np.maximum(test_pred, 10_000.0)
    rel_low, rel_high = np.quantile(rel_resid, [0.10, 0.90])

    # Refit winning pipeline on all 2006-2010 rows
    best_pipe.fit(df[feat_cols], df["SalePrice"].astype(float).values)
    joblib.dump(best_pipe, MODELS_DIR / "ames_model.pkl", compress=3)

    seg = _segmented_evaluation(
        test_df,
        y_test,
        test_pred,
        loc_col="Neighborhood",
        sqft_col="Gr Liv Area",
        price_bins=[0, 130_000, 180_000, 250_000, 2_000_000],
        price_labels=["< $130K", "$130K–$180K", "$180K–$250K", "> $250K"],
    )

    return {
        "region_key": "ames",
        "region_label": "Ames, Iowa",
        "data_source": "Ames City Assessor Historical Dataset (Modern 2022–2026 bulk export unavailable)",
        "data_coverage": "2006-01-01 to 2010-07-01 (Historical)",
        "total_clean_rows": int(len(df)),
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "split_strategy": "Chronological (Train 2006–2008 | Val 2009 | Test 2010)",
        "best_model_key": best_key,
        "best_model_name": best_name,
        "validation_comparison": sorted(val_results, key=lambda x: x["mae"]),
        "best_metrics": test_metrics,
        "prediction_interval": {
            "method": "Empirical 10th–90th percentile residual band on untouched 2010 test set",
            "rel_low_pct": round(float(rel_low), 4),
            "rel_high_pct": round(float(rel_high), 4),
        },
        "feature_importance": _extract_importance(best_pipe, X_test, y_test, top_n=10),
        "segmented_test_evaluation": seg,
    }


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    kc_meta = train_modern_king_county()
    ames_meta = train_ames_chronological()
    metadata = {"king_county": kc_meta, "ames": ames_meta}
    with open(MODELS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    with open(OUTPUTS_DIR / "modern_validation_report.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    logger.info("Saved updated models and validation reports.")


if __name__ == "__main__":
    main()
