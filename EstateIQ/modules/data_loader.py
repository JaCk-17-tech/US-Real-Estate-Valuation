"""Efficient dataset loading, caching, and pre-aggregation for EstateIQ."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from modules.preprocessing import clean_ames, clean_king_county, clean_usa_listings
from scripts.extract_data import extract_all

BASE_DIR = Path(__file__).resolve().parent.parent
EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUTS_DIR = BASE_DIR / "outputs"
MODELS_DIR = BASE_DIR / "models"

USA_USECOLS = [
    "status",
    "price",
    "bed",
    "bath",
    "acre_lot",
    "city",
    "state",
    "zip_code",
    "house_size",
    "prev_sold_date",
]

# Standard US state name -> USPS 2-letter postal code for Choropleth mapping
US_STATE_ABBREV: dict[str, str] = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI",
    "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME",
    "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE",
    "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH",
    "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI",
    "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX",
    "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
    "Puerto Rico": "PR", "Virgin Islands": "VI", "Guam": "GU",
}


def ensure_extracted() -> None:
    """Ensure raw ZIP files have been extracted into data/processed/extracted/."""
    required = [
        EXTRACTED_DIR / "realtor-data.zip.csv",
        EXTRACTED_DIR / "kc_house_data.csv",
        EXTRACTED_DIR / "AmesHousing.csv",
    ]
    if not all(p.exists() for p in required):
        extract_all(force=False)


@st.cache_data(show_spinner=False)
def load_usa_listings() -> pd.DataFrame:
    """Load cleaned USA Real Estate listings with optimized dtypes and caching."""
    ensure_extracted()
    cache_pkl = PROCESSED_DIR / "usa_listings_clean.pkl"
    if cache_pkl.exists():
        return pd.read_pickle(cache_pkl)

    csv_path = EXTRACTED_DIR / "realtor-data.zip.csv"
    dtypes = {
        "status": "string",
        "city": "string",
        "state": "string",
        "zip_code": "string",
    }
    raw = pd.read_csv(csv_path, usecols=USA_USECOLS, dtype=dtypes, low_memory=False)
    cleaned = clean_usa_listings(raw)
    # Convert low-cardinality strings to category for faster filtering & lower memory
    for col in ("status", "state"):
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].astype("category")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cleaned.to_pickle(cache_pkl)
    return cleaned


@st.cache_data(show_spinner=False)
def load_usa_state_summary() -> pd.DataFrame:
    """Compute or load state-level aggregations from the USA Real Estate dataset."""
    df = load_usa_listings()
    summary = (
        df.groupby("state", observed=True)
        .agg(
            listing_count=("price", "count"),
            avg_price=("price", "mean"),
            median_price=("price", "median"),
            min_price=("price", "min"),
            max_price=("price", "max"),
            avg_house_size=("house_size", "mean"),
            median_house_size=("house_size", "median"),
            avg_bed=("bed", "mean"),
            avg_bath=("bath", "mean"),
            avg_price_per_sqft=("price_per_sqft", "median"),
            for_sale_count=("status", lambda s: int((s == "for_sale").sum())),
            sold_count=("status", lambda s: int((s == "sold").sum())),
        )
        .reset_index()
    )
    summary["state_code"] = summary["state"].astype(str).map(US_STATE_ABBREV)
    return summary.sort_values("listing_count", ascending=False).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_usa_kpis() -> dict[str, Any]:
    """Compute genuine KPI metrics from the cleaned USA Real Estate dataset."""
    df = load_usa_listings()
    for_sale_mask = df["status"] == "for_sale"
    ready_mask = df["status"] == "ready_to_build"
    available_count = int((for_sale_mask | ready_mask).sum())

    return {
        "total_records": int(len(df)),
        "avg_price": float(df["price"].mean()),
        "median_price": float(df["price"].median()),
        "num_states": int(df["state"].nunique()),
        "avg_house_size": float(df["house_size"].mean(skipna=True)),
        "median_house_size": float(df["house_size"].median(skipna=True)),
        "available_listings": available_count,
        "for_sale_listings": int(for_sale_mask.sum()),
        "sold_records": int((df["status"] == "sold").sum()),
        "ready_to_build_listings": int(ready_mask.sum()),
        "median_price_per_sqft": float(df["price_per_sqft"].median(skipna=True)),
    }


@st.cache_data(show_spinner=False)
def load_king_county() -> pd.DataFrame:
    """Load cleaned King County historical house sales dataset."""
    ensure_extracted()
    cache_pkl = PROCESSED_DIR / "king_county_clean.pkl"
    if cache_pkl.exists():
        return pd.read_pickle(cache_pkl)

    df = pd.read_csv(EXTRACTED_DIR / "kc_house_data.csv")
    cleaned = clean_king_county(df)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cleaned.to_pickle(cache_pkl)
    return cleaned


@st.cache_data(show_spinner=False)
def load_ames() -> pd.DataFrame:
    """Load cleaned Ames Housing historical sales dataset."""
    ensure_extracted()
    cache_pkl = PROCESSED_DIR / "ames_clean.pkl"
    if cache_pkl.exists():
        return pd.read_pickle(cache_pkl)

    df = pd.read_csv(EXTRACTED_DIR / "AmesHousing.csv")
    cleaned = clean_ames(df)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cleaned.to_pickle(cache_pkl)
    return cleaned


@st.cache_data(show_spinner=False)
def load_data_quality_report() -> dict[str, Any]:
    """Load the generated data quality report JSON if available."""
    path = OUTPUTS_DIR / "data_quality_report.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def load_model_metadata() -> dict[str, Any]:
    """Load trained model metadata and evaluation metrics."""
    path = MODELS_DIR / "model_metadata.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
