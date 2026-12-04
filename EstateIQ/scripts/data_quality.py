"""Generate comprehensive data quality reports for all three EstateIQ datasets."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.quality")

BASE_DIR = Path(__file__).resolve().parent.parent
EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"
OUTPUTS_DIR = BASE_DIR / "outputs"


def _iqr_outlier_count(series: pd.Series) -> int:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) < 4:
        return 0
    q1 = s.quantile(0.25)
    q3 = s.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return int(((s < lower) | (s > upper)).sum())


def profile_dataset(
    name: str,
    csv_path: Path,
    price_col: str,
    required_cols: list[str],
    numeric_outlier_cols: list[str],
    dtypes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute data quality statistics for a single CSV dataset."""
    logger.info("Profiling %s (%s)...", name, csv_path.name)
    df = pd.read_csv(csv_path, dtype=dtypes, low_memory=False)
    total_records = int(len(df))
    duplicate_records = int(df.duplicated().sum())

    missing_pct = {
        col: round(float(df[col].isna().mean() * 100), 2)
        for col in df.columns
    }
    cols_with_missing = {k: v for k, v in missing_pct.items() if v > 0}

    # Valid records: non-null required cols and positive price
    valid_mask = df[required_cols].notna().all(axis=1)
    price_num = pd.to_numeric(df[price_col], errors="coerce")
    valid_mask &= price_num.notna() & (price_num > 0)
    valid_records = int(valid_mask.sum())

    outliers = {
        col: _iqr_outlier_count(df[col])
        for col in numeric_outlier_cols
        if col in df.columns
    }

    price_valid = price_num[price_num > 0].dropna()
    price_summary = {
        "min": round(float(price_valid.min()), 2) if len(price_valid) else None,
        "median": round(float(price_valid.median()), 2) if len(price_valid) else None,
        "mean": round(float(price_valid.mean()), 2) if len(price_valid) else None,
        "max": round(float(price_valid.max()), 2) if len(price_valid) else None,
    }

    return {
        "dataset": name,
        "file": csv_path.name,
        "total_records": total_records,
        "columns": int(len(df.columns)),
        "valid_records": valid_records,
        "invalid_or_incomplete_records": total_records - valid_records,
        "duplicate_records": duplicate_records,
        "missing_value_pct": cols_with_missing,
        "outlier_counts_iqr": outliers,
        "price_summary": price_summary,
    }


def run_quality_reports() -> dict[str, Any]:
    """Profile all three datasets and persist JSON and Markdown reports."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    usa_dtypes = {
        "status": "string",
        "city": "string",
        "state": "string",
        "zip_code": "string",
    }

    reports = {
        "usa_real_estate": profile_dataset(
            name="USA Real Estate Dataset (Listings)",
            csv_path=EXTRACTED_DIR / "realtor-data.zip.csv",
            price_col="price",
            required_cols=["price", "state"],
            numeric_outlier_cols=["price", "bed", "bath", "acre_lot", "house_size"],
            dtypes=usa_dtypes,
        ),
        "king_county": profile_dataset(
            name="King County House Sales (Historical Transactions)",
            csv_path=EXTRACTED_DIR / "kc_house_data.csv",
            price_col="price",
            required_cols=["price", "bedrooms", "bathrooms", "sqft_living", "lat", "long"],
            numeric_outlier_cols=["price", "bedrooms", "bathrooms", "sqft_living", "sqft_lot"],
        ),
        "ames": profile_dataset(
            name="Ames Housing Dataset (Historical Transactions)",
            csv_path=EXTRACTED_DIR / "AmesHousing.csv",
            price_col="SalePrice",
            required_cols=["SalePrice", "Gr Liv Area", "Overall Qual", "Neighborhood"],
            numeric_outlier_cols=["SalePrice", "Gr Liv Area", "Lot Area", "Total Bsmt SF", "Garage Area"],
        ),
    }

    json_path = OUTPUTS_DIR / "data_quality_report.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(reports, f, indent=2)

    md_lines = ["# EstateIQ Data Quality Report\n"]
    for key, rep in reports.items():
        md_lines.append(f"## {rep['dataset']} (`{rep['file']}`)\n")
        md_lines.append(f"- **Total records**: {rep['total_records']:,}")
        md_lines.append(f"- **Columns**: {rep['columns']}")
        md_lines.append(f"- **Valid records**: {rep['valid_records']:,}")
        md_lines.append(f"- **Duplicate records**: {rep['duplicate_records']:,}")
        ps = rep["price_summary"]
        md_lines.append(
            f"- **Price range (valid > 0)**: Min ${ps['min']:,.0f} | Median ${ps['median']:,.0f} | "
            f"Mean ${ps['mean']:,.0f} | Max ${ps['max']:,.0f}"
        )
        md_lines.append(f"- **IQR Outliers**: {rep['outlier_counts_iqr']}")
        md_lines.append(f"- **Columns with missing values (%)**: {len(rep['missing_value_pct'])} columns")
        if rep["missing_value_pct"]:
            top_missing = sorted(rep["missing_value_pct"].items(), key=lambda x: -x[1])[:10]
            md_lines.append("  - Top missing: " + ", ".join(f"`{k}` ({v}%)" for k, v in top_missing))
        md_lines.append("")

    md_path = OUTPUTS_DIR / "data_quality_report.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    logger.info("Saved quality reports to %s and %s", json_path, md_path)
    return reports


if __name__ == "__main__":
    summary = run_quality_reports()
    for k, v in summary.items():
        print(f"[{k}] total={v['total_records']:,}, valid={v['valid_records']:,}, dups={v['duplicate_records']:,}")
