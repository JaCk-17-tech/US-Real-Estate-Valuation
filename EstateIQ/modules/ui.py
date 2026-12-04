"""Reusable UI components, CSS injection, and Plotly dark theming for EstateIQ."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
CSS_PATH = BASE_DIR / "assets" / "styles.css"


def inject_custom_css() -> None:
    """Inject EstateIQ custom dark-navy SaaS stylesheet."""
    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str, badge: str = "EstateIQ Intelligence") -> None:
    """Render a consistent SaaS hero header at the top of each module."""
    st.markdown(
        f"""
        <div class="eq-hero">
            <div class="eq-badge">{badge}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta: str | None = None,
    delta_tone: str = "info",
) -> None:
    """Render a styled KPI card with monospace metric value."""
    tone_cls = {
        "pos": "eq-delta-pos",
        "warn": "eq-delta-warn",
        "info": "eq-delta-info",
    }.get(delta_tone, "eq-delta-info")

    delta_html = f'<div class="eq-kpi-delta {tone_cls}">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="eq-kpi-card">
            <div class="eq-kpi-label">{label}</div>
            <div class="eq-kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_banner(title: str, body: str, kind: str = "info") -> None:
    """Render an informational or methodological warning banner."""
    cls = "eq-banner-warn" if kind == "warn" else "eq-banner-info"
    st.markdown(
        f'<div class="eq-banner {cls}"><strong>{title}</strong><br/>{body}</div>',
        unsafe_allow_html=True,
    )


def render_property_card(prop: dict[str, Any]) -> None:
    """Render an attractive Zillow/Redfin-inspired property listing card."""
    status = str(prop.get("status", "for_sale")).lower()
    if status == "sold":
        status_cls = "status-sold"
        status_label = "Historical Sold"
    elif status == "ready_to_build":
        status_cls = "status-ready"
        status_label = "Ready to Build"
    else:
        status_cls = "status-for-sale"
        status_label = "For Sale"

    price = prop.get("price")
    price_str = f"${price:,.0f}" if price is not None else "N/A"
    city = prop.get("city") or "Unknown City"
    state = prop.get("state") or ""
    zipcode = prop.get("zip_code")
    zip_str = f" {zipcode}" if zipcode else ""

    bed = prop.get("bed")
    bath = prop.get("bath")
    size = prop.get("house_size")
    acre = prop.get("acre_lot")

    bed_str = f"{int(bed)} bd" if bed is not None and bed == bed else "— bd"
    bath_str = f"{bath:.1f} ba".rstrip("0").rstrip(".") if bath is not None and bath == bath else "— ba"
    size_str = f"{size:,.0f} sqft" if size is not None and size == size else "— sqft"
    acre_str = f"{acre:.2f} ac" if acre is not None and acre == acre else "— ac"

    st.markdown(
        f"""
        <div class="eq-prop-card">
            <span class="eq-prop-status {status_cls}">{status_label}</span>
            <div class="eq-prop-price">{price_str}</div>
            <div class="eq-prop-loc">{city}, {state}{zip_str}</div>
            <div class="eq-prop-specs">
                <span class="eq-spec-pill">{bed_str}</span>
                <span class="eq-spec-pill">{bath_str}</span>
                <span class="eq-spec-pill">{size_str}</span>
                <span class="eq-spec-pill">{acre_str}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig: go.Figure, height: int = 400, title: str | None = None) -> go.Figure:
    """Apply consistent deep-navy fintech styling to any Plotly figure."""
    layout_kwargs: dict[str, Any] = {
        "paper_bgcolor": "rgba(17, 24, 39, 0.0)",
        "plot_bgcolor": "rgba(22, 32, 51, 0.45)",
        "font": {"family": "Inter, sans-serif", "color": "#E2E8F0", "size": 12},
        "height": height,
        "margin": {"l": 20, "r": 20, "t": 48 if title else 24, "b": 24},
        "xaxis": {"gridcolor": "rgba(148, 163, 184, 0.12)", "zerolinecolor": "rgba(148, 163, 184, 0.2)"},
        "yaxis": {"gridcolor": "rgba(148, 163, 184, 0.12)", "zerolinecolor": "rgba(148, 163, 184, 0.2)"},
        "legend": {"bgcolor": "rgba(10, 15, 30, 0.6)", "bordercolor": "rgba(56, 189, 248, 0.2)", "borderwidth": 1},
    }
    if title:
        layout_kwargs["title"] = {"text": title, "font": {"size": 15, "color": "#F8FAFC"}, "x": 0.01}
    fig.update_layout(**layout_kwargs)
    return fig
