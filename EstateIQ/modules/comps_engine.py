"""Comparable-sales engine and location-specific time-adjustment module.

Searches verified completed residential transactions (never listing prices)
for genuinely comparable homes based on location, recency, living area, lot area,
bedrooms, bathrooms, age, quality, and condition.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_local_time_trends(df: pd.DataFrame, reference_date: pd.Timestamp | None = None) -> dict[str, Any]:
    """Compute ZIP- and area-level recent price-per-sqft trends from completed sales.

    Compares the trailing 180-day median $/sqft against the prior 180-day window
    (days 181-360) only when sufficient transaction volume (>= 15 sales per window)
    exists; otherwise falls back cautiously to area-level or 0% adjustment.
    """
    max_dt = reference_date or df["sale_date"].max()
    recent_start = max_dt - pd.Timedelta(days=180)
    prior_start = max_dt - pd.Timedelta(days=360)

    recent = df[(df["sale_date"] > recent_start) & (df["sale_date"] <= max_dt)]
    prior = df[(df["sale_date"] > prior_start) & (df["sale_date"] <= recent_start)]

    # Area-level fallback annualization (6-month change -> annualized rate, capped cautiously)
    area_trends: dict[str, float] = {}
    for area, grp_rec in recent.groupby("area_code"):
        grp_pri = prior[prior["area_code"] == area]
        if len(grp_rec) >= 20 and len(grp_pri) >= 20:
            med_rec = float(grp_rec["price_per_sqft"].median())
            med_pri = float(grp_pri["price_per_sqft"].median())
            if med_pri > 0:
                semiannual_chg = (med_rec - med_pri) / med_pri
                # Annualize and clamp to [-0.15, +0.15] to avoid noisy extrapolation
                area_trends[str(area)] = float(np.clip(semiannual_chg * 2.0, -0.15, 0.15))

    zip_trends: dict[str, float] = {}
    for zc, grp_rec in recent.groupby("zipcode"):
        grp_pri = prior[prior["zipcode"] == zc]
        if len(grp_rec) >= 15 and len(grp_pri) >= 15:
            med_rec = float(grp_rec["price_per_sqft"].median())
            med_pri = float(grp_pri["price_per_sqft"].median())
            if med_pri > 0:
                semiannual_chg = (med_rec - med_pri) / med_pri
                zip_trends[str(zc)] = float(np.clip(semiannual_chg * 2.0, -0.15, 0.15))

    global_med_rec = float(recent["price_per_sqft"].median()) if len(recent) else 0.0
    global_med_pri = float(prior["price_per_sqft"].median()) if len(prior) else 0.0
    global_trend = (
        float(np.clip(((global_med_rec - global_med_pri) / global_med_pri) * 2.0, -0.15, 0.15))
        if global_med_pri > 0
        else 0.0
    )

    return {
        "as_of_date": str(max_dt.date()),
        "zip_annual_trends": zip_trends,
        "area_annual_trends": area_trends,
        "global_annual_trend": round(global_trend, 4),
    }


def find_king_county_comps(
    subject: dict[str, Any],
    sales_df: pd.DataFrame,
    as_of_date: pd.Timestamp | None = None,
    trends: dict[str, Any] | None = None,
    max_comps: int = 5,
    min_similarity: float = 48.0,
) -> dict[str, Any]:
    """Find recent, genuinely comparable King County completed sales for a subject home."""
    ref_dt = as_of_date or sales_df["sale_date"].max()
    zipcode = str(subject.get("zipcode", "98103")).zfill(5)
    area_code = str(subject.get("area_code", ""))

    # Strictly use sales on or before as_of_date within trailing 365 days (or 540 days if sparse)
    window_365 = sales_df[
        (sales_df["sale_date"] <= ref_dt)
        & (sales_df["sale_date"] >= ref_dt - pd.Timedelta(days=365))
    ]

    pool = window_365[window_365["zipcode"] == zipcode]
    scope = f"ZIP {zipcode}"
    if len(pool) < 15 and area_code:
        pool = window_365[window_365["area_code"] == area_code]
        scope = f"Market Area {area_code}"
    if len(pool) < 10:
        # Broaden to 540 days in the same ZIP before giving up
        pool = sales_df[
            (sales_df["sale_date"] <= ref_dt)
            & (sales_df["sale_date"] >= ref_dt - pd.Timedelta(days=540))
            & (sales_df["zipcode"] == zipcode)
        ]

    if len(pool) == 0:
        return {
            "comps": [],
            "comp_estimate": None,
            "comp_count": 0,
            "comp_cv": None,
            "scope": scope,
            "warning": "Insufficient recent comparable sales in this ZIP code.",
        }

    subj_sqft = max(400.0, float(subject.get("sqft_living", 2000)))
    subj_lot = max(400.0, float(subject.get("sqft_lot", 6000)))
    subj_beds = float(subject.get("bedrooms", 3))
    subj_baths = float(subject.get("bathrooms", 2.0))
    subj_yr = float(subject.get("yr_built", 1995))
    subj_grade = float(subject.get("grade", 8))
    subj_cond = float(subject.get("condition", 3))

    # Pre-filter to avoid unrelated property sizes (> 2x or < 0.5x living area)
    pool = pool[
        (pool["sqft_living"] >= subj_sqft * 0.55)
        & (pool["sqft_living"] <= subj_sqft * 1.65)
    ].copy()

    if len(pool) == 0:
        return {
            "comps": [],
            "comp_estimate": None,
            "comp_count": 0,
            "comp_cv": None,
            "scope": scope,
            "warning": "No comparables with similar living area found in the past 12–18 months.",
        }

    days_old = np.maximum(0.0, (ref_dt - pool["sale_date"]).dt.days.astype(float))

    # Weighted normalized distance (lower = more similar)
    d_sqft = np.abs(pool["sqft_living"].values - subj_sqft) / subj_sqft
    d_lot = np.abs(np.log1p(pool["sqft_lot"].values) - np.log1p(subj_lot)) / 1.5
    d_beds = np.abs(pool["bedrooms"].values - subj_beds) / 2.0
    d_baths = np.abs(pool["bathrooms"].values - subj_baths) / 1.5
    d_age = np.abs(pool["yr_built"].values - subj_yr) / 45.0
    d_grade = np.abs(pool["grade"].values - subj_grade) / 2.5
    d_cond = np.abs(pool["condition"].values - subj_cond) / 2.0
    d_recency = days_old / 365.0
    d_zip = np.where(pool["zipcode"].values == zipcode, 0.0, 0.35)

    dist = (
        2.6 * d_sqft
        + 1.6 * d_grade
        + 1.1 * d_beds
        + 1.1 * d_baths
        + 0.9 * d_age
        + 0.7 * d_lot
        + 0.6 * d_cond
        + 0.8 * d_recency
        + 1.2 * d_zip
    )
    sim_score = np.round(100.0 / (1.0 + 0.5 * dist), 1)
    pool["similarity_score"] = sim_score
    pool["days_old"] = days_old

    # Keep only genuinely comparable homes above min_similarity
    pool = pool[pool["similarity_score"] >= min_similarity].sort_values(
        "similarity_score", ascending=False
    ).head(max_comps)

    if len(pool) == 0:
        return {
            "comps": [],
            "comp_estimate": None,
            "comp_count": 0,
            "comp_cv": None,
            "scope": scope,
            "warning": "No sufficiently similar comparable sales met the quality threshold.",
        }

    # Local time-adjustment for each comp's sale date
    annual_trend = 0.0
    if trends:
        annual_trend = float(
            trends.get("zip_annual_trends", {}).get(
                zipcode,
                trends.get("area_annual_trends", {}).get(area_code, 0.0),
            )
        )

    time_factors = 1.0 + annual_trend * (pool["days_old"].values / 365.0)
    adj_ppsf = pool["price_per_sqft"].values * time_factors
    implied_prices = adj_ppsf * subj_sqft

    weights = np.maximum(pool["similarity_score"].values - 40.0, 1.0)
    comp_estimate = float(np.average(implied_prices, weights=weights))
    comp_std = float(np.std(implied_prices)) if len(implied_prices) > 1 else 0.0
    comp_cv = float(comp_std / comp_estimate) if comp_estimate > 0 else 0.0

    comps_list = []
    for (_, r), adj_p in zip(pool.iterrows(), implied_prices):
        comps_list.append(
            {
                "sale_price": round(float(r["price"]), 2),
                "time_adjusted_implied": round(float(adj_p), 2),
                "sale_date": r["sale_date"].strftime("%Y-%m-%d"),
                "sqft_living": int(r["sqft_living"]),
                "bedrooms": int(r["bedrooms"]),
                "bathrooms": float(r["bathrooms"]),
                "zipcode": str(r["zipcode"]),
                "yr_built": int(r["yr_built"]),
                "grade": int(r["grade"]),
                "similarity_score": float(r["similarity_score"]),
                "price_per_sqft": round(float(r["price_per_sqft"]), 2),
            }
        )

    return {
        "comps": comps_list,
        "comp_estimate": round(comp_estimate, 2),
        "comp_count": int(len(comps_list)),
        "comp_cv": round(comp_cv, 4),
        "local_annual_trend_pct": round(annual_trend * 100.0, 2),
        "scope": scope,
        "warning": None if len(comps_list) >= 3 else "Limited recent comparable sales; ML model carries higher weight.",
    }


def find_ames_comps(
    subject: dict[str, Any],
    ames_df: pd.DataFrame,
    max_comps: int = 5,
    min_similarity: float = 48.0,
) -> dict[str, Any]:
    """Find comparable historical sales in Ames, IA (2006-2010 dataset)."""
    nb = str(subject.get("neighborhood", "NAmes"))
    pool = ames_df[ames_df["Neighborhood"] == nb].copy()
    if len(pool) < 5:
        pool = ames_df.copy()

    subj_sqft = max(400.0, float(subject.get("sqft_living", 1600)))
    subj_beds = float(subject.get("bedrooms", 3))
    subj_baths = float(subject.get("bathrooms", 2))
    subj_yr = float(subject.get("yr_built", 1995))
    subj_qual = float(subject.get("overall_qual", 7))

    pool = pool[
        (pool["Gr Liv Area"] >= subj_sqft * 0.55)
        & (pool["Gr Liv Area"] <= subj_sqft * 1.65)
    ].copy()

    if len(pool) == 0:
        return {"comps": [], "comp_estimate": None, "comp_count": 0, "comp_cv": None, "scope": nb, "warning": "No similar Ames comparables found."}

    d_sqft = np.abs(pool["Gr Liv Area"].values - subj_sqft) / subj_sqft
    d_beds = np.abs(pool["Bedroom AbvGr"].values - subj_beds) / 2.0
    d_baths = np.abs(pool["Full Bath"].values - subj_baths) / 1.5
    d_age = np.abs(pool["Year Built"].values - subj_yr) / 30.0
    d_qual = np.abs(pool["Overall Qual"].values - subj_qual) / 2.5

    dist = 2.6 * d_sqft + 1.6 * d_qual + 1.0 * d_beds + 1.0 * d_baths + 0.9 * d_age
    pool["similarity_score"] = np.round(100.0 / (1.0 + dist), 1)
    pool = pool[pool["similarity_score"] >= min_similarity].sort_values("similarity_score", ascending=False).head(max_comps)

    if len(pool) == 0:
        return {"comps": [], "comp_estimate": None, "comp_count": 0, "comp_cv": None, "scope": nb, "warning": "No Ames comparables met similarity threshold."}

    implied = pool["price_per_sqft"].values * subj_sqft
    weights = np.maximum(pool["similarity_score"].values - 40.0, 1.0)
    comp_est = float(np.average(implied, weights=weights))
    comp_cv = float(np.std(implied) / comp_est) if len(implied) > 1 and comp_est > 0 else 0.0

    comps_list = [
        {
            "sale_price": round(float(r["SalePrice"]), 2),
            "sale_date": r["sale_date"].strftime("%Y-%m-%d") if pd.notna(r.get("sale_date")) else f"{int(r['Yr Sold'])}",
            "sqft_living": int(r["Gr Liv Area"]),
            "bedrooms": int(r["Bedroom AbvGr"]),
            "bathrooms": int(r["Full Bath"]),
            "zipcode": str(r["Neighborhood"]),
            "yr_built": int(r["Year Built"]),
            "grade": int(r["Overall Qual"]),
            "similarity_score": float(r["similarity_score"]),
            "price_per_sqft": round(float(r["price_per_sqft"]), 2),
        }
        for _, r in pool.iterrows()
    ]

    return {
        "comps": comps_list,
        "comp_estimate": round(comp_est, 2),
        "comp_count": int(len(comps_list)),
        "comp_cv": round(comp_cv, 4),
        "local_annual_trend_pct": 0.0,
        "scope": f"{nb}, Ames, IA",
        "warning": None if len(comps_list) >= 3 else "Limited historical comparables in this neighborhood.",
    }
