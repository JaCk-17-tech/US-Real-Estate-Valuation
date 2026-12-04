"""Module 4: Geographical Market Analysis (US Choropleth + King County Spatial Map)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st

from modules.data_loader import load_king_county, load_usa_listings, load_usa_state_summary
from modules.market_analysis import compute_city_summary
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header


def render() -> None:
    render_page_header(
        title="Geographical Market Analysis",
        subtitle=(
            "Interactive US state-level listing choropleth paired with coordinate-level "
            "historical transaction mapping in King County, Washington."
        ),
        badge="Module 4 • Spatial Intelligence",
    )

    render_banner(
        "Spatial Data Integrity",
        "National US maps display **asking/listing prices** from the USA Real Estate dataset aggregated by state. "
        "Coordinate-level (lat/long) maps display **historical completed sales** from King County, WA (2014–2015).",
        kind="info",
    )

    tab_us, tab_kc = st.tabs(["🇺🇸 United States Listing Map", "📍 King County Spatial Map (Lat/Long)"])

    with tab_us:
        _render_us_choropleth()

    with tab_kc:
        _render_king_county_map()


def _render_us_choropleth() -> None:
    state_summary = load_usa_state_summary()
    us_map_df = state_summary[state_summary["state_code"].notna() & (~state_summary["state_code"].isin(["PR", "VI", "GU"]))].copy()

    metric_choice = st.radio(
        "Color Map By",
        options=["Median Listing Price ($)", "Average Listing Price ($)", "Total Listing Volume"],
        horizontal=True,
    )
    metric_col = {
        "Median Listing Price ($)": "median_price",
        "Average Listing Price ($)": "avg_price",
        "Total Listing Volume": "listing_count",
    }[metric_choice]

    fig_map = px.choropleth(
        us_map_df,
        locations="state_code",
        locationmode="USA-states",
        color=metric_col,
        scope="usa",
        hover_name="state",
        hover_data={
            "state_code": False,
            "listing_count": ":,",
            "median_price": ":$,.0f",
            "avg_price": ":$,.0f",
            "avg_price_per_sqft": ":$,.0f",
        },
        color_continuous_scale="Tealgrn",
    )
    fig_map.update_geos(
        bgcolor="rgba(0,0,0,0)",
        lakecolor="#0A0F1E",
        landcolor="#162033",
        subunitcolor="rgba(148, 163, 184, 0.25)",
    )
    apply_plotly_theme(fig_map, height=490, title=f"US Housing Market — {metric_choice}")
    st.plotly_chart(fig_map, use_container_width=True)

    st.markdown("#### State Drill-Down")
    selected_state = st.selectbox(
        "Select a State to Inspect City Markets",
        options=sorted(state_summary["state"].astype(str).tolist()),
        index=sorted(state_summary["state"].astype(str).tolist()).index("Texas")
        if "Texas" in state_summary["state"].astype(str).tolist()
        else 0,
    )

    row = state_summary[state_summary["state"].astype(str) == selected_state].iloc[0]
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Listings", f"{int(row['listing_count']):,}", delta=f"{int(row['for_sale_count']):,} For Sale", delta_tone="pos")
    with k2:
        render_kpi_card("Median Price", f"${row['median_price']:,.0f}", delta="State median asking price", delta_tone="info")
    with k3:
        render_kpi_card("Mean Price", f"${row['avg_price']:,.0f}", delta="Sensitive to luxury listings", delta_tone="info")
    with k4:
        ppsf = row["avg_price_per_sqft"]
        render_kpi_card("Median $/sqft", f"${ppsf:,.0f}" if ppsf == ppsf else "N/A", delta="Where size is reported", delta_tone="info")

    df_usa = load_usa_listings()
    city_df = compute_city_summary(df_usa, state_filter=selected_state, top_n=15)
    if len(city_df) > 0:
        fig_city = px.bar(
            city_df.sort_values("median_price", ascending=True),
            x="median_price",
            y="city",
            orientation="h",
            color="listing_count",
            color_continuous_scale="Blues",
            labels={"median_price": "Median Price ($)", "city": "City", "listing_count": "Listings"},
        )
        apply_plotly_theme(fig_city, height=400, title=f"Top Cities in {selected_state} by Volume (Median Price)")
        st.plotly_chart(fig_city, use_container_width=True)
    else:
        st.info(f"Not enough city-level volume (≥ 10 listings) in {selected_state}.")


def _render_king_county_map() -> None:
    df_kc = load_king_county()

    c1, c2 = st.columns(2)
    max_price = c1.slider("Max Sale Price Filter ($)", 200_000, 4_000_000, 1_500_000, step=100_000)
    waterfront_only = c2.checkbox("Waterfront Properties Only")

    sub = df_kc[df_kc["price"] <= max_price]
    if waterfront_only:
        sub = sub[sub["waterfront"] == 1]

    if len(sub) > 5000:
        sub = sub.sample(5000, random_state=42)

    sub = sub.copy()
    # Color scale from turquoise (affordable) to amber/coral (high price)
    norm = (sub["price"] - sub["price"].min()) / max(1.0, (sub["price"].max() - sub["price"].min()))
    sub["r"] = (45 + norm * 210).astype(int)
    sub["g"] = (212 - norm * 110).astype(int)
    sub["b"] = (191 - norm * 130).astype(int)

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=sub,
        get_position=["long", "lat"],
        get_color=["r", "g", "b", 180],
        get_radius=120,
        pickable=True,
    )

    view_state = pdk.ViewState(
        latitude=float(sub["lat"].mean()) if len(sub) else 47.55,
        longitude=float(sub["long"].mean()) if len(sub) else -122.22,
        zoom=9.6,
        pitch=25,
    )

    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        tooltip={"text": "ZIP: {zipcode}\nPrice: ${price}\nLiving: {sqft_living} sqft\nGrade: {grade}"},
        map_style=None,
    )
    st.pydeck_chart(deck, use_container_width=True)
    st.caption(f"Displaying {len(sub):,} historical King County sales (May 2014 – May 2015).")
