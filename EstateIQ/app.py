"""EstateIQ — AI-Powered US Real Estate Valuation & Property Intelligence Platform."""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

st.set_page_config(
    page_title="EstateIQ | US Real Estate Valuation & Intelligence",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from modules.ui import inject_custom_css
from pages import (
    comparable_properties,
    geographical_analysis,
    machine_learning_lab,
    market_intelligence,
    overview,
    property_explorer,
    property_valuation,
)

PAGES = {
    "Executive Overview": ("📊", overview.render),
    "Property Valuation": ("💎", property_valuation.render),
    "Property Explorer": ("🏘️", property_explorer.render),
    "Geographical Analysis": ("🗺️", geographical_analysis.render),
    "Comparable Properties": ("⚖️", comparable_properties.render),
    "Market Intelligence & Trends": ("📈", market_intelligence.render),
    "Machine Learning Lab": ("🤖", machine_learning_lab.render),
}


def main() -> None:
    inject_custom_css()

    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "Executive Overview"

    with st.sidebar:
        st.markdown(
            """
            <div class="eq-brand">
                <div class="eq-brand-title">EstateIQ</div>
                <div class="eq-brand-sub">US Property Intelligence</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        nav_labels = [f"{icon}  {name}" for name, (icon, _) in PAGES.items()]
        page_names = list(PAGES.keys())
        current_idx = page_names.index(st.session_state["current_page"])

        selected_label = st.radio(
            "Navigation",
            options=nav_labels,
            index=current_idx,
            label_visibility="collapsed",
        )
        selected_page = page_names[nav_labels.index(selected_label)]
        if selected_page != st.session_state["current_page"]:
            st.session_state["current_page"] = selected_page

        st.markdown("---")
        st.caption("**Data Sources (Isolated Markets)**")
        st.caption("• **USA Real Estate**: 2.22M+ Listings")
        st.caption("• **King County, WA**: 21,612 Sales (2014–15)")
        st.caption("• **Ames, IA**: 2,930 Sales (2006–10)")
        st.markdown("---")
        st.caption("Built with Python, Scikit-learn, Statsmodels, Plotly & PyDeck")

    active_page = st.session_state["current_page"]
    _, render_fn = PAGES[active_page]
    try:
        render_fn()
    except Exception as exc:
        st.error(f"An unexpected error occurred in **{active_page}**: {exc}")
        st.exception(exc)


if __name__ == "__main__":
    main()
