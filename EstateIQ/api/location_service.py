"""Nationwide 50-state location autocomplete and coverage-aware routing service."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any

import pandas as pd

from api.data_service import get_ames_df, get_kc_df
from modules.data_loader import US_STATE_ABBREV

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"

FIFTY_STATES_DC = {k: v for k, v in US_STATE_ABBREV.items() if v not in {"PR", "VI", "GU"}}
ABBREV_TO_STATE = {v: k for k, v in FIFTY_STATES_DC.items()}

KING_COUNTY_CITY_ZIPS: dict[str, str] = {
    "seattle": "98103", "bellevue": "98004", "kirkland": "98033", "redmond": "98052",
    "renton": "98056", "kent": "98031", "federal way": "98003", "auburn": "98002",
    "shoreline": "98155", "burien": "98166", "mercer island": "98040", "issaquah": "98027",
    "sammamish": "98074", "woodinville": "98072", "bothell": "98011", "tukwila": "98168",
    "seatac": "98188", "des moines": "98198", "covington": "98042", "maple valley": "98038",
    "snoqualmie": "98065", "north bend": "98045", "enumclaw": "98022", "vashon": "98070",
    "kenmore": "98028", "lake forest park": "98155", "medina": "98039", "newcastle": "98059",
    "duvall": "98019", "carnation": "98014", "fall city": "98024", "black diamond": "98010",
    "king county": "98103",
}

AMES_NEIGHBORHOOD_NAMES: dict[str, str] = {
    "NAmes": "North Ames", "CollgCr": "College Creek", "OldTown": "Old Town",
    "Edwards": "Edwards", "Somerst": "Somerset", "NridgHt": "Northridge Heights",
    "Gilbert": "Gilbert", "Sawyer": "Sawyer", "NWAmes": "Northwest Ames",
    "SawyerW": "Sawyer West", "Mitchel": "Mitchell", "BrkSide": "Brookside",
    "Crawfor": "Crawford", "IDOTRR": "Iowa DOT & Rail Road", "Timber": "Timberland",
    "NoRidge": "Northridge", "StoneBr": "Stone Brook", "SWISU": "South & West of ISU",
    "ClearCr": "Clear Creek", "MeadowV": "Meadow Village", "BrDale": "Briardale",
    "Blmngtn": "Bloomington Heights", "Veenker": "Veenker", "NPkVill": "Northpark Villa",
    "Blueste": "Bluestem",
}

AMES_ZIPS = {"50010", "50011", "50012", "50013", "50014"}


@lru_cache(maxsize=1)
def get_coverage_registry() -> dict[str, Any]:
    path = MODELS_DIR / "nationwide_coverage_registry.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_location_index() -> dict[str, Any]:
    df_kc = get_kc_df()
    df_ames = get_ames_df()
    nw_loc = pd.read_pickle(PROCESSED_DIR / "nationwide_locations.pkl")
    return {
        "kc_zips_set": set(df_kc["zipcode"].astype(str).str.zfill(5).unique().tolist()),
        "ames_neighborhoods": sorted(df_ames["Neighborhood"].astype(str).unique().tolist()),
        "states": nw_loc["states"],
        "counties": nw_loc["counties"],
        "cities": nw_loc["cities"],
        "zip_map": nw_loc["zip_map"],
    }


def _is_state_supported(state_name: str) -> bool:
    reg = get_coverage_registry()
    info = reg.get(state_name)
    if not info:
        return False
    return info.get("tier") in {"tier_1_county", "tier_2_hpi_indexed"}


def autocomplete_locations(query: str, limit: int = 8) -> list[dict[str, Any]]:
    """50-state location autocomplete across states, counties, cities, and ZIP codes."""
    q = query.strip()
    if not q:
        return [
            {"label": "Seattle, Washington", "type": "city", "query": "Seattle, Washington", "valuation_supported": True},
            {"label": "Austin, Texas", "type": "city", "query": "Austin, Texas", "valuation_supported": True},
            {"label": "Miami, Florida", "type": "city", "query": "Miami, Florida", "valuation_supported": True},
            {"label": "Los Angeles, California", "type": "city", "query": "Los Angeles, California", "valuation_supported": True},
            {"label": "New York, New York", "type": "city", "query": "New York, New York", "valuation_supported": True},
            {"label": "Ames, Iowa", "type": "city", "query": "Ames, Iowa", "valuation_supported": True},
        ][:limit]

    ql = q.lower()
    idx = get_location_index()
    results: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(item: dict[str, Any]) -> None:
        key = item["label"].lower()
        if key not in seen and len(results) < limit:
            seen.add(key)
            results.append(item)

    # 1. 5-digit or prefix ZIP code match across all 50 states
    if re.fullmatch(r"\d{1,5}", ql):
        for zc, info in idx["zip_map"].items():
            if zc.startswith(ql):
                city_str = f"{info['city']}, " if info["city"] else ""
                _add({
                    "label": f"ZIP {zc} ({city_str}{info['state']})",
                    "type": "zip",
                    "query": zc,
                    "valuation_supported": (zc in idx["kc_zips_set"]) or _is_state_supported(info["state"]),
                })
                if len(results) >= limit:
                    return results

    # 2. Exact state abbreviation or prefix match (CA -> California, TX -> Texas, FL -> Florida)
    for st in idx["states"]:
        if st["abbrev"].lower() == ql or st["state"].lower().startswith(ql):
            _add({
                "label": st["label"],
                "type": "state",
                "query": st["state"],
                "valuation_supported": _is_state_supported(st["state"]),
            })

    # 3. King County cities
    for city_key in sorted(KING_COUNTY_CITY_ZIPS.keys()):
        if city_key.startswith(ql):
            disp = city_key.title()
            _add({
                "label": f"{disp}, Washington",
                "type": "city",
                "query": f"{disp}, Washington",
                "valuation_supported": True,
            })

    # 4. Ames, IA & neighborhoods
    if "ames".startswith(ql):
        _add({"label": "Ames, Iowa", "type": "city", "query": "Ames, Iowa", "valuation_supported": True})

    # 5. US Cities across all 50 states
    for c in idx["cities"]:
        if c["city"].lower().startswith(ql) or c["label"].lower().startswith(ql):
            _add({
                "label": c["label"],
                "type": "city",
                "query": c["label"],
                "valuation_supported": _is_state_supported(c["state"]),
            })

    # 6. US Counties
    for co in idx["counties"]:
        if co["county"].lower().startswith(ql) or co["label"].lower().startswith(ql):
            _add({
                "label": co["label"],
                "type": "county",
                "query": co["label"],
                "valuation_supported": _is_state_supported(co["state"]),
            })

    return results[:limit]


def resolve_valuation_location(raw_query: str) -> dict[str, Any]:
    """Coverage-aware nationwide location resolver."""
    q = (raw_query or "").strip()
    if not q:
        return {
            "supported": False,
            "display_location": "",
            "region": None,
            "state": None,
            "zipcode": None,
            "neighborhood": None,
            "message_title": "Please enter a property location.",
            "message_body": "Enter a city, state, address, or ZIP code to continue.",
        }

    ql = q.lower()
    idx = get_location_index()
    reg = get_coverage_registry()

    # 1. Check for 5-digit ZIP code anywhere in query
    zip_match = re.search(r"\b(\d{5})\b", q)
    if zip_match:
        z = zip_match.group(1)
        if z in idx["kc_zips_set"]:
            return {
                "supported": True,
                "display_location": f"Seattle Area, Washington ({z})",
                "region": "king_county",
                "state": "Washington",
                "zipcode": z,
                "neighborhood": None,
                "message_title": None,
                "message_body": None,
            }
        if z in AMES_ZIPS:
            return {
                "supported": True,
                "display_location": f"Ames, Iowa ({z})",
                "region": "ames",
                "state": "Iowa",
                "zipcode": z,
                "neighborhood": "NAmes",
                "message_title": None,
                "message_body": None,
            }
        z_info = idx["zip_map"].get(z)
        if z_info:
            st = z_info["state"]
            if _is_state_supported(st):
                city_lbl = f"{z_info['city']}, " if z_info["city"] else ""
                return {
                    "supported": True,
                    "display_location": f"{city_lbl}{st} ({z})",
                    "region": "nationwide",
                    "state": st,
                    "zipcode": z,
                    "neighborhood": None,
                    "message_title": None,
                    "message_body": None,
                }
            return {
                "supported": False,
                "display_location": f"{st} ({z})",
                "region": None,
                "state": st,
                "zipcode": z,
                "neighborhood": None,
                "message_title": "Insufficient transaction data for this location.",
                "message_body": f"EstateIQ does not yet have sufficient verified sales data in {st} to generate a reliable valuation.",
            }

    # 2. King County cities
    for city_key, default_zip in KING_COUNTY_CITY_ZIPS.items():
        if re.search(rf"\b{re.escape(city_key)}\b", ql):
            return {
                "supported": True,
                "display_location": f"{city_key.title()}, Washington",
                "region": "king_county",
                "state": "Washington",
                "zipcode": default_zip,
                "neighborhood": None,
                "message_title": None,
                "message_body": None,
            }

    # 3. Ames, IA
    if re.search(r"\bames\b", ql):
        return {
            "supported": True,
            "display_location": "Ames, Iowa",
            "region": "ames",
            "state": "Iowa",
            "zipcode": None,
            "neighborhood": "NAmes",
            "message_title": None,
            "message_body": None,
        }

    # 4. City match across 50 states (e.g. "Austin, Texas", "Miami, Florida", "Austin")
    matched_city = None
    for c in idx["cities"]:
        if c["label"].lower() == ql or c["city"].lower() == ql:
            matched_city = c
            break
    if not matched_city:
        for c in idx["cities"]:
            if re.search(rf"\b{re.escape(c['city'].lower())}\b", ql):
                matched_city = c
                break

    if matched_city:
        st = matched_city["state"]
        if _is_state_supported(st):
            return {
                "supported": True,
                "display_location": matched_city["label"],
                "region": "nationwide",
                "state": st,
                "zipcode": matched_city.get("zip_code"),
                "neighborhood": None,
                "message_title": None,
                "message_body": None,
            }
        return {
            "supported": False,
            "display_location": matched_city["label"],
            "region": None,
            "state": st,
            "zipcode": matched_city.get("zip_code"),
            "neighborhood": None,
            "message_title": "Insufficient transaction data for this location.",
            "message_body": f"EstateIQ does not yet have sufficient verified sales data in {st} to generate a reliable valuation.",
        }

    # 5. State name or abbreviation match (e.g. "California", "CA", "Texas", "TX", "King County, Washington")
    matched_state = None
    for st_name, abbrev in FIFTY_STATES_DC.items():
        if ql == st_name.lower() or ql == abbrev.lower() or re.search(rf"\b{re.escape(st_name.lower())}\b", ql):
            matched_state = st_name
            break

    if matched_state:
        if _is_state_supported(matched_state):
            return {
                "supported": True,
                "display_location": matched_state,
                "region": "nationwide",
                "state": matched_state,
                "zipcode": None,
                "neighborhood": None,
                "message_title": None,
                "message_body": None,
            }
        return {
            "supported": False,
            "display_location": matched_state,
            "region": None,
            "state": matched_state,
            "zipcode": None,
            "neighborhood": None,
            "message_title": "Insufficient transaction data for this state.",
            "message_body": f"EstateIQ does not yet have sufficient verified completed-sale records in {matched_state} to provide a reliable property estimate.",
        }

    return {
        "supported": False,
        "display_location": q,
        "region": None,
        "state": None,
        "zipcode": None,
        "neighborhood": None,
        "message_title": "Location not recognized.",
        "message_body": "Please enter a valid US city, state, or 5-digit ZIP code.",
    }
