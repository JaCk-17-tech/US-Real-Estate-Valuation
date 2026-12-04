"""Reusable data cleaning and preprocessing functions for EstateIQ.

Each dataset represents a distinct geographical market and price type:
- USA Real Estate: asking/listing prices & historical prev_sold_date across 55 US states/territories.
- King County: historical completed home sales (May 2014 - May 2015) in King County, WA.
- Ames Housing: historical completed home sales (2006 - 2010) in Ames, IA.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Semantic "None" categorical columns in Ames Housing where NaN means absence of feature
AMES_NONE_CAT_COLS = [
    "Pool QC",
    "Misc Feature",
    "Alley",
    "Fence",
    "Fireplace Qu",
    "Mas Vnr Type",
    "Garage Type",
    "Garage Finish",
    "Garage Qual",
    "Garage Cond",
    "Bsmt Qual",
    "Bsmt Cond",
    "Bsmt Exposure",
    "BsmtFin Type 1",
    "BsmtFin Type 2",
]

AMES_ZERO_NUM_COLS = [
    "Mas Vnr Area",
    "Garage Yr Blt",
    "Garage Cars",
    "Garage Area",
    "BsmtFin SF 1",
    "BsmtFin SF 2",
    "Bsmt Unf SF",
    "Total Bsmt SF",
    "Bsmt Full Bath",
    "Bsmt Half Bath",
]


def clean_usa_listings(df: pd.DataFrame) -> pd.DataFrame:
    """Clean USA Real Estate listings dataset while preserving market integrity."""
    out = df.copy()

    for col in ("price", "bed", "bath", "acre_lot", "house_size"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    # Remove invalid or corrupted sentinel prices (e.g., <= 0 or >= $100M)
    if "price" in out.columns:
        out = out[out["price"].notna() & (out["price"] > 1_000) & (out["price"] < 100_000_000)].copy()

    # Standardize categorical text
    for col in ("status", "city", "state"):
        if col in out.columns:
            out[col] = out[col].astype("string").str.strip()

    if "state" in out.columns:
        out = out[out["state"].notna() & (out["state"] != "")].copy()

    if "zip_code" in out.columns:
        zip_num = pd.to_numeric(out["zip_code"], errors="coerce")
        out["zip_code"] = (
            zip_num.dropna()
            .astype("int64")
            .astype("string")
            .str.zfill(5)
            .reindex(out.index)
        )

    if "prev_sold_date" in out.columns:
        out["prev_sold_date"] = pd.to_datetime(out["prev_sold_date"], errors="coerce")

    # Sanity bounds on physical attributes (keep NaN as missing, clip/nullify extreme typos)
    if "bed" in out.columns:
        out.loc[(out["bed"] < 0) | (out["bed"] > 30), "bed"] = np.nan
    if "bath" in out.columns:
        out.loc[(out["bath"] < 0) | (out["bath"] > 30), "bath"] = np.nan
    if "house_size" in out.columns:
        out.loc[(out["house_size"] <= 100) | (out["house_size"] > 100_000), "house_size"] = np.nan
    if "acre_lot" in out.columns:
        out.loc[(out["acre_lot"] < 0) | (out["acre_lot"] > 100_000), "acre_lot"] = np.nan

    # Derived price per sqft where house_size is valid
    if "price" in out.columns and "house_size" in out.columns:
        out["price_per_sqft"] = np.where(
            out["house_size"].notna() & (out["house_size"] > 0),
            out["price"] / out["house_size"],
            np.nan,
        )

    # Downcast floats for memory efficiency
    for col in ("price", "bed", "bath", "acre_lot", "house_size", "price_per_sqft"):
        if col in out.columns:
            out[col] = out[col].astype("float32")

    return out


def clean_king_county(df: pd.DataFrame) -> pd.DataFrame:
    """Clean King County historical house sales dataset."""
    out = df.copy()

    if "date" in out.columns:
        out["sale_date"] = pd.to_datetime(out["date"].astype(str).str[:8], format="%Y%m%d", errors="coerce")
        out["sale_year"] = out["sale_date"].dt.year.astype("int32")
        out["sale_month"] = out["sale_date"].dt.month.astype("int32")

    # Remove known 33-bedroom data entry anomaly on a ~1,620 sqft home
    if "bedrooms" in out.columns:
        out = out[(out["bedrooms"] >= 0) & (out["bedrooms"] <= 15)].copy()

    if "price" in out.columns:
        out = out[out["price"].notna() & (out["price"] > 0)].copy()

    if "zipcode" in out.columns:
        out["zipcode"] = out["zipcode"].astype(str).str.zfill(5)

    out["price_per_sqft"] = np.where(
        out["sqft_living"] > 0,
        out["price"] / out["sqft_living"],
        np.nan,
    )

    return out


def clean_ames(df: pd.DataFrame) -> pd.DataFrame:
    """Clean Ames Housing dataset while preserving semantic 'None' categories."""
    out = df.copy()

    for col in AMES_NONE_CAT_COLS:
        if col in out.columns:
            out[col] = out[col].fillna("None").astype(str)

    for col in AMES_ZERO_NUM_COLS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0)

    if "SalePrice" in out.columns:
        out = out[out["SalePrice"].notna() & (out["SalePrice"] > 0)].copy()

    if "Yr Sold" in out.columns and "Mo Sold" in out.columns:
        out["sale_date"] = pd.to_datetime(
            dict(year=out["Yr Sold"].astype(int), month=out["Mo Sold"].astype(int), day=1),
            errors="coerce",
        )

    if "Gr Liv Area" in out.columns and "SalePrice" in out.columns:
        out["price_per_sqft"] = np.where(
            out["Gr Liv Area"] > 0,
            out["SalePrice"] / out["Gr Liv Area"],
            np.nan,
        )

    return out
