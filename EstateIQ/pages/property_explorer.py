"""Module 3: Property Explorer with filtering, sorting, and pagination."""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from modules.data_loader import load_usa_listings
from modules.ui import render_page_header, render_property_card


def render() -> None:
    render_page_header(
        title="US Property Explorer",
        subtitle=(
            "Search and filter 2.22M+ residential listings and historical records across "
            "all US states with paginated property cards."
        ),
        badge="Module 3 • Property Discovery",
    )

    df = load_usa_listings()

    with st.expander("Search & Filter Controls", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        states = ["All States"] + sorted(df["state"].dropna().astype(str).unique().tolist())
        selected_state = c1.selectbox("State", options=states, index=states.index("California") if "California" in states else 0)

        # Dynamic city list scoped to selected state for fast UX
        if selected_state != "All States":
            state_df = df[df["state"].astype(str) == selected_state]
        else:
            state_df = df

        top_cities = (
            state_df["city"].dropna().astype(str).value_counts().head(250).index.tolist()
        )
        city_options = ["All Cities"] + sorted(top_cities)
        selected_city = c2.selectbox("City (Top 250 by volume)", options=city_options)

        status_options = ["All", "for_sale", "sold", "ready_to_build"]
        selected_status = c3.selectbox("Listing Status", options=status_options, index=1)

        search_query = c4.text_input("Search City or ZIP Code", placeholder="e.g. Austin or 90210")

        c5, c6, c7, c8 = st.columns(4)
        min_price = c5.number_input("Min Price ($)", min_value=0, max_value=50_000_000, value=100_000, step=25_000)
        max_price = c6.number_input("Max Price ($)", min_value=10_000, max_value=100_000_000, value=1_500_000, step=50_000)
        min_beds = c7.selectbox("Min Bedrooms", options=[0, 1, 2, 3, 4, 5], index=2)
        min_baths = c8.selectbox("Min Bathrooms", options=[0.0, 1.0, 1.5, 2.0, 3.0, 4.0], index=2)

        c9, c10, c11 = st.columns(3)
        min_sqft = c9.number_input("Min Living Area (sqft)", min_value=0, max_value=20_000, value=800, step=100)
        sort_by = c10.selectbox(
            "Sort By",
            options=["Price: Low to High", "Price: High to Low", "Living Area: Largest First"],
        )
        page_size = c11.selectbox("Cards per Page", options=[12, 18, 24, 36], index=0)

    # Apply filters efficiently via boolean masks
    mask = (df["price"] >= min_price) & (df["price"] <= max_price)
    if selected_state != "All States":
        mask &= df["state"].astype(str) == selected_state
    if selected_city != "All Cities":
        mask &= df["city"].astype(str) == selected_city
    if selected_status != "All":
        mask &= df["status"].astype(str) == selected_status
    if min_beds > 0:
        mask &= df["bed"].fillna(0) >= min_beds
    if min_baths > 0:
        mask &= df["bath"].fillna(0) >= min_baths
    if min_sqft > 0:
        mask &= df["house_size"].fillna(0) >= min_sqft

    filtered = df[mask]

    if search_query.strip():
        q = search_query.strip().lower()
        city_match = filtered["city"].astype(str).str.lower().str.contains(q, na=False)
        zip_match = filtered["zip_code"].astype(str).str.contains(q, na=False)
        filtered = filtered[city_match | zip_match]

    total_matches = len(filtered)
    if total_matches == 0:
        st.warning("No properties match the selected filters. Try broadening your price range or criteria.")
        return

    if sort_by == "Price: Low to High":
        filtered = filtered.sort_values("price", ascending=True)
    elif sort_by == "Price: High to Low":
        filtered = filtered.sort_values("price", ascending=False)
    else:
        filtered = filtered.sort_values("house_size", ascending=False, na_position="last")

    total_pages = max(1, math.ceil(total_matches / page_size))

    # Pagination controls
    p1, p2, p3 = st.columns([2, 1, 1])
    p1.markdown(f"**{total_matches:,} matching properties** • Showing up to {page_size} per page")
    current_page = p2.number_input("Page", min_value=1, max_value=min(total_pages, 5000), value=1, step=1)
    p3.markdown(f"<div style='padding-top:1.9rem;color:#94A3B8;'>of {total_pages:,} pages</div>", unsafe_allow_html=True)

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_df = filtered.iloc[start_idx:end_idx]

    # Render 3-column card grid
    records = page_df.to_dict(orient="records")
    for row_start in range(0, len(records), 3):
        cols = st.columns(3)
        for offset, col in enumerate(cols):
            if row_start + offset < len(records):
                with col:
                    render_property_card(records[row_start + offset])
