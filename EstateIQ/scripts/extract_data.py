"""Automatic ZIP extraction utility for EstateIQ raw datasets.

Preserves original ZIP archives in ``data/raw/`` and extracts CSV files into
``data/processed/extracted/``.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import zipfile

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("estateiq.extract")

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
EXTRACTED_DIR = BASE_DIR / "data" / "processed" / "extracted"

EXPECTED_DATASETS = {
    "usa_real_estate": ("USA Real Estate Dataset.zip", "realtor-data.zip.csv"),
    "king_county": ("House sales in USA.zip", "kc_house_data.csv"),
    "ames": ("Ames.zip", "AmesHousing.csv"),
}


def extract_all(force: bool = False) -> dict[str, Path]:
    """Extract all raw ZIP datasets into ``data/processed/extracted/``.

    Parameters
    ----------
    force:
        Re-extract even if the target CSV already exists.

    Returns
    -------
    dict[str, Path]
        Mapping from dataset key to extracted CSV path.
    """
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    extracted_paths: dict[str, Path] = {}

    for key, (zip_name, csv_name) in EXPECTED_DATASETS.items():
        zip_path = RAW_DIR / zip_name
        target_csv = EXTRACTED_DIR / csv_name

        if not zip_path.exists():
            raise FileNotFoundError(f"Required raw archive not found: {zip_path}")

        if target_csv.exists() and not force:
            logger.info("Already extracted [%s]: %s (%.2f MB)", key, target_csv.name, target_csv.stat().st_size / 1e6)
            extracted_paths[key] = target_csv
            continue

        logger.info("Extracting %s -> %s", zip_path.name, EXTRACTED_DIR)
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = zf.namelist()
            if csv_name not in members:
                raise ValueError(f"Expected '{csv_name}' inside {zip_name}, found {members}")
            zf.extract(csv_name, path=EXTRACTED_DIR)

        logger.info("Extracted [%s]: %s (%.2f MB)", key, target_csv.name, target_csv.stat().st_size / 1e6)
        extracted_paths[key] = target_csv

    return extracted_paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract EstateIQ raw ZIP datasets.")
    parser.add_argument("--force", action="store_true", help="Force re-extraction of all archives.")
    args = parser.parse_args()
    paths = extract_all(force=args.force)
    for ds_key, csv_path in paths.items():
        print(f"{ds_key}: {csv_path}")
