"""Module 1: Executive Overview Dashboard."""

from __future__ import annotations

import numpy as np
import plotly.express as px
import streamlit as st

from modules.data_loader import (
    load_ames,
    load_king_county,
    load_usa_kpis,
    load_usa_listings,
    load_usa_state_summary,
)
from modules.market_analysis import compute_bedroom_pricing
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header


def render() -> None:
    render_page_header(
        title="Executive Real Estate Overview",
        subtitle=(
            "National US listing intelligence across 2.22M+ property records paired with "
            "regional completed-sale benchmarks from King County, WA and Ames, IA."
        ),
        badge="Module 1 • Executive Dashboard",
    )

    with st.spinner("Loading national property metrics..."):
        kpis = load_usa_kpis()
        state_summary = load_usa_state_summary()
        df_usa = load_usa_listings()
        df_kc = load_king_county()
        df_ames = load_ames()

    # Row 1: 6 Core KPI Cards (3 + 3 grid for clean readability)
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Total Property Records",
            f"{kpis['total_records']:,}",
            delta=f"+ {len(df_kc):,} KC & {len(df_ames):,} Ames historical sales",
            delta_tone="info",
        )
    with c2:
        render_kpi_card(
            "Average Listing Price",
            f"${kpis['avg_price']:,.0f}",
            delta="Asking / listing price (USA dataset)",
            delta_tone="info",
        )
    with c3:
        render_kpi_card(
            "Median Listing Price",
            f"${kpis['median_price']:,.0f}",
            delta=f"Median ${kpis['median_price_per_sqft']:,.0f} / sqft",
            delta_tone="pos",
        )

    st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

    c4, c5, c6 = st.columns(3)
    with c4:
        render_kpi_card(
            "States & Territories Covered",
            f"{kpis['num_states']}",
            delta="50 US States + DC & Territories",
            delta_tone="info",
        )
    with c5:
        render_kpi_card(
            "Average Property Size",
            f"{kpis['avg_house_size']:,.0f} sqft",
            delta=f"Median: {kpis['median_house_size']:,.0f} sqft",
            delta_tone="info",
        )
    with c6:
        render_kpi_card(
            "Available Listings",
            f"{kpis['available_listings']:,}",
            delta=f"{kpis['for_sale_listings']:,} For Sale • {kpis['ready_to_build_listings']:,} Ready to Build",
            delta_tone="pos",
        )

    st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)

    # Navigation Shortcuts
    st.markdown("#### Quick Navigation")
    n1, n2, n3, n4 = st.columns(4)
    if n1.button("💎 Estimate Property Value", use_container_width=True):
        st.session_state["current_page"] = "Property Valuation"
        st.rerun()
    if n2.button("🏘️ Explore US Listings", use_container_width=True):
        st.session_state["current_page"] = "Property Explorer"
        st.rerun()
    if n3.button("🗺️ US Geographical Map", use_container_width=True):
        st.session_state["current_page"] = "Geographical Analysis"
        st.rerun()
    if n4.button("🤖 ML Valuation Lab", use_container_width=True):
        st.session_state["current_page"] = "Machine Learning Lab"
        st.rerun()

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

    # Row 2: Price Distribution & Status Breakdown
    col_left, col_right = st.columns([1.45, 1])

    with col_left:
        # Sample for fast histogram rendering while preserving true distribution
        valid_prices = df_usa["price"].dropna()
        capped_prices = valid_prices[valid_prices <= 2_000_000]
        if len(capped_prices) > 80_000:
            capped_prices = capped_prices.sample(80_000, random_state=42)

        fig_hist = px.histogram(
            x=capped_prices,
            nbins=55,
            labels={"x": "Listing Price ($)", "y": "Count"},
            color_discrete_sequence=["#2DD4BF"],
        )
        fig_hist.update_traces(marker_line_color="#0A0F1E", marker_line_width=0.6)
        fig_hist.add_vline(
            x=kpis["median_price"],
            line_dash="dash",
            line_color="#38BDF8",
            annotation_text=f"Median ${kpis['median_price']:,.0f}",
        )
        apply_plotly_theme(fig_hist, height=370, title="US Property Listing Price Distribution (≤ $2M)")
        st.plotly_chart(fig_hist, use_container_width=True)

    with col_right:
        status_counts = df_usa["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        fig_pie = px.pie(
            status_counts,
            names="status",
            values="count",
            hole=0.55,
            color_discrete_sequence=["#14B8A6", "#3B82F6", "#F59E0B"],
        )
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        apply_plotly_theme(fig_pie, height=370, title="Property Listing Status Breakdown")
        st.plotly_chart(fig_pie, use_container_width=True)

    # Row 3: State-wise Average Prices & Bedroom vs Price
    col_s1, col_s2 = st.columns(2)

    with col_s1:
        top_states = (
            state_summary[state_summary["listing_count"] >= 500]
            .sort_values("median_price", ascending=False)
            .head(15)
            .sort_values("median_price", ascending=True)
        )
        fig_state = px.bar(
            top_states,
            x="median_price",
            y="state",
            orientation="h",
            color="avg_price",
            color_continuous_scale="Tealgrn",
            labels={"median_price": "Median Listing Price ($)", "state": "State", "avg_price": "Mean Price ($)"},
        )
        apply_plotly_theme(fig_state, height=430, title="Top 15 States by Median Listing Price (≥ 500 Listings)")
        st.plotly_chart(fig_state, use_container_width=True)

    with col_s2:
        bed_df = compute_bedroom_pricing(df_usa, "bed", "price", max_beds=8)
        fig_bed = px.bar(
            bed_df,
            x="bedrooms",
            y="median_price",
            text=bed_df["median_price"].map(lambda v: f"${v/1000:.0f}k"),
            color_discrete_sequence=["#3B82F6"],
            labels={"bedrooms": "Bedrooms", "median_price": "Median Price ($)"},
        )
        fig_bed.update_traces(textposition="outside")
        apply_plotly_theme(fig_bed, height=430, title="Bedroom Count vs. Median Listing Price")
        st.plotly_chart(fig_bed, use_container_width=True)

    # Row 4: Property Size vs Price Scatter (Sampled) + Dataset Integrity Banner
    sample_size_df = df_usa[["house_size", "price", "status"]].dropna()
    sample_size_df = sample_size_df[
        (sample_size_df["house_size"] <= 8_000) & (sample_size_df["price"] <= 3_000_000)
    ]
    if len(sample_size_df) > 6_000:
        sample_size_df = sample_size_df.sample(6_000, random_state=42)

    fig_scatter = px.scatter(
        sample_size_df,
        x="house_size",
        y="price",
        color="status",
        opacity=0.55,
        color_discrete_map={"for_sale": "#2DD4BF", "sold": "#3B82F6", "ready_to_build": "#F59E0B"},
        labels={"house_size": "Living Area (sqft)", "price": "Listing Price ($)", "status": "Status"},
    )
    apply_plotly_theme(fig_scatter, height=390, title="Property Size vs. Price (6,000-Property Sample, ≤ 8,000 sqft & ≤ $3M)")
    st.plotly_chart(fig_scatter, use_container_width=True)

    render_banner(
        "Dataset Methodology & Market Separation",
        "EstateIQ strictly separates asking/listing prices (USA Real Estate Dataset: "
        f"{kpis['total_records']:,} cleaned records) from historical completed sale transactions "
        f"(King County, WA: {len(df_kc):,} sales from 2014–2015; Ames, IA: {len(df_ames):,} sales from 2006–2010). "
        "Regional ML valuation models are trained independently for each market.",
        kind="info",
    )
