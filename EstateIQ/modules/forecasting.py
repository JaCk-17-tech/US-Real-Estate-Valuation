"""Historical time-series trend analysis and statistical forecasting."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def build_king_county_monthly_series(df_kc: pd.DataFrame) -> pd.DataFrame:
    """Aggregate King County historical sales into a monthly time series (May 2014 - May 2015)."""
    df = df_kc.copy()
    df["month"] = df["sale_date"].dt.to_period("M").dt.to_timestamp()
    monthly = (
        df.groupby("month")
        .agg(
            sales_count=("price", "count"),
            median_price=("price", "median"),
            mean_price=("price", "mean"),
            median_ppsf=("price_per_sqft", "median"),
        )
        .reset_index()
        .sort_values("month")
    )
    return monthly


def build_ames_quarterly_series(df_ames: pd.DataFrame) -> pd.DataFrame:
    """Aggregate Ames historical sales into a quarterly time series (2006 - 2010)."""
    df = df_ames.copy()
    df["quarter"] = df["sale_date"].dt.to_period("Q").dt.to_timestamp()
    quarterly = (
        df.groupby("quarter")
        .agg(
            sales_count=("SalePrice", "count"),
            median_price=("SalePrice", "median"),
            mean_price=("SalePrice", "mean"),
            median_ppsf=("price_per_sqft", "median"),
        )
        .reset_index()
        .sort_values("quarter")
    )
    return quarterly


def forecast_time_series(
    dates: pd.Series,
    values: pd.Series,
    horizon: int = 4,
    freq: str = "MS",
) -> dict[str, Any]:
    """Fit Holt's Linear Trend (ExponentialSmoothing) with empirical residual intervals."""
    ts = pd.Series(values.values, index=pd.DatetimeIndex(dates))
    ts = ts.asfreq(freq).interpolate(method="linear")

    model = ExponentialSmoothing(
        ts,
        trend="add",
        seasonal=None,
        initialization_method="estimated",
    )
    fit = model.fit(optimized=True)
    forecast = fit.forecast(horizon)

    residuals = ts - fit.fittedvalues
    resid_std = float(np.std(residuals, ddof=1)) if len(residuals) > 2 else float(ts.std() * 0.05)

    steps = np.arange(1, horizon + 1)
    # Expanding uncertainty band with horizon sqrt(h)
    margin_80 = 1.2816 * resid_std * np.sqrt(steps)
    margin_95 = 1.9600 * resid_std * np.sqrt(steps)

    forecast_df = pd.DataFrame(
        {
            "date": forecast.index,
            "forecast": np.maximum(0.0, forecast.values),
            "lower_80": np.maximum(0.0, forecast.values - margin_80),
            "upper_80": np.maximum(0.0, forecast.values + margin_80),
            "lower_95": np.maximum(0.0, forecast.values - margin_95),
            "upper_95": np.maximum(0.0, forecast.values + margin_95),
        }
    )

    return {
        "model_name": "Holt's Additive Linear Trend (Exponential Smoothing)",
        "history_start": str(ts.index.min().date()),
        "history_end": str(ts.index.max().date()),
        "observations": int(len(ts)),
        "horizon": int(horizon),
        "in_sample_mae": round(float(np.mean(np.abs(residuals))), 2),
        "fitted": fit.fittedvalues,
        "forecast_df": forecast_df,
    }
