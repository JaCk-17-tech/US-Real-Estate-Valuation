"""Module 6 & Section 7: Market Intelligence, Correlations, Outliers & Forecasting."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.data_loader import (
    load_ames,
    load_king_county,
    load_usa_listings,
    load_usa_state_summary,
)
from modules.forecasting import (
    build_ames_quarterly_series,
    build_king_county_monthly_series,
    forecast_time_series,
)
from modules.market_analysis import (
    compute_bedroom_pricing,
    compute_city_summary,
    compute_correlation_matrix,
    detect_price_outliers_iqr,
)
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header


def render() -> None:
    render_page_header(
        title="Market Intelligence & Forecasting",
        subtitle=(
            "Deep-dive statistical market analytics, quality/grade effects, correlation heatmaps, "
            "IQR outlier detection, and historical time-series forecasting."
        ),
        badge="Module 6 & 7 • Market Analytics & Trends",
    )

    tab_intel, tab_forecast = st.tabs(["📊 Market Intelligence", "📈 Historical Trends & Forecasting"])

    with tab_intel:
        _render_market_intelligence()

    with tab_forecast:
        _render_forecasting()


def _render_market_intelligence() -> None:
    df_usa = load_usa_listings()
    state_summary = load_usa_state_summary()

    # Interactive State Filter
    states = ["All States"] + sorted(df_usa["state"].dropna().astype(str).unique().tolist())
    selected_state = st.selectbox("Scope National Analytics to State", options=states, index=0)

    scoped = df_usa if selected_state == "All States" else df_usa[df_usa["state"].astype(str) == selected_state]

    # Row 1: Outlier Diagnostics
    outlier_stats = detect_price_outliers_iqr(scoped["price"])
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Sample Size", f"{outlier_stats['total']:,}", delta=selected_state, delta_tone="info")
    with k2:
        render_kpi_card("IQR Range", f"${outlier_stats['q1']:,.0f} – ${outlier_stats['q3']:,.0f}", delta=f"Median: ${outlier_stats['median']:,.0f}", delta_tone="info")
    with k3:
        render_kpi_card("Upper IQR Fence", f"${outlier_stats['upper_fence']:,.0f}", delta="Q3 + 1.5 × IQR", delta_tone="info")
    with k4:
        render_kpi_card("Price Outliers", f"{outlier_stats['outlier_count']:,}", delta=f"{outlier_stats['outlier_pct']}% above/below fences", delta_tone="warn")

    # Row 2: State Comparison & Top Cities
    c1, c2 = st.columns(2)
    with c1:
        top_states = state_summary[state_summary["listing_count"] >= 500].head(20)
        fig_st = px.scatter(
            top_states,
            x="median_house_size",
            y="median_price",
            size="listing_count",
            color="avg_price_per_sqft",
            hover_name="state",
            color_continuous_scale="Tealgrn",
            labels={
                "median_house_size": "Median Size (sqft)",
                "median_price": "Median Price ($)",
                "avg_price_per_sqft": "Median $/sqft",
            },
        )
        apply_plotly_theme(fig_st, height=390, title="State Market Positioning: Size vs. Price (Top 20 by Volume)")
        st.plotly_chart(fig_st, use_container_width=True)

    with c2:
        city_df = compute_city_summary(df_usa, state_filter=selected_state, top_n=15)
        if len(city_df) > 0:
            fig_city = px.bar(
                city_df.sort_values("median_price", ascending=True),
                x="median_price",
                y="city",
                orientation="h",
                color="median_ppsf",
                color_continuous_scale="Blues",
                labels={"median_price": "Median Price ($)", "city": "City", "median_ppsf": "Median $/sqft"},
            )
            apply_plotly_theme(fig_city, height=390, title=f"City-Wise Median Price ({selected_state})")
            st.plotly_chart(fig_city, use_container_width=True)
        else:
            st.info("Insufficient city-level records for chart.")

    # Row 3: Property Quality Analysis (King County & Ames) + Correlation Heatmap
    st.markdown("#### Building Quality & Structural Correlation Analysis")
    dataset_choice = st.radio(
        "Select Completed-Sale Dataset for Quality & Correlation Analysis",
        options=["King County, WA", "Ames, IA"],
        horizontal=True,
    )

    if dataset_choice == "King County, WA":
        df_reg = load_king_county()
        qual_col, price_col = "grade", "price"
        corr_cols = ["price", "bedrooms", "bathrooms", "sqft_living", "sqft_lot", "floors", "waterfront", "view", "condition", "grade", "yr_built"]
        qual_title = "King County Construction Grade (1–13) vs. Sale Price"
    else:
        df_reg = load_ames()
        qual_col, price_col = "Overall Qual", "SalePrice"
        corr_cols = ["SalePrice", "Overall Qual", "Overall Cond", "Gr Liv Area", "Total Bsmt SF", "Lot Area", "Garage Area", "Full Bath", "Bedroom AbvGr", "Year Built"]
        qual_title = "Ames Overall Quality (1–10) vs. Sale Price"

    q_col, h_col = st.columns(2)
    with q_col:
        qual_agg = (
            df_reg.groupby(qual_col)
            .agg(median_price=(price_col, "median"), count=(price_col, "count"))
            .reset_index()
        )
        fig_q = px.line(
            qual_agg,
            x=qual_col,
            y="median_price",
            markers=True,
            color_discrete_sequence=["#2DD4BF"],
            labels={qual_col: "Quality / Grade Rating", "median_price": "Median Sale Price ($)"},
        )
        apply_plotly_theme(fig_q, height=380, title=qual_title)
        st.plotly_chart(fig_q, use_container_width=True)

    with h_col:
        corr_mat = compute_correlation_matrix(df_reg, corr_cols)
        fig_corr = px.imshow(
            corr_mat,
            text_auto=".2f",
            color_continuous_scale="Tealrose",
            zmin=-1,
            zmax=1,
        )
        apply_plotly_theme(fig_corr, height=380, title=f"Feature Correlation Heatmap ({dataset_choice})")
        st.plotly_chart(fig_corr, use_container_width=True)


def _render_forecasting() -> None:
    render_banner(
        "Forecasting Scope & Limitations",
        "Time-series forecasting is performed strictly on historical completed-sale transaction dates "
        "(King County: May 2014–May 2015; Ames: 2006–2010). Listing prices from the USA Real Estate "
        "dataset are not treated as completed sales, and historical dataset windows do not represent "
        "live 2026 market conditions.",
        kind="warn",
    )

    region = st.radio(
        "Select Historical Sales Time Series",
        options=["King County, WA (Monthly, 2014–2015)", "Ames, IA (Quarterly, 2006–2010)"],
        horizontal=True,
    )

    if region.startswith("King County"):
        df_kc = load_king_county()
        ts_df = build_king_county_monthly_series(df_kc)
        date_col = "month"
        freq = "MS"
        max_h = 6
        default_h = 4
        unit = "Months"
    else:
        df_ames = load_ames()
        ts_df = build_ames_quarterly_series(df_ames)
        date_col = "quarter"
        freq = "QS"
        max_h = 6
        default_h = 4
        unit = "Quarters"

    c1, c2 = st.columns(2)
    metric_type = c1.selectbox("Price Metric", options=["Median Sale Price", "Mean Sale Price"])
    horizon = c2.slider(f"Forecast Horizon ({unit})", min_value=2, max_value=max_h, value=default_h)
    val_col = "median_price" if metric_type == "Median Sale Price" else "mean_price"

    res = forecast_time_series(ts_df[date_col], ts_df[val_col], horizon=horizon, freq=freq)
    fc_df = res["forecast_df"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Observation Period", f"{res['history_start']} →", delta=res["history_end"], delta_tone="info")
    with k2:
        render_kpi_card("Forecast Horizon", f"{res['horizon']} {unit}", delta=f"{res['observations']} historical periods", delta_tone="info")
    with k3:
        render_kpi_card("Forecast Model", "Holt's Trend", delta="Exponential Smoothing", delta_tone="pos")
    with k4:
        render_kpi_card("In-Sample MAE", f"${res['in_sample_mae']:,.0f}", delta="Historical fit error", delta_tone="info")

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ts_df[date_col],
            y=ts_df[val_col],
            mode="lines+markers",
            name="Historical Actual",
            line={"color": "#38BDF8", "width": 2.5},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_df["date"],
            y=fc_df["forecast"],
            mode="lines+markers",
            name="Forecast",
            line={"color": "#2DD4BF", "width": 2.5, "dash": "dash"},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=pd.concat([fc_df["date"], fc_df["date"][::-1]]),
            y=pd.concat([fc_df["upper_80"], fc_df["lower_80"][::-1]]),
            fill="toself",
            fillcolor="rgba(45, 212, 191, 0.18)",
            line={"color": "rgba(255,255,255,0)"},
            name="80% Prediction Interval",
        )
    )
    apply_plotly_theme(fig, height=420, title=f"{region} — {metric_type} & Forecast")
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### Forecast Values & Prediction Intervals")
    disp_fc = fc_df.copy()
    disp_fc["date"] = disp_fc["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        disp_fc.style.format(
            {
                "forecast": "${:,.0f}",
                "lower_80": "${:,.0f}",
                "upper_80": "${:,.0f}",
                "lower_95": "${:,.0f}",
                "upper_95": "${:,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
