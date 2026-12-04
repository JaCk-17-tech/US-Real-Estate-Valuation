"""Module 2: Regional Property Valuation & Land/Building Value Analysis."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.data_loader import load_ames, load_king_county
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header
from modules.valuation import (
    estimate_land_building_hedonic,
    predict_ames,
    predict_king_county,
)


def render() -> None:
    render_page_header(
        title="AI Property Valuation Engine",
        subtitle=(
            "Generate ML-powered property price estimates using trained regional models. "
            "Select a supported market below to ensure geographically valid predictions."
        ),
        badge="Module 2 • ML Valuation & Land/Building Analysis",
    )

    render_banner(
        "Regional Model Scope Guardrail",
        "Machine learning valuations are restricted to the two markets with verified historical "
        "transaction training data: **King County, Washington** (2014–2015 sales) and **Ames, Iowa** "
        "(2006–2010 sales). Arbitrary US states are not predicted using regional models.",
        kind="warn",
    )

    market = st.radio(
        "Select Supported Valuation Market",
        options=["King County, Washington (WA)", "Ames, Iowa (IA)"],
        horizontal=True,
    )

    if market.startswith("King County"):
        _render_king_county_valuation()
        region_key = "king_county"
    else:
        _render_ames_valuation()
        region_key = "ames"

    st.markdown("---")
    _render_land_building_section(region_key)


def _render_king_county_valuation() -> None:
    df_kc = load_king_county()
    zip_options = sorted(df_kc["zipcode"].unique().tolist())

    with st.form("kc_valuation_form"):
        st.subheader("King County Property Specifications")
        c1, c2, c3, c4 = st.columns(4)
        zipcode = c1.selectbox("ZIP Code", options=zip_options, index=zip_options.index("98103") if "98103" in zip_options else 0)
        bedrooms = c2.number_input("Bedrooms", min_value=1, max_value=10, value=3, step=1)
        bathrooms = c3.number_input("Bathrooms", min_value=0.5, max_value=8.0, value=2.25, step=0.25)
        floors = c4.number_input("Floors", min_value=1.0, max_value=3.5, value=2.0, step=0.5)

        c5, c6, c7, c8 = st.columns(4)
        sqft_living = c5.number_input("Living Area (sqft)", min_value=400, max_value=12000, value=2150, step=50)
        sqft_lot = c6.number_input("Land / Lot Area (sqft)", min_value=500, max_value=200000, value=6000, step=250)
        sqft_basement = c7.number_input("Basement Area (sqft)", min_value=0, max_value=5000, value=0, step=50)
        yr_built = c8.number_input("Year Built", min_value=1900, max_value=2015, value=1992, step=1)

        c9, c10, c11, c12 = st.columns(4)
        grade = c9.slider("Construction Grade (1–13)", min_value=3, max_value=13, value=8)
        condition = c10.slider("Property Condition (1–5)", min_value=1, max_value=5, value=3)
        view = c11.slider("View Rating (0–4)", min_value=0, max_value=4, value=0)
        waterfront = c12.selectbox("Waterfront", options=[0, 1], format_func=lambda v: "Yes" if v == 1 else "No")

        renovated = st.checkbox("Renovated Since Construction")
        yr_renovated = st.number_input("Year Renovated", min_value=1930, max_value=2015, value=2008) if renovated else 0

        submitted = st.form_submit_button("Calculate King County Valuation", use_container_width=True)

    if submitted:
        inputs = {
            "zipcode": zipcode,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "floors": floors,
            "sqft_living": sqft_living,
            "sqft_lot": sqft_lot,
            "sqft_above": max(400, sqft_living - sqft_basement),
            "sqft_basement": sqft_basement,
            "yr_built": yr_built,
            "yr_renovated": yr_renovated,
            "grade": grade,
            "condition": condition,
            "view": view,
            "waterfront": waterfront,
        }
        result = predict_king_county(inputs)
        _display_valuation_result(result, context_label=f"ZIP {zipcode} Median", context_val=result.get("zip_median_price"))


def _render_ames_valuation() -> None:
    df_ames = load_ames()
    neighborhoods = sorted(df_ames["Neighborhood"].unique().tolist())

    with st.form("ames_valuation_form"):
        st.subheader("Ames, Iowa Property Specifications")
        c1, c2, c3, c4 = st.columns(4)
        neighborhood = c1.selectbox("Neighborhood", options=neighborhoods, index=neighborhoods.index("NAmes") if "NAmes" in neighborhoods else 0)
        bldg_type = c2.selectbox("Property Type", options=["1Fam", "TwnhsE", "Twnhs", "Duplex", "2fmCon"])
        overall_qual = c3.slider("Overall Quality (1–10)", min_value=1, max_value=10, value=7)
        overall_cond = c4.slider("Overall Condition (1–9)", min_value=1, max_value=9, value=5)

        c5, c6, c7, c8 = st.columns(4)
        gr_liv_area = c5.number_input("Living Area (sqft)", min_value=400, max_value=6000, value=1650, step=50)
        lot_area = c6.number_input("Land / Lot Area (sqft)", min_value=1000, max_value=100000, value=9500, step=250)
        total_bsmt = c7.number_input("Total Basement (sqft)", min_value=0, max_value=4000, value=950, step=50)
        garage_area = c8.number_input("Garage Area (sqft)", min_value=0, max_value=1500, value=520, step=20)

        c9, c10, c11, c12 = st.columns(4)
        bedrooms = c9.number_input("Bedrooms Above Grade", min_value=1, max_value=8, value=3, step=1)
        full_bath = c10.number_input("Full Bathrooms", min_value=1, max_value=4, value=2, step=1)
        garage_cars = c11.number_input("Garage Cars", min_value=0, max_value=4, value=2, step=1)
        yr_built = c12.number_input("Year Built", min_value=1880, max_value=2010, value=1998, step=1)

        c13, c14, c15 = st.columns(3)
        kitchen_qual = c13.selectbox("Kitchen Quality", options=["Ex", "Gd", "TA", "Fa"], index=1)
        exter_qual = c14.selectbox("Exterior Quality", options=["Ex", "Gd", "TA", "Fa"], index=1)
        yr_remod = c15.number_input("Year Remodeled", min_value=1950, max_value=2010, value=max(1950, int(yr_built)), step=1)

        submitted = st.form_submit_button("Calculate Ames Valuation", use_container_width=True)

    if submitted:
        inputs = {
            "Neighborhood": neighborhood,
            "Bldg Type": bldg_type,
            "Overall Qual": overall_qual,
            "Overall Cond": overall_cond,
            "Gr Liv Area": gr_liv_area,
            "Lot Area": lot_area,
            "Total Bsmt SF": total_bsmt,
            "Garage Area": garage_area,
            "Bedroom AbvGr": bedrooms,
            "Full Bath": full_bath,
            "Garage Cars": garage_cars,
            "Year Built": yr_built,
            "Year Remod/Add": max(yr_built, yr_remod),
            "Kitchen Qual": kitchen_qual,
            "Exter Qual": exter_qual,
        }
        result = predict_ames(inputs)
        _display_valuation_result(
            result,
            context_label=f"{neighborhood} Median",
            context_val=result.get("neighborhood_median_price"),
        )


def _display_valuation_result(result: dict, context_label: str, context_val: float | None) -> None:
    st.markdown(
        f"""
        <div class="eq-val-box">
            <div class="eq-val-label">{result['region']} • {result['price_type']}</div>
            <div class="eq-val-price">${result['predicted_price']:,.0f}</div>
            <div class="eq-val-range">
                Estimated 80% Prediction Interval: <strong>${result['lower_estimate']:,.0f}</strong>
                &ndash; <strong>${result['upper_estimate']:,.0f}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    metrics = result.get("metrics", {})
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Model Used", result["model_used"], delta=f"R² = {metrics.get('r2', 'N/A')}", delta_tone="pos")
    with m2:
        render_kpi_card("Test MAE", f"${metrics.get('mae', 0):,.0f}", delta="Mean Absolute Error", delta_tone="info")
    with m3:
        render_kpi_card("Test RMSE", f"${metrics.get('rmse', 0):,.0f}", delta="Root Mean Squared Error", delta_tone="info")
    with m4:
        ctx_str = f"${context_val:,.0f}" if context_val else "N/A"
        render_kpi_card(context_label, ctx_str, delta="Local market benchmark", delta_tone="info")

    fi = result.get("feature_importance", [])
    if fi:
        fi_df = pd.DataFrame(fi).sort_values("importance", ascending=True)
        fig = px.bar(
            fi_df,
            x="importance",
            y="feature",
            orientation="h",
            color="importance",
            color_continuous_scale="Tealgrn",
            labels={"importance": "Relative Importance", "feature": "Feature"},
        )
        apply_plotly_theme(fig, height=340, title="Top Contributing Features in Regional Model")
        st.plotly_chart(fig, use_container_width=True)


def _render_land_building_section(region_key: str) -> None:
    st.subheader("Land & Building Value Analysis")
    st.caption("Total Property Value = Land Value + Building Value (Analytical Hedonic Decomposition)")

    analysis = estimate_land_building_hedonic(region_key)
    render_banner("Methodological Transparency", analysis["disclaimer"], kind="info")

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Hedonic OLS R²", f"{analysis['r2']:.4f}", delta=f"Adj. R²: {analysis['adj_r2']:.4f}", delta_tone="info")
    with c2:
        render_kpi_card("Observations Analyzed", f"{analysis['n_obs']:,}", delta="Actual historical transactions", delta_tone="pos")
    with c3:
        render_kpi_card("Tax Split Status", "Unavailable", delta="No parcel-level assessor split in CSV", delta_tone="warn")

    coef_df = pd.DataFrame(analysis["coefficients"])
    st.dataframe(
        coef_df.rename(
            columns={
                "factor": "Value Driver",
                "marginal_effect_usd": "Marginal Effect ($ per unit)",
                "p_value": "p-value",
                "t_stat": "t-statistic",
            }
        )[["Value Driver", "Marginal Effect ($ per unit)", "t-statistic", "p-value"]],
        use_container_width=True,
        hide_index=True,
    )
