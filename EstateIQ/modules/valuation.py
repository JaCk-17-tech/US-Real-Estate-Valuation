"""Property valuation and land-vs-building analytical decomposition for EstateIQ."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import statsmodels.api as sm
import streamlit as st

from modules.data_loader import load_ames, load_king_county, load_model_metadata
from modules.feature_engineering import (
    AMES_CATEGORICAL_FEATURES,
    AMES_NUMERIC_FEATURES,
    KC_CATEGORICAL_FEATURES,
    KC_NUMERIC_FEATURES,
    engineer_ames_features,
    engineer_king_county_features,
)

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"


@st.cache_resource(show_spinner=False)
def load_regional_model(region_key: str):
    """Load a persisted scikit-learn Pipeline from models/."""
    filename = "king_county_model.pkl" if region_key == "king_county" else "ames_model.pkl"
    path = MODELS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Trained model not found at {path}. Run scripts/train_models.py first.")
    return joblib.load(path)


def _compute_interval(pred: float, meta: dict[str, Any]) -> tuple[float, float]:
    """Compute empirical prediction interval from test-set relative residual quantiles."""
    band = meta.get("prediction_interval", {})
    rel_low = float(band.get("rel_low_pct", -0.15))
    rel_high = float(band.get("rel_high_pct", 0.15))
    low = max(10_000.0, pred * (1.0 + rel_low))
    high = max(low + 5_000.0, pred * (1.0 + rel_high))
    return round(low, 2), round(high, 2)


def predict_king_county(user_inputs: dict[str, Any]) -> dict[str, Any]:
    """Predict property sale price for King County, WA using the trained regional model."""
    df_kc = load_king_county()
    model = load_regional_model("king_county")
    metadata = load_model_metadata().get("king_county", {})

    zipcode = str(user_inputs.get("zipcode", "98103")).zfill(5)
    zip_subset = df_kc[df_kc["zipcode"] == zipcode]
    ref = zip_subset if len(zip_subset) > 0 else df_kc

    row = {
        "bedrooms": float(user_inputs.get("bedrooms", 3)),
        "bathrooms": float(user_inputs.get("bathrooms", 2.0)),
        "sqft_living": float(user_inputs.get("sqft_living", 2000)),
        "sqft_lot": float(user_inputs.get("sqft_lot", 6000)),
        "floors": float(user_inputs.get("floors", 1.5)),
        "waterfront": int(user_inputs.get("waterfront", 0)),
        "view": int(user_inputs.get("view", 0)),
        "condition": int(user_inputs.get("condition", 3)),
        "grade": int(user_inputs.get("grade", 7)),
        "sqft_above": float(user_inputs.get("sqft_above", user_inputs.get("sqft_living", 2000))),
        "sqft_basement": float(user_inputs.get("sqft_basement", 0)),
        "yr_built": int(user_inputs.get("yr_built", 1985)),
        "yr_renovated": int(user_inputs.get("yr_renovated", 0)),
        "zipcode": zipcode,
        "lat": float(user_inputs.get("lat", ref["lat"].median())),
        "long": float(user_inputs.get("long", ref["long"].median())),
        "sqft_living15": float(ref["sqft_living15"].median()),
        "sqft_lot15": float(ref["sqft_lot15"].median()),
        "sale_year": 2015,
    }

    input_df = engineer_king_county_features(pd.DataFrame([row]))
    X = input_df[KC_NUMERIC_FEATURES + KC_CATEGORICAL_FEATURES]
    pred = float(np.maximum(10_000.0, model.predict(X)[0]))
    low, high = _compute_interval(pred, metadata)

    return {
        "region": "King County, Washington",
        "price_type": "Estimated Historical Market Sale Value (2014–2015 Basis)",
        "predicted_price": round(pred, 2),
        "lower_estimate": low,
        "upper_estimate": high,
        "model_used": metadata.get("best_model_name", "Regional Regression Model"),
        "metrics": metadata.get("best_metrics", {}),
        "feature_importance": metadata.get("feature_importance", [])[:10],
        "zip_median_price": float(zip_subset["price"].median()) if len(zip_subset) > 0 else None,
        "zip_sample_count": int(len(zip_subset)),
    }


def predict_ames(user_inputs: dict[str, Any]) -> dict[str, Any]:
    """Predict property sale price for Ames, IA using the trained regional model."""
    df_ames = load_ames()
    model = load_regional_model("ames")
    metadata = load_model_metadata().get("ames", {})

    neighborhood = str(user_inputs.get("Neighborhood", "NAmes"))
    nb_subset = df_ames[df_ames["Neighborhood"] == neighborhood]
    ref = nb_subset if len(nb_subset) > 0 else df_ames

    gr_liv_area = float(user_inputs.get("Gr Liv Area", 1500))
    total_bsmt = float(user_inputs.get("Total Bsmt SF", 900))
    first_flr = float(user_inputs.get("1st Flr SF", min(gr_liv_area, 1100)))
    second_flr = max(0.0, gr_liv_area - first_flr)

    row = {
        "Lot Frontage": float(ref["Lot Frontage"].median()) if ref["Lot Frontage"].notna().any() else 68.0,
        "Lot Area": float(user_inputs.get("Lot Area", 9500)),
        "Overall Qual": int(user_inputs.get("Overall Qual", 6)),
        "Overall Cond": int(user_inputs.get("Overall Cond", 5)),
        "Year Built": int(user_inputs.get("Year Built", 1995)),
        "Year Remod/Add": int(user_inputs.get("Year Remod/Add", user_inputs.get("Year Built", 1995))),
        "Mas Vnr Area": float(ref["Mas Vnr Area"].median()),
        "Total Bsmt SF": total_bsmt,
        "1st Flr SF": first_flr,
        "2nd Flr SF": second_flr,
        "Gr Liv Area": gr_liv_area,
        "Bsmt Full Bath": int(user_inputs.get("Bsmt Full Bath", 0)),
        "Bsmt Half Bath": 0,
        "Full Bath": int(user_inputs.get("Full Bath", 2)),
        "Half Bath": int(user_inputs.get("Half Bath", 0)),
        "Bedroom AbvGr": int(user_inputs.get("Bedroom AbvGr", 3)),
        "TotRms AbvGrd": int(user_inputs.get("TotRms AbvGrd", max(4, int(user_inputs.get("Bedroom AbvGr", 3)) + 3))),
        "Fireplaces": int(user_inputs.get("Fireplaces", 1)),
        "Garage Cars": int(user_inputs.get("Garage Cars", 2)),
        "Garage Area": float(user_inputs.get("Garage Area", 480)),
        "Wood Deck SF": float(ref["Wood Deck SF"].median()),
        "Open Porch SF": float(ref["Open Porch SF"].median()),
        "Enclosed Porch": 0.0,
        "3Ssn Porch": 0.0,
        "Screen Porch": 0.0,
        "MS Zoning": str(user_inputs.get("MS Zoning", ref["MS Zoning"].mode().iloc[0])),
        "Neighborhood": neighborhood,
        "Bldg Type": str(user_inputs.get("Bldg Type", "1Fam")),
        "House Style": str(user_inputs.get("House Style", ref["House Style"].mode().iloc[0])),
        "Exter Qual": str(user_inputs.get("Exter Qual", "TA")),
        "Foundation": str(user_inputs.get("Foundation", ref["Foundation"].mode().iloc[0])),
        "Bsmt Qual": str(user_inputs.get("Bsmt Qual", "TA")),
        "Heating QC": str(user_inputs.get("Heating QC", "Ex")),
        "Central Air": str(user_inputs.get("Central Air", "Y")),
        "Kitchen Qual": str(user_inputs.get("Kitchen Qual", "TA")),
        "Garage Type": str(user_inputs.get("Garage Type", "Attchd")),
        "Sale Condition": "Normal",
        "Yr Sold": 2010,
    }

    input_df = engineer_ames_features(pd.DataFrame([row]))
    X = input_df[AMES_NUMERIC_FEATURES + AMES_CATEGORICAL_FEATURES]
    pred = float(np.maximum(10_000.0, model.predict(X)[0]))
    low, high = _compute_interval(pred, metadata)

    return {
        "region": "Ames, Iowa",
        "price_type": "Estimated Historical Market Sale Value (2006–2010 Basis)",
        "predicted_price": round(pred, 2),
        "lower_estimate": low,
        "upper_estimate": high,
        "model_used": metadata.get("best_model_name", "Regional Regression Model"),
        "metrics": metadata.get("best_metrics", {}),
        "feature_importance": metadata.get("feature_importance", [])[:10],
        "neighborhood_median_price": float(nb_subset["SalePrice"].median()) if len(nb_subset) > 0 else None,
        "neighborhood_sample_count": int(len(nb_subset)),
    }


def estimate_land_building_hedonic(region_key: str) -> dict[str, Any]:
    """Fit a transparent OLS hedonic regression to analyze land vs building value drivers.

    Note: Without parcel-level tax assessment splits, land and building values cannot be
    strictly separated from total sale price. This provides an analytical OLS marginal-effect
    decomposition clearly labeled as an analytical estimate.
    """
    if region_key == "king_county":
        df = load_king_county().copy()
        df["age"] = np.maximum(0, 2015 - df["yr_built"])
        X = df[["sqft_lot", "sqft_living", "grade", "condition", "age", "waterfront"]].astype(float)
        y = df["price"].astype(float)
        labels = {
            "sqft_lot": "Land Area (sqft_lot)",
            "sqft_living": "Building Living Area (sqft_living)",
            "grade": "Construction Grade (1-13)",
            "condition": "Property Condition (1-5)",
            "age": "Building Age (years)",
            "waterfront": "Waterfront Location Premium",
        }
    else:
        df = load_ames().copy()
        df["age"] = np.maximum(0, df["Yr Sold"] - df["Year Built"])
        X = df[["Lot Area", "Gr Liv Area", "Overall Qual", "Overall Cond", "age", "Total Bsmt SF"]].astype(float)
        y = df["SalePrice"].astype(float)
        labels = {
            "Lot Area": "Land Area (Lot Area sqft)",
            "Gr Liv Area": "Above-Ground Building Area (Gr Liv Area)",
            "Overall Qual": "Building Quality (1-10)",
            "Overall Cond": "Property Condition (1-9)",
            "age": "Building Age (years)",
            "Total Bsmt SF": "Basement Area (Total Bsmt SF)",
        }

    X_const = sm.add_constant(X)
    ols = sm.OLS(y, X_const).fit()

    rows = []
    for col, desc in labels.items():
        rows.append(
            {
                "factor": desc,
                "column": col,
                "marginal_effect_usd": round(float(ols.params[col]), 2),
                "p_value": round(float(ols.pvalues[col]), 5),
                "t_stat": round(float(ols.tvalues[col]), 2),
            }
        )

    return {
        "r2": round(float(ols.rsquared), 4),
        "adj_r2": round(float(ols.rsquared_adj), 4),
        "n_obs": int(ols.nobs),
        "coefficients": rows,
        "disclaimer": (
            "Analytical Hedonic Estimate: Total sale price reflects bundled land + structure value. "
            "Without official county tax-assessment land/improvement splits, these figures represent "
            "statistical marginal contributions rather than separated appraised land and building values."
        ),
    }
