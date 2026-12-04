"""FastAPI backend for EstateIQ real estate marketplace & AI valuation platform."""

from __future__ import annotations

from contextlib import asynccontextmanager
import math
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from api.auth_db import authenticate_user, create_user, init_db
from api.location_service import (
    autocomplete_locations,
    get_location_index,
    resolve_valuation_location,
)
from api.data_service import (
    get_ames_df,
    get_kc_df,
    get_model_metadata,
    get_trained_model,
    get_usa_df,
    predict_regional_valuation,
    serialize_usa_row,
)
from modules.forecasting import build_ames_quarterly_series, build_king_county_monthly_series


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    # Pre-warm caches on startup for snappy API responses
    get_usa_df()
    get_kc_df()
    get_ames_df()
    get_model_metadata()
    get_trained_model("king_county")
    get_trained_model("ames")
    get_location_index()
    yield


app = FastAPI(
    title="EstateIQ API",
    description="Real Estate Marketplace & AI Valuation API powered by real US datasets and Scikit-learn models.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ValuationRequest(BaseModel):
    region: Literal["king_county", "ames", "nationwide"]
    state: str | None = None
    zipcode: str | None = "98103"
    neighborhood: str | None = "NAmes"
    bedrooms: float = Field(default=3, ge=1, le=12)
    bathrooms: float = Field(default=2.0, ge=0.5, le=10)
    sqft_living: float = Field(default=2000, ge=300, le=15000)
    sqft_lot: float = Field(default=6000, ge=400, le=500000)
    sqft_basement: float = Field(default=0, ge=0, le=6000)
    floors: float = Field(default=1.5, ge=1, le=4)
    yr_built: int = Field(default=1992, ge=1880, le=2026)
    yr_renovated: int = Field(default=0, ge=0, le=2026)
    condition: int = Field(default=3, ge=1, le=9)
    grade: int = Field(default=7, ge=1, le=13)
    overall_qual: int = Field(default=7, ge=1, le=10)
    view: int = Field(default=0, ge=0, le=4)
    waterfront: int = Field(default=0, ge=0, le=1)
    garage_cars: int = Field(default=2, ge=0, le=5)
    garage_area: float = Field(default=480, ge=0, le=2000)
    bldg_type: str = "1Fam"
    exter_qual: str = "Gd"
    kitchen_qual: str = "Gd"


class CompareItem(BaseModel):
    source: Literal["usa", "king_county", "ames"]
    id: int


class CompareRequest(BaseModel):
    items: list[CompareItem] = Field(..., min_length=2, max_length=3)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class LocationResolveRequest(BaseModel):
    query: str


@app.get("/api/location/autocomplete")
def location_autocomplete(
    q: str = Query(default=""),
    limit: int = Query(default=8, ge=1, le=15),
) -> dict[str, Any]:
    return {"suggestions": autocomplete_locations(q, limit=limit)}


@app.post("/api/location/resolve")
def location_resolve(req: LocationResolveRequest) -> dict[str, Any]:
    return resolve_valuation_location(req.query)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "usa_records": len(get_usa_df()),
        "king_county_records": len(get_kc_df()),
        "ames_records": len(get_ames_df()),
    }


@app.get("/api/properties/filters/meta")
def filter_metadata() -> dict[str, Any]:
    df = get_usa_df()
    states = sorted(df["state"].dropna().astype(str).unique().tolist())
    top_cities = df["city"].dropna().astype(str).value_counts().head(40).index.tolist()
    return {
        "states": states,
        "popular_cities": top_cities,
        "statuses": ["for_sale", "sold", "ready_to_build"],
        "price_bounds": {"min": 10_000, "max": 10_000_000},
    }


@app.get("/api/properties/search")
def search_properties(
    location: str = Query(default="", description="City, State, or ZIP code search"),
    state: str = Query(default=""),
    status: str = Query(default=""),
    min_price: float = Query(default=0, ge=0),
    max_price: float = Query(default=50_000_000, ge=0),
    min_beds: int = Query(default=0, ge=0),
    min_baths: float = Query(default=0, ge=0),
    min_sqft: float = Query(default=0, ge=0),
    sort: Literal["price_asc", "price_desc", "size_desc", "featured"] = "featured",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=36),
) -> dict[str, Any]:
    df = get_usa_df()
    mask = (df["price"] >= min_price) & (df["price"] <= max_price)

    if state and state != "All":
        mask &= df["state"].astype(str).str.lower() == state.strip().lower()
    if status and status != "All":
        mask &= df["status"].astype(str) == status.strip()
    if min_beds > 0:
        mask &= df["bed"].fillna(0) >= min_beds
    if min_baths > 0:
        mask &= df["bath"].fillna(0) >= min_baths
    if min_sqft > 0:
        mask &= df["house_size"].fillna(0) >= min_sqft

    filtered = df[mask]

    if location.strip():
        q = location.strip().lower()
        if "," in q:
            parts = [p.strip() for p in q.split(",", 1)]
            city_q, state_q = parts[0], parts[1]
            loc_mask = pd.Series(True, index=filtered.index)
            if city_q:
                loc_mask &= filtered["city"].astype(str).str.lower().str.contains(city_q, na=False)
            if state_q:
                loc_mask &= filtered["state"].astype(str).str.lower().str.contains(state_q, na=False)
        else:
            loc_mask = (
                filtered["city"].astype(str).str.lower().str.contains(q, na=False)
                | filtered["state"].astype(str).str.lower().str.contains(q, na=False)
                | filtered["zip_code"].astype(str).str.contains(q, na=False)
            )
        filtered = filtered[loc_mask]

    # Prefer listings with complete bed/bath/size when sorting by "featured"
    if sort == "featured":
        complete = filtered[filtered["bed"].notna() & filtered["bath"].notna() & filtered["house_size"].notna()]
        if len(complete) >= page_size:
            filtered = complete
    elif sort == "price_asc":
        filtered = filtered.sort_values("price", ascending=True)
    elif sort == "price_desc":
        filtered = filtered.sort_values("price", ascending=False)
    elif sort == "size_desc":
        filtered = filtered.sort_values("house_size", ascending=False, na_position="last")

    total = int(len(filtered))
    total_pages = max(1, math.ceil(total / page_size))
    start = (page - 1) * page_size
    end = start + page_size
    page_slice = filtered.iloc[start:end]

    items = [serialize_usa_row(int(idx), row) for idx, row in page_slice.iterrows()]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "dataset_notice": "Historical & dataset property records from the USA Real Estate dataset (not live MLS availability).",
        "items": items,
    }


@app.get("/api/properties/{property_id}")
def get_property_detail(property_id: int) -> dict[str, Any]:
    df = get_usa_df()
    if property_id < 0 or property_id >= len(df):
        raise HTTPException(status_code=404, detail="Property record not found.")

    row = df.iloc[property_id]
    prop = serialize_usa_row(property_id, row)

    # Similar properties in the same state (and city if possible) with close price
    state_str = prop["state"]
    price = prop["price"] or 300_000
    same_state = df[(df["state"].astype(str) == state_str) & (df.index != property_id)]
    same_city = same_state[same_state["city"].astype(str) == prop["city"]]
    pool = same_city if len(same_city) >= 4 else same_state
    pool = pool[pool["house_size"].notna() & pool["bed"].notna()].copy()

    if len(pool) > 0:
        pool["price_gap"] = (pool["price"] - price).abs()
        similar_df = pool.sort_values("price_gap").head(4)
        similar = [serialize_usa_row(int(idx), r) for idx, r in similar_df.iterrows()]
    else:
        similar = []

    # Check if regional ML valuation is directly supported for this location
    city_l = (prop["city"] or "").lower()
    state_l = (prop["state"] or "").lower()
    supported_region = None
    if state_l == "iowa" and "ames" in city_l:
        supported_region = "ames"
    elif state_l == "washington" and (prop["zip_code"] or "").startswith(("980", "981")):
        supported_region = "king_county"

    prop["supported_valuation_region"] = supported_region
    return {"property": prop, "similar_properties": similar}


@app.get("/api/valuation/options")
def valuation_options() -> dict[str, Any]:
    df_kc = get_kc_df()
    df_ames = get_ames_df()
    meta = get_model_metadata()
    return {
        "markets": [
            {
                "key": "king_county",
                "label": "King County, Washington (Seattle Metro)",
                "zipcodes": sorted(df_kc["zipcode"].unique().tolist()),
                "model_name": meta["king_county"]["best_model_name"],
                "metrics": meta["king_county"]["best_metrics"],
                "training_period": "May 2014 – May 2015",
            },
            {
                "key": "ames",
                "label": "Ames, Iowa",
                "neighborhoods": sorted(df_ames["Neighborhood"].unique().tolist()),
                "model_name": meta["ames"]["best_model_name"],
                "metrics": meta["ames"]["best_metrics"],
                "training_period": "2006 – 2010",
            },
        ]
    }


@app.post("/api/valuation/predict")
def predict_valuation(req: ValuationRequest) -> dict[str, Any]:
    try:
        return predict_regional_valuation(req.region, req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/compare/catalog")
def compare_catalog(
    source: Literal["king_county", "ames", "usa"] = "king_county",
    query: str = "",
    limit: int = Query(default=24, ge=4, le=60),
) -> dict[str, Any]:
    if source == "king_county":
        df = get_kc_df()
        sub = df if not query.strip() else df[df["zipcode"].str.contains(query.strip(), na=False)]
        sub = sub.head(limit)
        items = [
            {
                "id": int(idx),
                "source": "king_county",
                "title": f"King County ZIP {r['zipcode']} • {int(r['bedrooms'])}bd/{r['bathrooms']:.1f}ba",
                "price": float(r["price"]),
                "location": f"King County, WA {r['zipcode']}",
                "bedrooms": float(r["bedrooms"]),
                "bathrooms": float(r["bathrooms"]),
                "sqft_living": float(r["sqft_living"]),
                "sqft_lot": float(r["sqft_lot"]),
                "year_built": int(r["yr_built"]),
                "condition": f"Condition {int(r['condition'])}/5 • Grade {int(r['grade'])}/13",
            }
            for idx, r in sub.iterrows()
        ]
        return {"items": items}

    if source == "ames":
        df = get_ames_df()
        sub = df if not query.strip() else df[df["Neighborhood"].str.lower().str.contains(query.strip().lower(), na=False)]
        sub = sub.head(limit)
        items = [
            {
                "id": int(idx),
                "source": "ames",
                "title": f"{r['Neighborhood']} • {int(r['Bedroom AbvGr'])}bd/{int(r['Full Bath'])}ba",
                "price": float(r["SalePrice"]),
                "location": f"{r['Neighborhood']}, Ames, IA",
                "bedrooms": float(r["Bedroom AbvGr"]),
                "bathrooms": float(r["Full Bath"]),
                "sqft_living": float(r["Gr Liv Area"]),
                "sqft_lot": float(r["Lot Area"]),
                "year_built": int(r["Year Built"]),
                "condition": f"Quality {int(r['Overall Qual'])}/10 • Cond {int(r['Overall Cond'])}/9",
            }
            for idx, r in sub.iterrows()
        ]
        return {"items": items}

    df = get_usa_df()
    sub = df[df["bed"].notna() & df["bath"].notna() & df["house_size"].notna()]
    if query.strip():
        q = query.strip().lower()
        sub = sub[sub["city"].astype(str).str.lower().str.contains(q, na=False) | sub["state"].astype(str).str.lower().str.contains(q, na=False)]
    sub = sub.head(limit)
    items = [
        {
            "id": int(idx),
            "source": "usa",
            "title": f"{r['city']}, {r['state']} • {int(r['bed'])}bd/{r['bath']:.0f}ba",
            "price": float(r["price"]),
            "location": f"{r['city']}, {r['state']}",
            "bedrooms": float(r["bed"]),
            "bathrooms": float(r["bath"]),
            "sqft_living": float(r["house_size"]),
            "sqft_lot": float(r["acre_lot"] * 43560) if pd.notna(r["acre_lot"]) else None,
            "year_built": None,
            "condition": f"Status: {r['status']}",
        }
        for idx, r in sub.iterrows()
    ]
    return {"items": items}


@app.post("/api/compare")
def compare_properties(req: CompareRequest) -> dict[str, Any]:
    df_kc = get_kc_df()
    df_ames = get_ames_df()
    df_usa = get_usa_df()
    results = []

    for item in req.items:
        if item.source == "king_county":
            if item.id < 0 or item.id >= len(df_kc):
                raise HTTPException(status_code=404, detail=f"King County record {item.id} not found.")
            r = df_kc.iloc[item.id]
            results.append(
                {
                    "id": item.id,
                    "source": "king_county",
                    "title": f"King County Home (ZIP {r['zipcode']})",
                    "price": float(r["price"]),
                    "location": f"King County, WA {r['zipcode']}",
                    "bedrooms": float(r["bedrooms"]),
                    "bathrooms": float(r["bathrooms"]),
                    "sqft_living": float(r["sqft_living"]),
                    "sqft_lot": float(r["sqft_lot"]),
                    "year_built": int(r["yr_built"]),
                    "condition": f"Condition {int(r['condition'])}/5 • Grade {int(r['grade'])}/13",
                    "price_per_sqft": round(float(r["price_per_sqft"]), 2),
                }
            )
        elif item.source == "ames":
            if item.id < 0 or item.id >= len(df_ames):
                raise HTTPException(status_code=404, detail=f"Ames record {item.id} not found.")
            r = df_ames.iloc[item.id]
            results.append(
                {
                    "id": item.id,
                    "source": "ames",
                    "title": f"{r['Neighborhood']} Residence",
                    "price": float(r["SalePrice"]),
                    "location": f"{r['Neighborhood']}, Ames, IA",
                    "bedrooms": float(r["Bedroom AbvGr"]),
                    "bathrooms": float(r["Full Bath"]),
                    "sqft_living": float(r["Gr Liv Area"]),
                    "sqft_lot": float(r["Lot Area"]),
                    "year_built": int(r["Year Built"]),
                    "condition": f"Quality {int(r['Overall Qual'])}/10 • Cond {int(r['Overall Cond'])}/9",
                    "price_per_sqft": round(float(r["price_per_sqft"]), 2),
                }
            )
        else:
            if item.id < 0 or item.id >= len(df_usa):
                raise HTTPException(status_code=404, detail=f"USA record {item.id} not found.")
            r = df_usa.iloc[item.id]
            results.append(
                {
                    "id": item.id,
                    "source": "usa",
                    "title": f"{r['city']}, {r['state']}",
                    "price": float(r["price"]),
                    "location": f"{r['city']}, {r['state']} {r['zip_code'] or ''}".strip(),
                    "bedrooms": float(r["bed"]) if pd.notna(r["bed"]) else None,
                    "bathrooms": float(r["bath"]) if pd.notna(r["bath"]) else None,
                    "sqft_living": float(r["house_size"]) if pd.notna(r["house_size"]) else None,
                    "sqft_lot": round(float(r["acre_lot"] * 43560), 0) if pd.notna(r["acre_lot"]) else None,
                    "year_built": None,
                    "condition": f"Dataset Status: {r['status']}",
                    "price_per_sqft": round(float(r["price_per_sqft"]), 2) if pd.notna(r["price_per_sqft"]) else None,
                }
            )

    return {"compared": results}


@app.get("/api/market/insights")
def market_insights() -> dict[str, Any]:
    df_usa = get_usa_df()
    df_kc = get_kc_df()
    df_ames = get_ames_df()

    state_agg = (
        df_usa.groupby("state", observed=True)
        .agg(
            listing_count=("price", "count"),
            median_price=("price", "median"),
            avg_price=("price", "mean"),
            median_ppsf=("price_per_sqft", "median"),
        )
        .reset_index()
    )
    top_states = (
        state_agg[state_agg["listing_count"] >= 500]
        .sort_values("listing_count", ascending=False)
        .head(10)
    )

    kc_monthly = build_king_county_monthly_series(df_kc)
    ames_quarterly = build_ames_quarterly_series(df_ames)

    return {
        "national_summary": {
            "total_records": int(len(df_usa)),
            "states_covered": int(df_usa["state"].nunique()),
            "median_listing_price": round(float(df_usa["price"].median()), 0),
            "avg_listing_price": round(float(df_usa["price"].mean()), 0),
            "median_house_size": round(float(df_usa["house_size"].median(skipna=True)), 0),
            "note": "Aggregated from historical USA Real Estate dataset listings.",
        },
        "top_markets": [
            {
                "state": str(r["state"]),
                "listing_count": int(r["listing_count"]),
                "median_price": round(float(r["median_price"]), 0),
                "avg_price": round(float(r["avg_price"]), 0),
                "median_ppsf": round(float(r["median_ppsf"]), 0) if pd.notna(r["median_ppsf"]) else None,
            }
            for _, r in top_states.iterrows()
        ],
        "king_county_trend": [
            {"period": r["month"].strftime("%b %Y"), "median_price": round(float(r["median_price"]), 0), "sales": int(r["sales_count"])}
            for _, r in kc_monthly.iterrows()
        ],
        "ames_trend": [
            {"period": r["quarter"].strftime("%Y Q") + str((r["quarter"].month - 1) // 3 + 1), "median_price": round(float(r["median_price"]), 0), "sales": int(r["sales_count"])}
            for _, r in ames_quarterly.iterrows()
        ],
    }


@app.post("/api/auth/register")
def register(req: RegisterRequest) -> dict[str, Any]:
    try:
        user = create_user(req.full_name, req.email, req.password)
        return {"user": user, "message": "Account created successfully."}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/auth/login")
def login(req: LoginRequest) -> dict[str, Any]:
    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return {"user": user, "message": "Signed in successfully."}


@app.get("/api/admin/monitoring")
def admin_monitoring() -> dict[str, Any]:
    """Internal model monitoring endpoint (R2, MAE, RMSE, MdAPE, within 5/10/15%, 50-state coverage)."""
    import json
    from pathlib import Path

    meta = get_model_metadata()
    nw_path = Path(__file__).resolve().parent.parent / "outputs" / "nationwide_coverage_report.json"
    nw_report = json.loads(nw_path.read_text(encoding="utf-8")) if nw_path.exists() else {}
    return {
        "model_version": "v4.0-nationwide-hierarchical",
        "regions": meta,
        "nationwide": nw_report,
    }
