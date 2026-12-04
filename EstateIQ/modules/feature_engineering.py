"""Feature engineering and leak-free scikit-learn preprocessing pipelines."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

KC_NUMERIC_FEATURES = [
    "bedrooms",
    "bathrooms",
    "sqft_living",
    "sqft_lot",
    "floors",
    "waterfront",
    "view",
    "condition",
    "grade",
    "sqft_above",
    "sqft_basement",
    "yr_built",
    "yr_renovated",
    "lat",
    "long",
    "sqft_living15",
    "sqft_lot15",
    "house_age",
    "years_since_renov",
    "is_renovated",
    "basement_ratio",
    "living_to_lot_ratio",
    "living_vs_neighbors",
]

KC_CATEGORICAL_FEATURES = ["zipcode"]

AMES_NUMERIC_FEATURES = [
    "Lot Frontage",
    "Lot Area",
    "Overall Qual",
    "Overall Cond",
    "Year Built",
    "Year Remod/Add",
    "Mas Vnr Area",
    "Total Bsmt SF",
    "1st Flr SF",
    "2nd Flr SF",
    "Gr Liv Area",
    "Bsmt Full Bath",
    "Full Bath",
    "Half Bath",
    "Bedroom AbvGr",
    "TotRms AbvGrd",
    "Fireplaces",
    "Garage Cars",
    "Garage Area",
    "Wood Deck SF",
    "Open Porch SF",
    "house_age",
    "remod_age",
    "is_remodeled",
    "total_sf",
    "total_baths",
    "total_porch_sf",
    "living_to_lot_ratio",
    "qual_x_area",
]

AMES_CATEGORICAL_FEATURES = [
    "MS Zoning",
    "Neighborhood",
    "Bldg Type",
    "House Style",
    "Exter Qual",
    "Foundation",
    "Bsmt Qual",
    "Heating QC",
    "Central Air",
    "Kitchen Qual",
    "Garage Type",
    "Sale Condition",
]


def engineer_king_county_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create domain-grounded features for King County house sales."""
    out = df.copy()
    sale_year = out["sale_year"] if "sale_year" in out.columns else 2015
    out["house_age"] = np.maximum(0, sale_year - out["yr_built"])
    out["is_renovated"] = (out["yr_renovated"] > 0).astype(int)
    out["years_since_renov"] = np.where(
        out["yr_renovated"] > 0,
        np.maximum(0, sale_year - out["yr_renovated"]),
        out["house_age"],
    )
    out["basement_ratio"] = np.where(
        out["sqft_living"] > 0, out["sqft_basement"] / out["sqft_living"], 0.0
    )
    out["living_to_lot_ratio"] = np.where(
        out["sqft_lot"] > 0, out["sqft_living"] / out["sqft_lot"], 0.0
    )
    out["living_vs_neighbors"] = np.where(
        out["sqft_living15"] > 0, out["sqft_living"] / out["sqft_living15"], 1.0
    )
    return out


def engineer_ames_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create domain-grounded features for Ames Housing sales."""
    out = df.copy()
    yr_sold = out["Yr Sold"] if "Yr Sold" in out.columns else 2010
    out["house_age"] = np.maximum(0, yr_sold - out["Year Built"])
    out["remod_age"] = np.maximum(0, yr_sold - out["Year Remod/Add"])
    out["is_remodeled"] = (out["Year Remod/Add"] > out["Year Built"]).astype(int)
    out["total_sf"] = out["Total Bsmt SF"].fillna(0) + out["Gr Liv Area"].fillna(0)
    out["total_baths"] = (
        out["Full Bath"].fillna(0)
        + 0.5 * out["Half Bath"].fillna(0)
        + out["Bsmt Full Bath"].fillna(0)
        + 0.5 * out["Bsmt Half Bath"].fillna(0)
    )
    out["total_porch_sf"] = (
        out["Open Porch SF"].fillna(0)
        + out["Enclosed Porch"].fillna(0)
        + out["3Ssn Porch"].fillna(0)
        + out["Screen Porch"].fillna(0)
        + out["Wood Deck SF"].fillna(0)
    )
    out["living_to_lot_ratio"] = np.where(
        out["Lot Area"] > 0, out["Gr Liv Area"] / out["Lot Area"], 0.0
    )
    out["qual_x_area"] = out["Overall Qual"] * out["Gr Liv Area"]
    return out


def build_preprocessor(
    numeric_features: list[str],
    categorical_features: list[str],
    scale_numeric: bool = True,
) -> ColumnTransformer:
    """Build a leak-free ColumnTransformer for numeric and categorical features."""
    num_steps: list[tuple[str, object]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))

    numeric_pipeline = Pipeline(steps=num_steps)

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, numeric_features),
            ("cat", categorical_pipeline, categorical_features),
        ],
        remainder="drop",
    )
