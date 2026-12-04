"""Module 7: Machine Learning Lab & Data Quality Diagnostics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules.data_loader import load_data_quality_report, load_model_metadata
from modules.ui import apply_plotly_theme, render_banner, render_kpi_card, render_page_header


def render() -> None:
    render_page_header(
        title="Machine Learning Lab & Model Diagnostics",
        subtitle=(
            "Compare trained regression models across King County and Ames datasets, inspect "
            "actual-vs-predicted accuracy, residuals, feature importances, and data quality audits."
        ),
        badge="Module 7 • ML Evaluation & Data Quality",
    )

    metadata = load_model_metadata()
    if not metadata:
        st.error("Model metadata not found. Run `python scripts/train_models.py` first.")
        return

    tab_ml, tab_dq = st.tabs(["🤖 Model Performance & Diagnostics", "🧹 Data Quality Report"])

    with tab_ml:
        region_choice = st.radio(
            "Select Regional Model Suite",
            options=["King County, Washington", "Ames, Iowa"],
            horizontal=True,
        )
        key = "king_county" if region_choice.startswith("King County") else "ames"
        reg_meta = metadata[key]

        best = reg_meta["best_metrics"]
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Best Model", reg_meta["best_model_name"], delta="Persisted via Joblib", delta_tone="pos")
        with k2:
            render_kpi_card("Test R² Score", f"{best['r2']:.4f}", delta=f"Test rows: {reg_meta['test_rows']:,}", delta_tone="pos")
        with k3:
            render_kpi_card("Test MAE", f"${best['mae']:,.0f}", delta=f"Train rows: {reg_meta['train_rows']:,}", delta_tone="info")
        with k4:
            render_kpi_card("Test RMSE", f"${best['rmse']:,.0f}", delta=f"{reg_meta['feature_count']} input features", delta_tone="info")

        st.markdown("#### Model Benchmark Comparison")
        comp_df = pd.DataFrame(reg_meta["metrics_comparison"])
        st.dataframe(
            comp_df[["model", "r2", "mae", "rmse"]].rename(
                columns={"model": "Algorithm", "r2": "R² Score", "mae": "MAE ($)", "rmse": "RMSE ($)"}
            ),
            use_container_width=True,
            hide_index=True,
        )

        c1, c2 = st.columns(2)
        with c1:
            fig_cmp = px.bar(
                comp_df,
                x="model",
                y="r2",
                color="model",
                text=comp_df["r2"].map(lambda v: f"{v:.4f}"),
                color_discrete_sequence=["#2DD4BF", "#3B82F6", "#38BDF8", "#F59E0B"],
                labels={"model": "Model", "r2": "R² Score"},
            )
            fig_cmp.update_traces(textposition="outside")
            apply_plotly_theme(fig_cmp, height=360, title="Model Comparison (R² Score)")
            st.plotly_chart(fig_cmp, use_container_width=True)

        with c2:
            fi_df = pd.DataFrame(reg_meta["feature_importance"][:12]).sort_values("importance", ascending=True)
            fig_fi = px.bar(
                fi_df,
                x="importance",
                y="feature",
                orientation="h",
                color="importance",
                color_continuous_scale="Tealgrn",
                labels={"importance": "Normalized Importance", "feature": "Feature"},
            )
            apply_plotly_theme(fig_fi, height=360, title=f"Top 12 Features ({reg_meta['best_model_name']})")
            st.plotly_chart(fig_fi, use_container_width=True)

        # Actual vs Predicted & Residual Distribution
        eval_sample = reg_meta.get("eval_sample", {})
        if eval_sample:
            ev_df = pd.DataFrame(eval_sample)
            p1, p2 = st.columns(2)
            with p1:
                fig_avp = px.scatter(
                    ev_df,
                    x="actual",
                    y="predicted",
                    opacity=0.55,
                    color_discrete_sequence=["#38BDF8"],
                    labels={"actual": "Actual Sale Price ($)", "predicted": "Predicted Price ($)"},
                )
                max_val = max(ev_df["actual"].max(), ev_df["predicted"].max())
                fig_avp.add_trace(
                    go.Scatter(
                        x=[0, max_val],
                        y=[0, max_val],
                        mode="lines",
                        name="Perfect Fit (y=x)",
                        line={"color": "#2DD4BF", "dash": "dash"},
                    )
                )
                apply_plotly_theme(fig_avp, height=370, title="Actual vs. Predicted Sale Prices (Test Set Sample)")
                st.plotly_chart(fig_avp, use_container_width=True)

            with p2:
                fig_res = px.histogram(
                    ev_df,
                    x="residual",
                    nbins=50,
                    color_discrete_sequence=["#14B8A6"],
                    labels={"residual": "Prediction Residual (Actual - Predicted, $)"},
                )
                fig_res.add_vline(x=0, line_dash="dash", line_color="#F59E0B")
                apply_plotly_theme(fig_res, height=370, title="Residual Error Distribution")
                st.plotly_chart(fig_res, use_container_width=True)

    with tab_dq:
        dq = load_data_quality_report()
        if not dq:
            st.info("Data quality report not found. Run `python scripts/data_quality.py`.")
            return

        render_banner(
            "Leak-Free Pipeline & Raw Data Preservation",
            "All three ZIP archives in `data/raw/` remain untouched. Imputation, scaling, and one-hot "
            "encoding are fit exclusively on training splits inside scikit-learn Pipelines.",
            kind="info",
        )

        for ds_key, rep in dq.items():
            with st.expander(f"{rep['dataset']} — {rep['total_records']:,} records", expanded=True):
                d1, d2, d3, d4 = st.columns(4)
                d1.metric("Total Records", f"{rep['total_records']:,}")
                d2.metric("Valid Records", f"{rep['valid_records']:,}")
                d3.metric("Duplicates", f"{rep['duplicate_records']:,}")
                d4.metric("Columns", f"{rep['columns']}")
                if rep["missing_value_pct"]:
                    miss_df = pd.DataFrame(
                        [{"Column": k, "Missing (%)": v} for k, v in sorted(rep["missing_value_pct"].items(), key=lambda x: -x[1])]
                    )
                    st.dataframe(miss_df, use_container_width=True, hide_index=True)
                else:
                    st.success("0% missing values across all columns.")
