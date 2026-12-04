"""Train, evaluate, compare, and persist regional ML valuation models for EstateIQ.

Trains separate regional models for:
1. King County, WA (historical completed sales)
2. Ames, IA (historical completed sales)

Models compared per region:
- Linear Regression
- Random Forest Regressor
- XGBoost Regressor (if installed)
- LightGBM Regressor (if installed)

All preprocessing (imputation, scaling, one-hot encoding) is encapsulated inside
scikit-learn Pipelines fit exclusively on the training split to prevent data leakage.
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
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

# Ensure EstateIQ root is on sys.path when executed directly
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.feature_engineering import (
    AMES_CATEGORICAL_FEATURES,
    AMES_NUMERIC_FEATURES,
    KC_CATEGORICAL_FEATURES,
    KC_NUMERIC_FEATURES,
    build_preprocessor,
    engineer_ames_features,
    engineer_king_county_features,
)
from modules.preprocessing import clean_ames, clean_king_county
from scripts.extract_data import extract_all

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.train")

EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"
MODELS_DIR = BASE_DIR / "models"


def _available_estimators() -> dict[str, tuple[str, Any, bool]]:
    """Return candidate estimators: (display_name, estimator, scale_numeric)."""
    estimators: dict[str, tuple[str, Any, bool]] = {
        "linear_regression": (
            "Linear Regression (Ridge)",
            Ridge(alpha=10.0, random_state=42),
            True,
        ),
        "random_forest": (
            "Random Forest Regressor",
            RandomForestRegressor(
                n_estimators=180,
                max_depth=20,
                min_samples_leaf=2,
                n_jobs=-1,
                random_state=42,
            ),
            False,
        ),
        "hist_gradient_boosting": (
            "HistGradientBoosting Regressor",
            HistGradientBoostingRegressor(
                max_iter=300,
                learning_rate=0.06,
                max_leaf_nodes=31,
                random_state=42,
            ),
            False,
        ),
    }

    try:
        from xgboost import XGBRegressor

        estimators["xgboost"] = (
            "XGBoost Regressor",
            XGBRegressor(
                n_estimators=300,
                learning_rate=0.06,
                max_depth=6,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=42,
                n_jobs=-1,
                verbosity=0,
            ),
            False,
        )
    except ImportError:
        logger.warning("XGBoost not installed; skipping XGBoost Regressor.")

    try:
        from lightgbm import LGBMRegressor

        estimators["lightgbm"] = (
            "LightGBM Regressor",
            LGBMRegressor(
                n_estimators=300,
                learning_rate=0.06,
                num_leaves=31,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=42,
                n_jobs=-1,
                verbose=-1,
            ),
            False,
        )
    except ImportError:
        logger.warning("LightGBM not installed; skipping LightGBM Regressor.")

    return estimators


def _extract_feature_importance(
    pipeline: Pipeline,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    top_n: int = 20,
) -> list[dict[str, Any]]:
    """Extract top feature importances or permutation importances from a fitted pipeline."""
    pre = pipeline.named_steps["preprocessor"]
    model = pipeline.named_steps["model"]
    feature_names = list(pre.get_feature_names_out())

    if hasattr(model, "feature_importances_"):
        raw_imp = np.asarray(model.feature_importances_, dtype=float)
        names = [name.replace("num__", "").replace("cat__", "") for name in feature_names]
    elif hasattr(model, "coef_"):
        raw_imp = np.abs(np.asarray(model.coef_, dtype=float))
        names = [name.replace("num__", "").replace("cat__", "") for name in feature_names]
    else:
        sample_n = min(600, len(X_test))
        perm = permutation_importance(
            pipeline,
            X_test.iloc[:sample_n],
            y_test[:sample_n],
            n_repeats=5,
            random_state=42,
            n_jobs=-1,
        )
        raw_imp = np.maximum(0.0, np.asarray(perm.importances_mean, dtype=float))
        names = list(X_test.columns)

    total = raw_imp.sum()
    norm_imp = raw_imp / total if total > 0 else raw_imp

    items = [
        {"feature": name, "importance": round(float(val), 5)}
        for name, val in zip(names, norm_imp)
    ]
    items.sort(key=lambda x: x["importance"], reverse=True)
    return items[:top_n]


def train_region_models(
    region_key: str,
    region_label: str,
    df: pd.DataFrame,
    target_col: str,
    numeric_features: list[str],
    categorical_features: list[str],
    model_filename: str,
) -> dict[str, Any]:
    """Train and evaluate all candidate models for a single regional dataset."""
    logger.info("Training models for %s (%d rows)...", region_label, len(df))

    X = df[numeric_features + categorical_features].copy()
    y = df[target_col].astype(float).values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    estimators = _available_estimators()
    comparison: list[dict[str, Any]] = []
    best_r2 = -np.inf
    best_pipeline: Pipeline | None = None
    best_key = ""
    best_name = ""
    best_preds: np.ndarray | None = None
    best_residuals: np.ndarray | None = None

    for key, (display_name, estimator, scale_num) in estimators.items():
        preprocessor = build_preprocessor(
            numeric_features=numeric_features,
            categorical_features=categorical_features,
            scale_numeric=scale_num,
        )
        pipe = Pipeline(steps=[("preprocessor", preprocessor), ("model", estimator)])
        pipe.fit(X_train, y_train)

        preds = pipe.predict(X_test)
        preds = np.maximum(preds, 1_000.0)
        r2 = float(r2_score(y_test, preds))
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(root_mean_squared_error(y_test, preds))

        comparison.append(
            {
                "key": key,
                "model": display_name,
                "r2": round(r2, 4),
                "mae": round(mae, 2),
                "rmse": round(rmse, 2),
            }
        )
        logger.info("  [%s] %s -> R2=%.4f, MAE=$%.0f, RMSE=$%.0f", region_key, display_name, r2, mae, rmse)

        if r2 > best_r2:
            best_r2 = r2
            best_pipeline = pipe
            best_key = key
            best_name = display_name
            best_preds = preds
            best_residuals = y_test - preds

    assert best_pipeline is not None and best_preds is not None and best_residuals is not None

    # Empirical residual quantiles for defensible prediction intervals
    q_low, q_high = np.quantile(best_residuals, [0.10, 0.90])
    rel_residuals = best_residuals / np.maximum(best_preds, 1.0)
    rel_low, rel_high = np.quantile(rel_residuals, [0.10, 0.90])

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODELS_DIR / model_filename
    joblib.dump(best_pipeline, model_path, compress=3)
    logger.info("Saved best %s model (%s) to %s", region_label, best_name, model_path)

    # Save sample of actual vs predicted for ML Lab visualization (capped at 1500 points)
    sample_idx = np.linspace(0, len(y_test) - 1, min(1500, len(y_test)), dtype=int)
    eval_sample = {
        "actual": [round(float(v), 2) for v in y_test[sample_idx]],
        "predicted": [round(float(v), 2) for v in best_preds[sample_idx]],
        "residual": [round(float(v), 2) for v in best_residuals[sample_idx]],
    }

    return {
        "region_key": region_key,
        "region_label": region_label,
        "model_file": model_filename,
        "best_model_key": best_key,
        "best_model_name": best_name,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "feature_count": int(len(numeric_features) + len(categorical_features)),
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "metrics_comparison": sorted(comparison, key=lambda x: x["r2"], reverse=True),
        "best_metrics": next(c for c in comparison if c["key"] == best_key),
        "prediction_interval": {
            "method": "Empirical 10th-90th percentile test-set residual band",
            "abs_low_offset": round(float(q_low), 2),
            "abs_high_offset": round(float(q_high), 2),
            "rel_low_pct": round(float(rel_low), 4),
            "rel_high_pct": round(float(rel_high), 4),
        },
        "feature_importance": _extract_feature_importance(best_pipeline, X_test, y_test, top_n=20),
        "eval_sample": eval_sample,
    }


def run_training() -> dict[str, Any]:
    """Run full training pipeline for King County and Ames regional models."""
    extract_all(force=False)

    kc_raw = pd.read_csv(EXTRACTED_DIR / "kc_house_data.csv")
    kc_clean = engineer_king_county_features(clean_king_county(kc_raw))

    ames_raw = pd.read_csv(EXTRACTED_DIR / "AmesHousing.csv")
    ames_clean = engineer_ames_features(clean_ames(ames_raw))

    kc_meta = train_region_models(
        region_key="king_county",
        region_label="King County, Washington",
        df=kc_clean,
        target_col="price",
        numeric_features=KC_NUMERIC_FEATURES,
        categorical_features=KC_CATEGORICAL_FEATURES,
        model_filename="king_county_model.pkl",
    )

    ames_meta = train_region_models(
        region_key="ames",
        region_label="Ames, Iowa",
        df=ames_clean,
        target_col="SalePrice",
        numeric_features=AMES_NUMERIC_FEATURES,
        categorical_features=AMES_CATEGORICAL_FEATURES,
        model_filename="ames_model.pkl",
    )

    metadata = {
        "king_county": kc_meta,
        "ames": ames_meta,
    }
    meta_path = MODELS_DIR / "model_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    logger.info("Saved model metadata to %s", meta_path)
    return metadata


if __name__ == "__main__":
    run_training()
