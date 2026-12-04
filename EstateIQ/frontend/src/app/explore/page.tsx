"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { SlidersHorizontal, ChevronLeft, ChevronRight, Info } from "lucide-react";
import { apiFetch, SearchResponse } from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";
import LocationAutocomplete from "@/components/LocationAutocomplete";

interface FilterMeta {
  states: string[];
  statuses: string[];
}

function ExploreContent() {
  const searchParams = useSearchParams();

  const [location, setLocation] = useState(searchParams.get("location") || "");
  const [stateFilter, setStateFilter] = useState(searchParams.get("state") || "All");
  const [status, setStatus] = useState(searchParams.get("status") || "All");
  const [minPrice, setMinPrice] = useState(searchParams.get("min_price") || "");
  const [maxPrice, setMaxPrice] = useState(searchParams.get("max_price") || "");
  const [minBeds, setMinBeds] = useState("0");
  const [minBaths, setMinBaths] = useState("0");
  const [minSqft, setMinSqft] = useState("");
  const [sort, setSort] = useState("featured");
  const [page, setPage] = useState(1);

  const [statesList, setStatesList] = useState<string[]>([]);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<FilterMeta>("/api/properties/filters/meta")
      .then((res) => setStatesList(res.states))
      .catch(() => { });
  }, []);

  const fetchListings = useCallback(async (targetPage: number) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (location.trim()) qs.set("location", location.trim());
      if (stateFilter !== "All") qs.set("state", stateFilter);
      if (status !== "All") qs.set("status", status);
      if (minPrice) qs.set("min_price", minPrice);
      if (maxPrice) qs.set("max_price", maxPrice);
      if (Number(minBeds) > 0) qs.set("min_beds", minBeds);
      if (Number(minBaths) > 0) qs.set("min_baths", minBaths);
      if (minSqft) qs.set("min_sqft", minSqft);
      qs.set("sort", sort);
      qs.set("page", String(targetPage));
      qs.set("page_size", "12");

      const res = await apiFetch<SearchResponse>(`/api/properties/search?${qs.toString()}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load properties.");
    } finally {
      setLoading(false);
    }
  }, [location, stateFilter, status, minPrice, maxPrice, minBeds, minBaths, minSqft, sort]);

  useEffect(() => {
    fetchListings(page);
  }, [fetchListings, page]);

  const handleApply = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    fetchListings(1);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-[#0B192C]">
            Explore US Properties
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Browse residential listings from the USA Real Estate dataset.
          </p>
        </div>

        <div className="inline-flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-800">
          <Info className="h-4 w-4 shrink-0 text-amber-600" />
          Historical dataset records (not live MLS availability).
        </div>
      </div>

      {/* Filter Bar */}
      <form
        onSubmit={handleApply}
        className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="lg:col-span-2">
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              City, State, or ZIP
            </label>
            <div className="mt-1">
              <LocationAutocomplete
                value={location}
                onChange={(val) => setLocation(val)}
                onSelect={(s) => {
                  setLocation(s.query);
                  setPage(1);
                }}
                placeholder="e.g. Seattle, 98103, Texas"
                icon="search"
              />
            </div>
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              State
            </label>
            <select
              value={stateFilter}
              onChange={(e) => {
                setStateFilter(e.target.value);
                setPage(1);
              }}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            >
              <option value="All">All States</option>
              {statesList.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Status
            </label>
            <select
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            >
              <option value="All">All Statuses</option>
              <option value="for_sale">Dataset Listing</option>
              <option value="sold">Historical Sold</option>
              <option value="ready_to_build">Ready to Build</option>
            </select>
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Min Price ($)
            </label>
            <input
              type="number"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
              placeholder="Any"
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            />
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Max Price ($)
            </label>
            <input
              type="number"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Any"
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            />
          </div>
        </div>

        <div className="mt-3 grid gap-3 border-t border-slate-100 pt-3 sm:grid-cols-2 lg:grid-cols-6">
          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Bedrooms
            </label>
            <select
              value={minBeds}
              onChange={(e) => {
                setMinBeds(e.target.value);
                setPage(1);
              }}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            >
              <option value="0">Any Beds</option>
              <option value="1">1+ Beds</option>
              <option value="2">2+ Beds</option>
              <option value="3">3+ Beds</option>
              <option value="4">4+ Beds</option>
              <option value="5">5+ Beds</option>
            </select>
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Bathrooms
            </label>
            <select
              value={minBaths}
              onChange={(e) => {
                setMinBaths(e.target.value);
                setPage(1);
              }}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            >
              <option value="0">Any Baths</option>
              <option value="1">1+ Baths</option>
              <option value="2">2+ Baths</option>
              <option value="3">3+ Baths</option>
            </select>
          </div>

          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Min Size (sqft)
            </label>
            <input
              type="number"
              value={minSqft}
              onChange={(e) => setMinSqft(e.target.value)}
              placeholder="e.g. 1200"
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            />
          </div>

          <div className="lg:col-span-2">
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Sort Results
            </label>
            <select
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                setPage(1);
              }}
              className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-[#0B192C] outline-none"
            >
              <option value="featured">Featured Complete Listings</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="size_desc">Property Size: Largest First</option>
            </select>
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#0B192C] px-4 py-2 text-sm font-bold text-white transition hover:bg-teal-600"
            >
              <SlidersHorizontal className="h-4 w-4" />
              Apply Filters
            </button>
          </div>
        </div>
      </form>

      {/* Results Header */}
      <div className="mt-6 flex items-center justify-between text-sm text-slate-600">
        <span>
          {data ? (
            <>
              Showing <strong>{data.items.length}</strong> of{" "}
              <strong>{data.total.toLocaleString()}</strong> matching records
            </>
          ) : (
            "Loading properties..."
          )}
        </span>
        {data && (
          <span>
            Page <strong>{data.page}</strong> of{" "}
            <strong>{data.total_pages.toLocaleString()}</strong>
          </span>
        )}
      </div>

      {/* Grid */}
      {error && (
        <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-80 animate-pulse rounded-2xl border border-slate-200 bg-white"
            />
          ))}
        </div>
      ) : data && data.items.length > 0 ? (
        <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((prop) => (
            <PropertyCard key={prop.id} property={prop} />
          ))}
        </div>
      ) : (
        <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-12 text-center">
          <p className="text-base font-semibold text-[#0B192C]">
            No properties matched your filters.
          </p>
          <p className="mt-1 text-sm text-slate-500">
            Try clearing the location or widening your price range.
          </p>
        </div>
      )}

      {/* Pagination */}
      {data && data.total_pages > 1 && (
        <div className="mt-10 flex items-center justify-center gap-3">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-[#0B192C] transition hover:border-teal-500 disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" /> Previous
          </button>
          <span className="text-sm font-semibold text-slate-600">
            Page {page} / {data.total_pages.toLocaleString()}
          </span>
          <button
            disabled={page >= data.total_pages}
            onClick={() => setPage((p) => p + 1)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-[#0B192C] transition hover:border-teal-500 disabled:opacity-40"
          >
            Next <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}

export default function ExplorePage() {
  return (
    <Suspense fallback={<div className="p-12 text-center text-slate-500">Loading property explorer...</div>}>
      <ExploreContent />
    </Suspense>
  );
}
