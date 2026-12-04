"""Build the 50-state US location database, FHFA HPI factors, and coverage registry."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sys
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.data_loader import US_STATE_ABBREV

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.registry")

PROCESSED_DIR = BASE_DIR / "data" / "processed"
EXT_NW_DIR = BASE_DIR / "data" / "external" / "nationwide"
MODELS_DIR = BASE_DIR / "models"
OUTPUTS_DIR = BASE_DIR / "outputs"

FIFTY_STATES_DC = {k: v for k, v in US_STATE_ABBREV.items() if v not in {"PR", "VI", "GU"}}
ABBREV_TO_STATE = {v: k for k, v in FIFTY_STATES_DC.items()}


def build_fhfa_factors() -> dict[str, Any]:
    """Compute state-level FHFA HPI growth factors from 2022 Q1 to latest 2026 Q3."""
    hpi = pd.read_csv(
        EXT_NW_DIR / "fhfa_hpi_state.csv",
        header=None,
        names=["abbrev", "yr", "qtr", "index_nsa"],
    )
    hpi["yr"] = pd.to_numeric(hpi["yr"], errors="coerce")
    hpi["qtr"] = pd.to_numeric(hpi["qtr"], errors="coerce")
    hpi["index_nsa"] = pd.to_numeric(hpi["index_nsa"], errors="coerce")
    hpi = hpi.dropna().copy()

    latest_yr = int(hpi["yr"].max())
    latest_qtr = int(hpi[hpi["yr"] == latest_yr]["qtr"].max())
    base_2022 = hpi[(hpi["yr"] == 2022) & (hpi["qtr"] == 1)].set_index("abbrev")["index_nsa"].to_dict()
    latest_map = hpi[(hpi["yr"] == latest_yr) & (hpi["qtr"] == latest_qtr)].set_index("abbrev")["index_nsa"].to_dict()

    factors: dict[str, Any] = {}
    for state_name, abbrev in FIFTY_STATES_DC.items():
        idx_base = base_2022.get(abbrev)
        idx_latest = latest_map.get(abbrev)
        if idx_base and idx_latest and idx_base > 0:
            factors[state_name] = {
                "abbrev": abbrev,
                "hpi_2022_q1": round(float(idx_base), 2),
                "hpi_latest": round(float(idx_latest), 2),
                "latest_period": f"{latest_yr} Q{latest_qtr}",
                "factor_2022_to_latest": round(float(idx_latest / idx_base), 4),
            }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with open(MODELS_DIR / "fhfa_state_factors.json", "w", encoding="utf-8") as f:
        json.dump(factors, f, indent=2)
    logger.info("Saved FHFA HPI factors for %d states (%s Q%s).", len(factors), latest_yr, latest_qtr)
    return factors


def build_realtor_market_context() -> dict[str, Any]:
    """Summarize latest Realtor.com state & county listing market context (strictly non-sold)."""
    rs = pd.read_csv(EXT_NW_DIR / "realtor_state_history.csv", low_memory=False)
    latest_m = int(rs["month_date_yyyymm"].max())
    rs_cur = rs[rs["month_date_yyyymm"] == latest_m]

    state_ctx = {}
    for _, r in rs_cur.iterrows():
        st_name = str(r.get("state", "")).strip().title()
        # Handle "District Of Columbia"
        if st_name == "District Of Columbia":
            st_name = "District of Columbia"
        if st_name in FIFTY_STATES_DC:
            state_ctx[st_name] = {
                "month": latest_m,
                "median_listing_price": float(r["median_listing_price"]) if pd.notna(r.get("median_listing_price")) else None,
                "median_listing_ppsf": float(r["median_listing_price_per_square_foot"]) if pd.notna(r.get("median_listing_price_per_square_foot")) else None,
                "active_listing_count": int(r["active_listing_count"]) if pd.notna(r.get("active_listing_count")) else None,
                "median_days_on_market": int(r["median_days_on_market"]) if pd.notna(r.get("median_days_on_market")) else None,
            }

    with open(MODELS_DIR / "realtor_state_context.json", "w", encoding="utf-8") as f:
        json.dump(state_ctx, f, indent=2)
    logger.info("Saved Realtor.com state context for %d states (month %d).", len(state_ctx), latest_m)
    return state_ctx


def build_nationwide_location_db() -> dict[str, Any]:
    """Build a complete 50-state location index (states, counties, cities, ZIP codes)."""
    df_usa = pd.read_pickle(PROCESSED_DIR / "usa_listings_clean.pkl")
    df_kc = pd.read_pickle(PROCESSED_DIR / "king_county_modern_2022_2026.pkl")
    rc = pd.read_csv(EXT_NW_DIR / "realtor_county_current.csv", usecols=["county_name"], low_memory=False)

    # 1. All 50 states + DC
    states = [
        {"state": st, "abbrev": ab, "label": f"{st} ({ab})"}
        for st, ab in sorted(FIFTY_STATES_DC.items())
    ]

    # 2. All US counties from Realtor.com county table (e.g. "king, wa" -> "King County, Washington")
    counties = []
    for raw_c in rc["county_name"].dropna().astype(str).unique():
        if "," in raw_c:
            c_part, st_ab = [p.strip() for p in raw_c.split(",", 1)]
            st_ab_up = st_ab.upper()
            st_full = ABBREV_TO_STATE.get(st_ab_up)
            if st_full:
                counties.append({
                    "county": c_part.title(),
                    "state": st_full,
                    "abbrev": st_ab_up,
                    "label": f"{c_part.title()} County, {st_full}",
                })

    # 3. Cities across all 50 states (top 8,000 by record count)
    valid_usa = df_usa[df_usa["state"].astype(str).isin(FIFTY_STATES_DC) & df_usa["city"].notna()]
    city_agg = (
        valid_usa.groupby(["city", "state"], observed=True)
        .agg(count=("price", "count"), primary_zip=("zip_code", "first"))
        .reset_index()
        .sort_values("count", ascending=False)
        .head(8000)
    )
    cities = [
        {
            "city": str(r["city"]),
            "state": str(r["state"]),
            "abbrev": FIFTY_STATES_DC[str(r["state"])],
            "zip_code": str(r["primary_zip"]) if pd.notna(r["primary_zip"]) else None,
            "label": f"{r['city']}, {r['state']}",
        }
        for _, r in city_agg.iterrows()
    ]

    # 4. ZIP -> (city, state) lookup across all 50 states
    zip_agg = (
        valid_usa[valid_usa["zip_code"].notna()]
        .groupby("zip_code", observed=True)
        .agg(state=("state", "first"), city=("city", "first"))
        .reset_index()
    )
    zip_map: dict[str, dict[str, str]] = {}
    for _, r in zip_agg.iterrows():
        zc = str(r["zip_code"]).zfill(5)
        st = str(r["state"])
        if st in FIFTY_STATES_DC:
            zip_map[zc] = {
                "zip_code": zc,
                "city": str(r["city"]) if pd.notna(r["city"]) else "",
                "state": st,
                "abbrev": FIFTY_STATES_DC[st],
            }

    # Ensure all modern King County ZIPs are explicitly mapped
    for zc in df_kc["zipcode"].astype(str).str.zfill(5).unique():
        if zc not in zip_map:
            zip_map[zc] = {
                "zip_code": zc,
                "city": "Seattle Area",
                "state": "Washington",
                "abbrev": "WA",
            }

    loc_db = {
        "states": states,
        "counties": counties,
        "cities": cities,
        "zip_map": zip_map,
    }
    pd.to_pickle(loc_db, PROCESSED_DIR / "nationwide_locations.pkl")
    logger.info(
        "Built 50-state location DB: %d states/DC, %d counties, %d cities, %d ZIPs.",
        len(states), len(counties), len(cities), len(zip_map),
    )
    return loc_db


if __name__ == "__main__":
    build_fhfa_factors()
    build_realtor_market_context()
    build_nationwide_location_db()
