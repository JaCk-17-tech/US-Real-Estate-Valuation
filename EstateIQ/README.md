# EstateIQ — AI-Powered US Real Estate Marketplace & Valuation Platform

**Tagline:** *Discover Properties. Understand Value. Invest Smarter.*

EstateIQ is a full-stack real estate marketplace and AI valuation platform built with **Next.js + Tailwind CSS + Framer Motion** on the frontend and **FastAPI + Scikit-learn + Pandas** on the backend, preserving all original datasets, preprocessing pipelines, and trained regional ML models.

## Architecture

```text
EstateIQ/
├── api/                            # FastAPI REST backend & SQLite auth
│   ├── main.py                     # API endpoints (search, details, valuation, compare, insights, auth)
│   ├── data_service.py             # Cached dataset & regional ML prediction service
│   └── auth_db.py                  # SQLite user account persistence
├── frontend/                       # Next.js 15 + React 19 + Tailwind CSS + Framer Motion
│   ├── public/images/              # Architectural property photography
│   └── src/app/                    # Home, Explore, Property Details, AI Valuation, Compare, About, Auth
├── data/
│   ├── raw/                        # Original untouched ZIP archives
│   └── processed/                  # Extracted CSVs & cleaned pickle caches
├── models/                         # Persisted regional ML pipelines & metadata
├── modules/                        # Shared preprocessing, feature engineering & forecasting
├── scripts/                        # Extraction, data quality & model training scripts
└── app.py                          # Legacy Streamlit analytics dashboard (preserved)
```

## Datasets & Regional Model Scope

- **USA Real Estate Dataset** (`realtor-data.zip.csv`): 2,223,405 cleaned historical listings across 55 US states/territories.
- **King County House Sales** (`kc_house_data.csv`): 21,612 historical sales (May 2014 – May 2015) powering the King County valuation model.
- **Ames Housing Dataset** (`AmesHousing.csv`): 2,930 historical sales (2006 – 2010) powering the Ames valuation model.

## Running Locally

### 1. Start the FastAPI Backend (Port 8000)
```bash
cd US_Real_Estate_Valuation/EstateIQ
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

### 2. Start the Next.js Frontend (Port 3000)
```bash
cd US_Real_Estate_Valuation/EstateIQ/frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser.
