"""Comparable property discovery using nearest-neighbor similarity on real records."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from modules.data_loader import load_ames, load_king_county


def find_king_county_comparables(subject_idx: int, n_comps: int = 6) -> tuple[pd.Series, pd.DataFrame]:
    """Find the most similar actual King County sales to a chosen subject property."""
    df = load_king_county().reset_index(drop=True)
    feature_cols = ["bedrooms", "bathrooms", "sqft_living", "sqft_lot", "grade", "yr_built", "lat", "long"]

    X = df[feature_cols].astype(float).fillna(df[feature_cols].median())
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Weight location and living area slightly higher for real estate comparability
    weights = np.array([1.0, 1.0, 1.8, 0.7, 1.4, 0.9, 1.6, 1.6])
    X_weighted = X_scaled * weights

    nn = NearestNeighbors(n_neighbors=min(n_comps + 1, len(df)), metric="euclidean")
    nn.fit(X_weighted)

    distances, indices = nn.kneighbors([X_weighted[subject_idx]])
    comp_indices = [idx for idx in indices[0] if idx != subject_idx][:n_comps]
    comp_dists = [dist for idx, dist in zip(indices[0], distances[0]) if idx != subject_idx][:n_comps]

    subject = df.iloc[subject_idx]
    comps = df.iloc[comp_indices].copy()
    comps["similarity_pct"] = [round(float(100.0 / (1.0 + d)), 1) for d in comp_dists]
    comps["price_diff"] = comps["price"] - subject["price"]
    comps["sqft_diff"] = comps["sqft_living"] - subject["sqft_living"]
    comps["age_diff"] = (2015 - comps["yr_built"]) - (2015 - subject["yr_built"])
    return subject, comps


def find_ames_comparables(subject_idx: int, n_comps: int = 6) -> tuple[pd.Series, pd.DataFrame]:
    """Find the most similar actual Ames Housing sales to a chosen subject property."""
    df = load_ames().reset_index(drop=True)
    feature_cols = ["Bedroom AbvGr", "Full Bath", "Gr Liv Area", "Lot Area", "Overall Qual", "Year Built", "Total Bsmt SF", "Garage Area"]

    X = df[feature_cols].astype(float).fillna(df[feature_cols].median())
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    weights = np.array([1.0, 1.0, 1.8, 0.8, 1.6, 1.1, 1.0, 0.8])
    X_weighted = X_scaled * weights

    nn = NearestNeighbors(n_neighbors=min(n_comps + 1, len(df)), metric="euclidean")
    nn.fit(X_weighted)

    distances, indices = nn.kneighbors([X_weighted[subject_idx]])
    comp_indices = [idx for idx in indices[0] if idx != subject_idx][:n_comps]
    comp_dists = [dist for idx, dist in zip(indices[0], distances[0]) if idx != subject_idx][:n_comps]

    subject = df.iloc[subject_idx]
    comps = df.iloc[comp_indices].copy()
    comps["similarity_pct"] = [round(float(100.0 / (1.0 + d)), 1) for d in comp_dists]
    comps["price_diff"] = comps["SalePrice"] - subject["SalePrice"]
    comps["sqft_diff"] = comps["Gr Liv Area"] - subject["Gr Liv Area"]
    comps["age_diff"] = (comps["Yr Sold"] - comps["Year Built"]) - (subject["Yr Sold"] - subject["Year Built"])
    return subject, comps
