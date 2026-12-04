"""Prepare modern 2022-2026 King County residential property sales dataset.

Sources (King County Department of Assessments Official Open Data):
- Real Property Sales (EXTR_RPSale.csv)
- Residential Building (EXTR_ResBldg.csv)
- Parcel (EXTR_Parcel.csv)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.modern_kc")

BASE_DIR = Path(__file__).resolve().parent.parent
KC_EXT_DIR = BASE_DIR / "data" / "external" / "king_county" / "extracted"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUTS_DIR = BASE_DIR / "outputs"


def prepare_modern_king_county() -> pd.DataFrame:
    """Clean, join, validate, and persist 2022-2026 King County residential sales."""
    logger.info("Reading EXTR_RPSale.csv...")
    sales_cols = [
        "ExciseTaxNbr",
        "Major",
        "Minor",
        "DocumentDate",
        "SalePrice",
        "PropertyType",
        "PrincipalUse",
        "SaleReason",
        "PropertyClass",
        "SaleWarning",
    ]
    sales = pd.read_csv(
        KC_EXT_DIR / "EXTR_RPSale.csv",
        usecols=sales_cols,
        encoding="latin1",
        low_memory=False,
    )
    raw_sales_count = len(sales)

    # Date normalization & 2022-2026 window
    sales["sale_date"] = pd.to_datetime(sales["DocumentDate"], format="%m/%d/%Y", errors="coerce")
    sales = sales[sales["sale_date"].notna()].copy()
    sales = sales[(sales["sale_date"] >= "2022-01-01") & (sales["sale_date"] <= "2026-12-31")].copy()
    sales_2022_plus = len(sales)

    # Invalid transaction filtering:
    # - PrincipalUse == 6 (Residential)
    # - SaleReason == 1 (Standard arm's-length sale; excludes gift/estate/foreclosure)
    # - SalePrice between $80,000 and $10,000,000 (removes $0 quitclaims & bulk institutional anomalies)
    # - Exclude multi-parcel / non-market SaleWarning codes (e.g. 15, 16, 20, 22, 26, 31, 51, 52, 53, 54)
    sales["SalePrice"] = pd.to_numeric(sales["SalePrice"], errors="coerce")
    sales = sales[
        (sales["PrincipalUse"] == 6)
        & (sales["SaleReason"] == 1)
        & (sales["SalePrice"] >= 80_000)
        & (sales["SalePrice"] <= 10_000_000)
    ].copy()

    bad_warnings = {"15", "16", "20", "22", "26", "31", "51", "52", "53", "54"}
    warn_str = sales["SaleWarning"].fillna("").astype(str)
    has_bad_warn = warn_str.apply(lambda s: any(code in s.split() for code in bad_warnings))
    sales = sales[~has_bad_warn].copy()

    # Zero-pad Major (6) & Minor (4) for clean parcel joins
    sales["Major"] = pd.to_numeric(sales["Major"], errors="coerce")
    sales["Minor"] = pd.to_numeric(sales["Minor"], errors="coerce")
    sales = sales[sales["Major"].notna() & sales["Minor"].notna()].copy()
    sales["Major"] = sales["Major"].astype("int64")
    sales["Minor"] = sales["Minor"].astype("int64")

    # Remove duplicate parcel-date-price rows
    sales = sales.drop_duplicates(subset=["Major", "Minor", "sale_date", "SalePrice"]).copy()

    logger.info("Reading EXTR_ResBldg.csv...")
    bldg_cols = [
        "Major",
        "Minor",
        "BldgNbr",
        "NbrLivingUnits",
        "ZipCode",
        "Stories",
        "BldgGrade",
        "SqFtTotLiving",
        "SqFtFinBasement",
        "SqFtGarageBasement",
        "SqFtGarageAttached",
        "SqFtOpenPorch",
        "SqFtDeck",
        "Bedrooms",
        "BathHalfCount",
        "Bath3qtrCount",
        "BathFullCount",
        "FpSingleStory",
        "FpMultiStory",
        "YrBuilt",
        "YrRenovated",
        "Condition",
    ]
    bldg = pd.read_csv(
        KC_EXT_DIR / "EXTR_ResBldg.csv",
        usecols=bldg_cols,
        encoding="latin1",
        low_memory=False,
    )
    bldg["Major"] = pd.to_numeric(bldg["Major"], errors="coerce")
    bldg["Minor"] = pd.to_numeric(bldg["Minor"], errors="coerce")
    bldg = bldg[bldg["Major"].notna() & bldg["Minor"].notna()].copy()
    bldg["Major"] = bldg["Major"].astype("int64")
    bldg["Minor"] = bldg["Minor"].astype("int64")

    # Single-family residential primary structure only
    bldg = bldg[(bldg["BldgNbr"] == 1) & (bldg["NbrLivingUnits"] == 1)].copy()
    bldg = bldg.drop_duplicates(subset=["Major", "Minor"]).copy()

    logger.info("Reading EXTR_Parcel.csv...")
    parcel_cols = [
        "Major",
        "Minor",
        "Area",
        "SubArea",
        "SqFtLot",
        "WfntLocation",
        "TrafficNoise",
        "MtRainier",
        "Olympics",
        "Cascades",
        "Territorial",
        "SeattleSkyline",
        "PugetSound",
        "LakeWashington",
        "LakeSammamish",
    ]
    parcel = pd.read_csv(
        KC_EXT_DIR / "EXTR_Parcel.csv",
        usecols=parcel_cols,
        encoding="latin1",
        low_memory=False,
    )
    parcel["Major"] = pd.to_numeric(parcel["Major"], errors="coerce")
    parcel["Minor"] = pd.to_numeric(parcel["Minor"], errors="coerce")
    parcel = parcel[parcel["Major"].notna() & parcel["Minor"].notna()].copy()
    parcel["Major"] = parcel["Major"].astype("int64")
    parcel["Minor"] = parcel["Minor"].astype("int64")
    parcel = parcel.drop_duplicates(subset=["Major", "Minor"]).copy()

    # Join Sales -> Building -> Parcel
    df = sales.merge(bldg, on=["Major", "Minor"], how="inner").merge(parcel, on=["Major", "Minor"], how="inner")

    # Geographical & structural validation
    df["zipcode"] = df["ZipCode"].astype(str).str.extract(r"(\d{5})")[0]
    df = df[df["zipcode"].notna()].copy()
    df = df[(df["zipcode"] >= "98001") & (df["zipcode"] <= "98199")].copy()

    df["bedrooms"] = pd.to_numeric(df["Bedrooms"], errors="coerce")
    df["bathrooms"] = (
        pd.to_numeric(df["BathFullCount"], errors="coerce").fillna(0)
        + 0.75 * pd.to_numeric(df["Bath3qtrCount"], errors="coerce").fillna(0)
        + 0.50 * pd.to_numeric(df["BathHalfCount"], errors="coerce").fillna(0)
    )
    df["sqft_living"] = pd.to_numeric(df["SqFtTotLiving"], errors="coerce")
    df["sqft_lot"] = pd.to_numeric(df["SqFtLot"], errors="coerce")
    df["sqft_basement"] = pd.to_numeric(df["SqFtFinBasement"], errors="coerce").fillna(0).clip(lower=0)
    df["sqft_above"] = np.maximum(0.0, df["sqft_living"] - df["sqft_basement"])
    df["garage_area"] = (
        pd.to_numeric(df["SqFtGarageAttached"], errors="coerce").fillna(0)
        + pd.to_numeric(df["SqFtGarageBasement"], errors="coerce").fillna(0)
    )
    df["porch_deck_sqft"] = (
        pd.to_numeric(df["SqFtOpenPorch"], errors="coerce").fillna(0)
        + pd.to_numeric(df["SqFtDeck"], errors="coerce").fillna(0)
    )
    df["fireplaces"] = (
        pd.to_numeric(df["FpSingleStory"], errors="coerce").fillna(0)
        + pd.to_numeric(df["FpMultiStory"], errors="coerce").fillna(0)
    )
    df["traffic_noise"] = pd.to_numeric(df["TrafficNoise"], errors="coerce").fillna(0)
    df["floors"] = pd.to_numeric(df["Stories"], errors="coerce")
    df["grade"] = pd.to_numeric(df["BldgGrade"], errors="coerce")
    df["condition"] = pd.to_numeric(df["Condition"], errors="coerce")
    df["yr_built"] = pd.to_numeric(df["YrBuilt"], errors="coerce")
    df["yr_renovated"] = pd.to_numeric(df["YrRenovated"], errors="coerce").fillna(0)
    df["waterfront"] = (pd.to_numeric(df["WfntLocation"], errors="coerce").fillna(0) > 0).astype(int)

    view_cols = [
        "MtRainier", "Olympics", "Cascades", "Territorial",
        "SeattleSkyline", "PugetSound", "LakeWashington", "LakeSammamish",
    ]
    df["view"] = df[view_cols].apply(pd.to_numeric, errors="coerce").fillna(0).max(axis=1).clip(0, 4).astype(int)
    df["area_code"] = pd.to_numeric(df["Area"], errors="coerce").fillna(0).astype(int).astype(str)
    df["subarea_code"] = (
        df["area_code"]
        + "_"
        + pd.to_numeric(df["SubArea"], errors="coerce").fillna(0).astype(int).astype(str)
    )
    df["price"] = df["SalePrice"].astype(float)

    # Filter physical sanity bounds
    df = df[
        (df["bedrooms"] >= 1)
        & (df["bedrooms"] <= 12)
        & (df["bathrooms"] >= 0.5)
        & (df["bathrooms"] <= 10)
        & (df["sqft_living"] >= 400)
        & (df["sqft_living"] <= 15_000)
        & (df["sqft_lot"] >= 400)
        & (df["sqft_lot"] <= 500_000)
        & (df["yr_built"] >= 1880)
        & (df["yr_built"] <= 2026)
        & (df["grade"] >= 1)
        & (df["condition"] >= 1)
    ].copy()

    # Remove extreme $/sqft anomalies (e.g. < $50/sqft or > $3,000/sqft)
    df["price_per_sqft"] = df["price"] / df["sqft_living"]
    df = df[(df["price_per_sqft"] >= 50.0) & (df["price_per_sqft"] <= 3_000.0)].copy()

    # Date features
    df = df.sort_values("sale_date").reset_index(drop=True)
    df["sale_year"] = df["sale_date"].dt.year.astype(int)
    df["sale_month"] = df["sale_date"].dt.month.astype(int)
    df["sale_quarter"] = df["sale_date"].dt.to_period("Q").astype(str)

    keep_cols = [
        "sale_date",
        "sale_year",
        "sale_month",
        "sale_quarter",
        "price",
        "price_per_sqft",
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
        "zipcode",
        "area_code",
        "subarea_code",
    ]
    clean_df = df[keep_cols].copy()

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / "king_county_modern_2022_2026.pkl"
    clean_df.to_pickle(out_path)

    summary = {
        "raw_sales_rows": int(raw_sales_count),
        "sales_2022_plus_rows": int(sales_2022_plus),
        "final_clean_rows": int(len(clean_df)),
        "min_sale_date": str(clean_df["sale_date"].min().date()),
        "max_sale_date": str(clean_df["sale_date"].max().date()),
        "median_price": round(float(clean_df["price"].median()), 2),
        "mean_price": round(float(clean_df["price"].mean()), 2),
        "unique_zipcodes": int(clean_df["zipcode"].nunique()),
        "yearly_counts": clean_df["sale_year"].value_counts().sort_index().to_dict(),
    }
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUTS_DIR / "king_county_modern_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    logger.info("Saved modern King County dataset: %s", summary)
    return clean_df


if __name__ == "__main__":
    prepare_modern_king_county()
