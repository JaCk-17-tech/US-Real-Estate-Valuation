"""Module 5: Comparable Property Analysis using Nearest-Neighbor Similarity."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.comparable_properties import find_ames_comparables, find_king_county_comparables
from modules.data_loader import load_ames, load_king_county
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header


def render() -> None:
    render_page_header(
        title="Comparable Property Analysis",
        subtitle=(
            "Select an actual property record and discover the nearest comparable sales "
            "using standardized multi-attribute similarity."
        ),
        badge="Module 5 • Nearest-Neighbor Comps",
    )

    render_banner(
        "Verified Comparable Records Only",
        "All comparable properties are retrieved directly from actual historical transaction datasets "
        "using weighted Euclidean nearest-neighbor matching. No synthetic comparables are generated.",
        kind="info",
    )

    market = st.radio(
        "Select Market Dataset",
        options=["King County, WA", "Ames, IA"],
        horizontal=True,
    )

    if market == "King County, WA":
        _render_kc_comps()
    else:
        _render_ames_comps()


def _render_kc_comps() -> None:
    df = load_king_county().reset_index(drop=True)
    zips = sorted(df["zipcode"].unique().tolist())

    c1, c2, c3 = st.columns([1.2, 2, 1])
    selected_zip = c1.selectbox("Filter Subject by ZIP", options=zips, index=zips.index("98103") if "98103" in zips else 0)
    zip_indices = df[df["zipcode"] == selected_zip].index.tolist()

    def _fmt_kc(idx: int) -> str:
        r = df.iloc[idx]
        return f"ID {r['id']} | ${r['price']:,.0f} | {int(r['bedrooms'])}bd/{r['bathrooms']:.1f}ba | {int(r['sqft_living']):,} sqft"

    subject_idx = c2.selectbox("Select Subject Property", options=zip_indices[:100], format_func=_fmt_kc)
    n_comps = c3.slider("Comparables", min_value=3, max_value=10, value=5)

    subject, comps = find_king_county_comparables(subject_idx, n_comps=n_comps)

    st.markdown("#### Subject Property Profile")
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Sale Price", f"${subject['price']:,.0f}", delta=f"ZIP {subject['zipcode']}", delta_tone="info")
    with k2:
        render_kpi_card("Living Area", f"{int(subject['sqft_living']):,} sqft", delta=f"Lot: {int(subject['sqft_lot']):,} sqft", delta_tone="info")
    with k3:
        render_kpi_card("Beds / Baths", f"{int(subject['bedrooms'])} / {subject['bathrooms']:.1f}", delta=f"Floors: {subject['floors']}", delta_tone="info")
    with k4:
        render_kpi_card("Grade / Cond", f"{int(subject['grade'])} / {int(subject['condition'])}", delta=f"Built {int(subject['yr_built'])}", delta_tone="info")
    with k5:
        avg_comp_price = float(comps["price"].mean())
        diff_pct = (subject["price"] - avg_comp_price) / avg_comp_price * 100
        render_kpi_card("Comps Mean", f"${avg_comp_price:,.0f}", delta=f"Subject {diff_pct:+.1f}% vs Comps", delta_tone="pos" if diff_pct <= 0 else "warn")

    display_cols = [
        "id", "zipcode", "price", "similarity_pct", "price_diff", "bedrooms", "bathrooms",
        "sqft_living", "sqft_diff", "sqft_lot", "grade", "yr_built", "age_diff",
    ]
    st.markdown("#### Most Similar Comparable Properties")
    st.dataframe(comps[display_cols], use_container_width=True, hide_index=True)

    # Price comparison bar chart
    plot_df = pd.concat(
        [
            pd.DataFrame([{"label": "Subject Property", "price": subject["price"], "type": "Subject"}]),
            pd.DataFrame(
                [
                    {"label": f"Comp #{i+1} ({r['similarity_pct']}%)", "price": r["price"], "type": "Comparable"}
                    for i, (_, r) in enumerate(comps.iterrows())
                ]
            ),
        ],
        ignore_index=True,
    )
    fig = px.bar(
        plot_df,
        x="label",
        y="price",
        color="type",
        color_discrete_map={"Subject": "#38BDF8", "Comparable": "#14B8A6"},
        labels={"label": "Property", "price": "Sale Price ($)"},
    )
    apply_plotly_theme(fig, height=340, title="Subject vs. Comparable Sale Prices")
    st.plotly_chart(fig, use_container_width=True)


def _render_ames_comps() -> None:
    df = load_ames().reset_index(drop=True)
    neighborhoods = sorted(df["Neighborhood"].unique().tolist())

    c1, c2, c3 = st.columns([1.2, 2, 1])
    selected_nb = c1.selectbox("Filter Subject by Neighborhood", options=neighborhoods, index=neighborhoods.index("NAmes") if "NAmes" in neighborhoods else 0)
    nb_indices = df[df["Neighborhood"] == selected_nb].index.tolist()

    def _fmt_ames(idx: int) -> str:
        r = df.iloc[idx]
        return f"PID {r['PID']} | ${r['SalePrice']:,.0f} | {int(r['Bedroom AbvGr'])}bd/{int(r['Full Bath'])}ba | {int(r['Gr Liv Area']):,} sqft"

    subject_idx = c2.selectbox("Select Subject Property", options=nb_indices[:100], format_func=_fmt_ames)
    n_comps = c3.slider("Comparables", min_value=3, max_value=10, value=5)

    subject, comps = find_ames_comparables(subject_idx, n_comps=n_comps)

    st.markdown("#### Subject Property Profile")
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Sale Price", f"${subject['SalePrice']:,.0f}", delta=f"{subject['Neighborhood']}", delta_tone="info")
    with k2:
        render_kpi_card("Living Area", f"{int(subject['Gr Liv Area']):,} sqft", delta=f"Lot: {int(subject['Lot Area']):,} sqft", delta_tone="info")
    with k3:
        render_kpi_card("Beds / Baths", f"{int(subject['Bedroom AbvGr'])} / {int(subject['Full Bath'])}", delta=f"Garage: {int(subject['Garage Cars'])} cars", delta_tone="info")
    with k4:
        render_kpi_card("Quality / Cond", f"{int(subject['Overall Qual'])} / {int(subject['Overall Cond'])}", delta=f"Built {int(subject['Year Built'])}", delta_tone="info")
    with k5:
        avg_comp_price = float(comps["SalePrice"].mean())
        diff_pct = (subject["SalePrice"] - avg_comp_price) / avg_comp_price * 100
        render_kpi_card("Comps Mean", f"${avg_comp_price:,.0f}", delta=f"Subject {diff_pct:+.1f}% vs Comps", delta_tone="pos" if diff_pct <= 0 else "warn")

    display_cols = [
        "PID", "Neighborhood", "SalePrice", "similarity_pct", "price_diff",
        "Bedroom AbvGr", "Full Bath", "Gr Liv Area", "sqft_diff", "Lot Area", "Overall Qual", "Year Built",
    ]
    st.markdown("#### Most Similar Comparable Properties")
    st.dataframe(comps[display_cols], use_container_width=True, hide_index=True)
