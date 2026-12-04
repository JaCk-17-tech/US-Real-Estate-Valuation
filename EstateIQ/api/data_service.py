"""Framework-agnostic cached data, model, and ML prediction service for FastAPI.

Reuses EstateIQ's existing processed datasets, feature engineering, preprocessing
pipelines, and persisted Joblib models without modifying original ML code.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from modules.comps_engine import find_ames_comps, find_king_county_comps
from modules.feature_engineering import (
    AMES_CATEGORICAL_FEATURES,
    AMES_NUMERIC_FEATURES,
    engineer_ames_features,
)
from scripts.train_modern_models import (
    MODERN_KC_CATEGORICAL,
    MODERN_KC_NUMERIC,
    engineer_modern_kc_features,
)
from modules.forecasting import build_ames_quarterly_series, build_king_county_monthly_series
from modules.preprocessing import clean_ames, clean_king_county, clean_usa_listings

PROCESSED_DIR = BASE_DIR / "data" / "processed"
EXTRACTED_DIR = PROCESSED_DIR / "extracted"
MODELS_DIR = BASE_DIR / "models"


@lru_cache(maxsize=1)
def get_usa_df() -> pd.DataFrame:
    """Load cleaned USA Real Estate dataset with stable integer index."""
    pkl_path = PROCESSED_DIR / "usa_listings_clean.pkl"
    if pkl_path.exists():
        df = pd.read_pickle(pkl_path)
    else:
        csv_path = EXTRACTED_DIR / "realtor-data.zip.csv"
        raw = pd.read_csv(
            csv_path,
            usecols=["status", "price", "bed", "bath", "acre_lot", "city", "state", "zip_code", "house_size", "prev_sold_date"],
            dtype={"status": "string", "city": "string", "state": "string", "zip_code": "string"},
            low_memory=False,
        )
        df = clean_usa_listings(raw)
    return df.reset_index(drop=True)


@lru_cache(maxsize=1)
def get_kc_df() -> pd.DataFrame:
    """Load cleaned King County historical sales dataset."""
    pkl_path = PROCESSED_DIR / "king_county_clean.pkl"
    if pkl_path.exists():
        df = pd.read_pickle(pkl_path)
    else:
        df = clean_king_county(pd.read_csv(EXTRACTED_DIR / "kc_house_data.csv"))
    return df.reset_index(drop=True)


@lru_cache(maxsize=1)
def get_ames_df() -> pd.DataFrame:
    """Load cleaned Ames Housing historical sales dataset."""
    pkl_path = PROCESSED_DIR / "ames_clean.pkl"
    if pkl_path.exists():
        df = pd.read_pickle(pkl_path)
    else:
        df = clean_ames(pd.read_csv(EXTRACTED_DIR / "AmesHousing.csv"))
    return df.reset_index(drop=True)


@lru_cache(maxsize=1)
def get_model_metadata() -> dict[str, Any]:
    """Load persisted model evaluation metadata."""
    with open(MODELS_DIR / "model_metadata.json", "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_modern_kc_df() -> pd.DataFrame:
    """Load modern 2022-2026 King County completed sales for comparable-sales search."""
    return pd.read_pickle(PROCESSED_DIR / "king_county_modern_2022_2026.pkl")


@lru_cache(maxsize=1)
def get_kc_trends() -> dict[str, Any]:
    """Load local ZIP/area time-adjustment trends and validated hybrid weights."""
    path = MODELS_DIR / "king_county_trends.json"
    if not path.exists():
        return {"optimal_w_ml": 0.85, "optimal_w_comps": 0.15}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_kc_inference_ref() -> dict[str, Any]:
    """Load recent 180-day King County reference $/sqft and ZIP defaults."""
    ref_path = MODELS_DIR / "king_county_inference_ref.json"
    if not ref_path.exists():
        return {}
    with open(ref_path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=4)
def get_trained_model(region_key: str):
    """Load persisted Joblib scikit-learn Pipeline."""
    if region_key == "king_county":
        filename = "king_county_model.pkl"
    elif region_key == "ames":
        filename = "ames_model.pkl"
    else:
        filename = "nationwide_base_model.pkl"
    return joblib.load(MODELS_DIR / filename)


@lru_cache(maxsize=1)
def get_nw_inference_ref() -> dict[str, Any]:
    path = MODELS_DIR / "nationwide_inference_ref.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_fhfa_factors() -> dict[str, Any]:
    path = MODELS_DIR / "fhfa_state_factors.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_nw_coverage_registry() -> dict[str, Any]:
    path = MODELS_DIR / "nationwide_coverage_registry.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _safe_float(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and np.isnan(val)) or pd.isna(val):
        return None
    return float(val)


def _safe_int(val: Any) -> int | None:
    if val is None or (isinstance(val, float) and np.isnan(val)) or pd.isna(val):
        return None
    return int(val)


def serialize_usa_row(idx: int, row: pd.Series) -> dict[str, Any]:
    """Convert a USA Real Estate row into a clean JSON-serializable property object."""
    prev_date = row.get("prev_sold_date")
    prev_date_str = prev_date.strftime("%Y-%m-%d") if pd.notna(prev_date) else None
    return {
        "id": int(idx),
        "source": "usa",
        "price": _safe_float(row.get("price")),
        "city": str(row.get("city")) if pd.notna(row.get("city")) else "Unknown City",
        "state": str(row.get("state")) if pd.notna(row.get("state")) else "",
        "zip_code": str(row.get("zip_code")) if pd.notna(row.get("zip_code")) else None,
        "bedrooms": _safe_float(row.get("bed")),
        "bathrooms": _safe_float(row.get("bath")),
        "house_size": _safe_float(row.get("house_size")),
        "acre_lot": _safe_float(row.get("acre_lot")),
        "price_per_sqft": _safe_float(row.get("price_per_sqft")),
        "status": str(row.get("status")) if pd.notna(row.get("status")) else "for_sale",
        "prev_sold_date": prev_date_str,
        "dataset_label": "Historical Dataset Listing (USA Real Estate)",
    }


def predict_regional_valuation(region: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Run ML valuation strictly within the supported regional market."""
    metadata = get_model_metadata()

    if region == "king_county":
        model = get_trained_model("king_county")
        reg_meta = metadata["king_county"]
        ref_lookup = get_kc_inference_ref()
        zipcode = str(payload.get("zipcode", "98103")).zfill(5)

        zip_defaults = ref_lookup.get("zip_defaults", {}).get(zipcode, {})
        area_code = ref_lookup.get("zip_area_mode", {}).get(zipcode, "1")
        subarea_code = ref_lookup.get("zip_subarea_mode", {}).get(zipcode, f"{area_code}_0")
        global_ppsf = float(ref_lookup.get("global_ppsf", 520.0))
        zip_ppsf = float(ref_lookup.get("zip_ppsf", {}).get(zipcode, global_ppsf))
        area_ppsf = float(ref_lookup.get("area_ppsf", {}).get(area_code, global_ppsf))
        subarea_ppsf = float(ref_lookup.get("subarea_ppsf", {}).get(subarea_code, area_ppsf))
        local_median = ref_lookup.get("zip_medians", {}).get(zipcode)

        sqft_living = float(payload.get("sqft_living", 2000))
        sqft_basement = float(payload.get("sqft_basement", 0))
        row = {
            "bedrooms": float(payload.get("bedrooms", 3)),
            "bathrooms": float(payload.get("bathrooms", 2.0)),
            "sqft_living": sqft_living,
            "sqft_lot": float(payload.get("sqft_lot", zip_defaults.get("sqft_lot", 6000))),
            "sqft_above": max(300.0, sqft_living - sqft_basement),
            "sqft_basement": sqft_basement,
            "garage_area": float(payload.get("garage_area", zip_defaults.get("garage_area", 440))),
            "porch_deck_sqft": float(zip_defaults.get("porch_deck_sqft", 200)),
            "fireplaces": float(zip_defaults.get("fireplaces", 1)),
            "traffic_noise": float(zip_defaults.get("traffic_noise", 0)),
            "floors": float(payload.get("floors", zip_defaults.get("floors", 2.0))),
            "waterfront": int(payload.get("waterfront", 0)),
            "view": int(payload.get("view", 0)),
            "condition": int(payload.get("condition", 3)),
            "grade": int(payload.get("grade", 8)),
            "yr_built": int(payload.get("yr_built", 1995)),
            "yr_renovated": int(payload.get("yr_renovated", 0)),
            "zipcode": zipcode,
            "area_code": area_code,
            "zip_ref_ppsf": zip_ppsf,
            "area_ref_ppsf": area_ppsf,
            "subarea_ref_ppsf": subarea_ppsf,
            "sale_year": 2026,
        }
        feat_df = engineer_modern_kc_features(pd.DataFrame([row]))
        X = feat_df[MODERN_KC_NUMERIC + MODERN_KC_CATEGORICAL]
        ml_pred = float(np.maximum(50_000.0, model.predict(X)[0]))

        # Comparable-sales search + local trend adjustment
        kc_sales = get_modern_kc_df()
        trends = get_kc_trends()
        comps_res = find_king_county_comps(
            subject=row,
            sales_df=kc_sales,
            trends=trends,
            max_comps=5,
            min_similarity=48.0,
        )

        w_ml = float(trends.get("optimal_w_ml", 0.85))
        comp_est = comps_res.get("comp_estimate")
        comp_cnt = comps_res.get("comp_count", 0)
        comp_cv = comps_res.get("comp_cv") or 0.0

        if comp_est is not None and comp_cnt >= 3:
            final_pred = w_ml * ml_pred + (1.0 - w_ml) * comp_est
            method_label = "Hybrid (ML Model + Recent Comparable Sales)"
        elif comp_est is not None and comp_cnt >= 1:
            # Reduce comps influence when < 3 comparables are available
            final_pred = 0.92 * ml_pred + 0.08 * comp_est
            method_label = "ML Model (with Limited Comparable Sales)"
        else:
            final_pred = ml_pred
            method_label = "ML Model (No Recent Comparables Met Threshold)"

        band = reg_meta.get("prediction_interval", {})
        rel_low = float(band.get("rel_low_pct", -0.195))
        rel_high = float(band.get("rel_high_pct", 0.189))

        # Widen uncertainty slightly when comparable data is sparse or dispersed
        spread_adj = 1.0
        if comp_cnt < 3:
            spread_adj = 1.15
        elif comp_cv > 0.22:
            spread_adj = 1.12

        low = max(50_000.0, final_pred * (1.0 + rel_low * spread_adj))
        high = max(low + 10_000.0, final_pred * (1.0 + rel_high * spread_adj))

        if comp_cnt >= 4 and comp_cv <= 0.18:
            conf_level = "High"
            conf_note = f"Supported by {comp_cnt} closely matching recent sales in {comps_res['scope']}."
        elif comp_cnt >= 2:
            conf_level = "Moderate"
            conf_note = comps_res.get("warning") or f"Supported by {comp_cnt} recent comparable sales in {comps_res['scope']}."
        else:
            conf_level = "Lower — Limited Comparables"
            conf_note = comps_res.get("warning") or "Few closely matching recent sales found; estimate relies primarily on the regional ML model."

        return {
            "region": "King County, Washington",
            "region_key": "king_county",
            "price_basis": "Estimated Current Market Value (2022–2026 Completed Sales)",
            "valuation_method": method_label,
            "data_coverage": reg_meta.get("data_coverage", "2022-01-01 to 2026-11-25"),
            "data_source": "King County Department of Assessments",
            "valuation_disclaimer": (
                "This AI estimate combines verified recent completed sales and regional ML modeling "
                "with measured prediction uncertainty. It is not an official licensed appraisal or county tax assessment."
            ),
            "estimated_value": round(final_pred, 2),
            "ml_estimate": round(ml_pred, 2),
            "comps_estimate": comp_est,
            "lower_estimate": round(low, 2),
            "upper_estimate": round(high, 2),
            "confidence_level": conf_level,
            "confidence_note": conf_note,
            "local_annual_trend_pct": comps_res.get("local_annual_trend_pct", 0.0),
            "recent_comparables": comps_res.get("comps", []),
            "model_used": reg_meta["best_model_name"],
            "metrics": reg_meta["best_metrics"],
            "top_factors": reg_meta["feature_importance"][:8],
            "local_median": local_median,
        }

    if region == "ames":
        df_ames = get_ames_df()
        model = get_trained_model("ames")
        reg_meta = metadata["ames"]
        neighborhood = str(payload.get("neighborhood", "NAmes"))
        nb_sub = df_ames[df_ames["Neighborhood"] == neighborhood]
        ref = nb_sub if len(nb_sub) > 0 else df_ames

        gr_liv = float(payload.get("sqft_living", 1600))
        first_flr = min(gr_liv, 1100.0)
        second_flr = max(0.0, gr_liv - first_flr)
        yr_built = int(payload.get("yr_built", 1995))
        yr_remod = int(payload.get("yr_renovated", yr_built) or yr_built)

        row = {
            "Lot Frontage": float(ref["Lot Frontage"].median()) if ref["Lot Frontage"].notna().any() else 68.0,
            "Lot Area": float(payload.get("sqft_lot", 9500)),
            "Overall Qual": int(payload.get("overall_qual", 7)),
            "Overall Cond": int(payload.get("condition", 5)),
            "Year Built": yr_built,
            "Year Remod/Add": max(yr_built, yr_remod),
            "Mas Vnr Area": float(ref["Mas Vnr Area"].median()),
            "Total Bsmt SF": float(payload.get("sqft_basement", 900)),
            "1st Flr SF": first_flr,
            "2nd Flr SF": second_flr,
            "Gr Liv Area": gr_liv,
            "Bsmt Full Bath": 0,
            "Bsmt Half Bath": 0,
            "Full Bath": int(round(float(payload.get("bathrooms", 2)))),
            "Half Bath": 0,
            "Bedroom AbvGr": int(round(float(payload.get("bedrooms", 3)))),
            "TotRms AbvGrd": max(4, int(round(float(payload.get("bedrooms", 3)))) + 3),
            "Fireplaces": 1,
            "Garage Cars": int(payload.get("garage_cars", 2)),
            "Garage Area": float(payload.get("garage_area", 480)),
            "Wood Deck SF": float(ref["Wood Deck SF"].median()),
            "Open Porch SF": float(ref["Open Porch SF"].median()),
            "Enclosed Porch": 0.0,
            "3Ssn Porch": 0.0,
            "Screen Porch": 0.0,
            "MS Zoning": str(ref["MS Zoning"].mode().iloc[0]),
            "Neighborhood": neighborhood,
            "Bldg Type": str(payload.get("bldg_type", "1Fam")),
            "House Style": str(ref["House Style"].mode().iloc[0]),
            "Exter Qual": str(payload.get("exter_qual", "Gd")),
            "Foundation": str(ref["Foundation"].mode().iloc[0]),
            "Bsmt Qual": "Gd",
            "Heating QC": "Ex",
            "Central Air": "Y",
            "Kitchen Qual": str(payload.get("kitchen_qual", "Gd")),
            "Garage Type": "Attchd",
            "Sale Condition": "Normal",
            "Yr Sold": 2010,
        }
        feat_df = engineer_ames_features(pd.DataFrame([row]))
        X = feat_df[AMES_NUMERIC_FEATURES + AMES_CATEGORICAL_FEATURES]
        pred = float(np.maximum(10_000.0, model.predict(X)[0]))
        comps_res = find_ames_comps(payload, df_ames, max_comps=5, min_similarity=55.0)
        band = reg_meta.get("prediction_interval", {})
        low = max(10_000.0, pred * (1.0 + float(band.get("rel_low_pct", -0.152))))
        high = max(low + 5_000.0, pred * (1.0 + float(band.get("rel_high_pct", 0.133))))

        return {
            "region": "Ames, Iowa",
            "region_key": "ames",
            "price_basis": "Historical Completed Sale Estimate (2006–2010 Market Basis)",
            "valuation_method": "Regional ML Model (Historical 2006–2010 Basis)",
            "data_coverage": reg_meta.get("data_coverage", "2006-01-01 to 2010-07-01 (Historical)"),
            "data_source": "Ames City Assessor Historical Dataset",
            "valuation_disclaimer": (
                "Modern 2022–2026 bulk sales data for Story County/Ames is not publicly available; "
                "this estimate reflects the 2006–2010 historical market basis and is not a current appraisal."
            ),
            "estimated_value": round(pred, 2),
            "ml_estimate": round(pred, 2),
            "comps_estimate": comps_res.get("comp_estimate"),
            "lower_estimate": round(low, 2),
            "upper_estimate": round(high, 2),
            "confidence_level": "Historical Basis Only",
            "confidence_note": "Trained on 2006–2010 Ames sales; modern 2024–2026 transactions are not available.",
            "local_annual_trend_pct": 0.0,
            "recent_comparables": comps_res.get("comps", []),
            "model_used": reg_meta["best_model_name"],
            "metrics": reg_meta["best_metrics"],
            "top_factors": reg_meta["feature_importance"][:8],
            "local_median": round(float(nb_sub["SalePrice"].median()), 2) if len(nb_sub) > 0 else None,
        }

    if region == "nationwide":
        state = str(payload.get("state") or "").strip()
        reg = get_nw_coverage_registry()
        st_info = reg.get(state)
        if not st_info or st_info.get("tier") != "tier_2_hpi_indexed":
            raise ValueError(f"Insufficient verified transaction data for '{state}' to generate a reliable valuation.")

        model = get_trained_model("nationwide")
        nw_ref = get_nw_inference_ref()
        fhfa = get_fhfa_factors().get(state, {})

        zipcode = str(payload.get("zipcode") or "").zfill(5) if payload.get("zipcode") else ""
        sqft_living = float(payload.get("sqft_living", 2000))
        acre_lot = float(payload.get("sqft_lot", 6500)) / 43560.0
        beds = float(payload.get("bedrooms", 3))
        baths = float(payload.get("bathrooms", 2.0))

        global_ppsf = float(nw_ref.get("global_ppsf", 220.0))
        state_ppsf = float(nw_ref.get("state_ppsf", {}).get(state, global_ppsf))
        zip_ppsf = float(nw_ref.get("zip_ppsf", {}).get(zipcode, state_ppsf)) if zipcode else state_ppsf

        row = {
            "bed": beds,
            "bath": baths,
            "house_size": sqft_living,
            "acre_lot": acre_lot,
            "log_house_size": float(np.log1p(sqft_living)),
            "log_acre_lot": float(np.log1p(max(0.0, acre_lot))),
            "bath_per_bed": baths / max(beds, 1.0),
            "zip_ref_ppsf": zip_ppsf,
            "state_ref_ppsf": state_ppsf,
            "state": state,
        }
        feat_cols = [
            "bed", "bath", "house_size", "acre_lot", "log_house_size",
            "log_acre_lot", "bath_per_bed", "zip_ref_ppsf", "state_ref_ppsf", "state",
        ]
        base_pred = float(np.maximum(30_000.0, model.predict(pd.DataFrame([row])[feat_cols])[0]))
        hpi_factor = float(fhfa.get("factor_2022_to_latest", 1.0))
        adjusted_pred = base_pred * hpi_factor

        # Measured uncertainty from nationwide test + 2026 HPI cross-check (~ +/- 21%)
        low = max(30_000.0, adjusted_pred * 0.79)
        high = max(low + 10_000.0, adjusted_pred * 1.21)

        return {
            "region": state,
            "region_key": "nationwide",
            "price_basis": f"Nationwide Base Model + Official FHFA State HPI ({fhfa.get('latest_period', '2026 Q3')})",
            "valuation_method": "Nationwide Base Model + State HPI Adjustment",
            "data_coverage": f"2021–2022 Sold Base + FHFA HPI ({fhfa.get('latest_period', '2026 Q3')})",
            "data_source": "USA Real Estate Sold Records & FHFA House Price Index",
            "valuation_disclaimer": (
                "Estimated property value based on available property and market data. Actual selling prices may vary."
            ),
            "estimated_value": round(adjusted_pred, 2),
            "ml_estimate": round(adjusted_pred, 2),
            "comps_estimate": None,
            "lower_estimate": round(low, 2),
            "upper_estimate": round(high, 2),
            "confidence_level": "Moderate (HPI-Indexed)",
            "confidence_note": f"Adjusted to {fhfa.get('latest_period', '2026 Q3')} using the official FHFA {state} House Price Index.",
            "local_annual_trend_pct": round((hpi_factor - 1.0) * 100.0, 2),
            "recent_comparables": [],
            "model_used": "Nationwide Base Model (HistGradientBoosting)",
            "metrics": st_info.get("test_metrics") or {},
            "top_factors": [],
            "local_median": nw_ref.get("state_medians", {}).get(state),
        }

    raise ValueError(f"Unsupported valuation region '{region}'.")
