export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface PropertyListing {
  id: number;
  source: string;
  price: number | null;
  city: string;
  state: string;
  zip_code: string | null;
  bedrooms: number | null;
  bathrooms: number | null;
  house_size: number | null;
  acre_lot: number | null;
  price_per_sqft: number | null;
  status: string;
  prev_sold_date: string | null;
  dataset_label: string;
  supported_valuation_region?: "king_county" | "ames" | null;
}

export interface SearchResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  dataset_notice: string;
  items: PropertyListing[];
}

export interface RecentComparable {
  sale_price: number;
  time_adjusted_implied?: number;
  sale_date: string;
  sqft_living: number;
  bedrooms: number;
  bathrooms: number;
  zipcode: string;
  yr_built: number;
  grade: number;
  similarity_score: number;
  price_per_sqft: number;
}

export interface ValuationResponse {
  region: string;
  region_key: string;
  price_basis: string;
  valuation_method?: string;
  data_coverage?: string;
  data_source?: string;
  valuation_disclaimer?: string;
  estimated_value: number;
  ml_estimate?: number;
  comps_estimate?: number | null;
  lower_estimate: number;
  upper_estimate: number;
  confidence_level?: string;
  confidence_note?: string;
  local_annual_trend_pct?: number;
  recent_comparables?: RecentComparable[];
  model_used: string;
  metrics: {
    r2: number;
    mae: number;
    rmse: number;
    medae?: number;
    mdape_pct?: number;
    within_10_pct?: number;
  };
  top_factors: { feature: string; importance: number }[];
  local_median: number | null;
}

export interface CompareCatalogItem {
  id: number;
  source: "king_county" | "ames" | "usa";
  title: string;
  price: number;
  location: string;
  bedrooms: number | null;
  bathrooms: number | null;
  sqft_living: number | null;
  sqft_lot: number | null;
  year_built: number | null;
  condition: string;
  price_per_sqft?: number | null;
}

export const PLACEHOLDER_IMAGES = [
  "/images/hero-home.jpg",
  "/images/home-craftsman.jpg",
  "/images/home-suburban.jpg",
  "/images/home-interior.jpg",
];

export function getPropertyImage(id: number): string {
  return PLACEHOLDER_IMAGES[Math.abs(id) % PLACEHOLDER_IMAGES.length];
}

export function formatUSD(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(val);
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "API request failed");
  }
  return res.json();
}
