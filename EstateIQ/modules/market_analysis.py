"""Market intelligence aggregations, correlations, and outlier diagnostics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_bedroom_pricing(df: pd.DataFrame, bed_col: str, price_col: str, max_beds: int = 8) -> pd.DataFrame:
    """Aggregate median and mean property prices by bedroom count."""
    sub = df[[bed_col, price_col]].dropna()
    sub = sub[(sub[bed_col] >= 1) & (sub[bed_col] <= max_beds)]
    grouped = (
        sub.groupby(bed_col)
        .agg(
            count=(price_col, "count"),
            median_price=(price_col, "median"),
            mean_price=(price_col, "mean"),
        )
        .reset_index()
        .rename(columns={bed_col: "bedrooms"})
    )
    grouped["bedrooms"] = grouped["bedrooms"].astype(int)
    return grouped.sort_values("bedrooms")


def compute_city_summary(df: pd.DataFrame, state_filter: str | None = None, top_n: int = 20) -> pd.DataFrame:
    """Compute top cities by listing volume and median/average price."""
    sub = df
    if state_filter and state_filter != "All States":
        sub = sub[sub["state"].astype(str) == state_filter]

    sub = sub[sub["city"].notna() & (sub["city"] != "")]
    grouped = (
        sub.groupby(["city", "state"], observed=True)
        .agg(
            listing_count=("price", "count"),
            median_price=("price", "median"),
            avg_price=("price", "mean"),
            median_sqft=("house_size", "median"),
            median_ppsf=("price_per_sqft", "median"),
        )
        .reset_index()
    )
    grouped = grouped[grouped["listing_count"] >= 10]
    return grouped.sort_values("listing_count", ascending=False).head(top_n).reset_index(drop=True)


def detect_price_outliers_iqr(series: pd.Series) -> dict[str, Any]:
    """Compute IQR bounds and outlier counts on a numeric price series."""
    s = pd.to_numeric(series, errors="coerce").dropna()
    q1 = float(s.quantile(0.25))
    q3 = float(s.quantile(0.75))
    iqr = q3 - q1
    lower = max(0.0, q1 - 1.5 * iqr)
    upper = q3 + 1.5 * iqr
    outlier_mask = (s < lower) | (s > upper)
    return {
        "total": int(len(s)),
        "q1": round(q1, 2),
        "median": round(float(s.median()), 2),
        "q3": round(q3, 2),
        "iqr": round(iqr, 2),
        "lower_fence": round(lower, 2),
        "upper_fence": round(upper, 2),
        "outlier_count": int(outlier_mask.sum()),
        "outlier_pct": round(float(outlier_mask.mean() * 100), 2),
    }


def compute_correlation_matrix(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Compute Pearson correlation matrix on selected numeric columns."""
    valid_cols = [c for c in cols if c in df.columns]
    return df[valid_cols].apply(pd.to_numeric, errors="coerce").corr().round(3)
