"use client";

import React, { useEffect, useState } from "react";
import { Scale, Check, MapPin } from "lucide-react";
import { apiFetch, CompareCatalogItem, formatUSD, getPropertyImage } from "@/lib/api";

export default function ComparePage() {
  const [source, setSource] = useState<"king_county" | "ames" | "usa">("king_county");
  const [catalog, setCatalog] = useState<CompareCatalogItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [compared, setCompared] = useState<CompareCatalogItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch<{ items: CompareCatalogItem[] }>(`/api/compare/catalog?source=${source}&limit=18`)
      .then((res) => {
        setCatalog(res.items);
        if (res.items.length >= 2) {
          setSelectedIds([res.items[0].id, res.items[1].id]);
        } else {
          setSelectedIds([]);
        }
      })
      .catch(() => setCatalog([]));
  }, [source]);

  useEffect(() => {
    if (selectedIds.length < 2) {
      setCompared([]);
      return;
    }
    setLoading(true);
    apiFetch<{ compared: CompareCatalogItem[] }>("/api/compare", {
      method: "POST",
      body: JSON.stringify({
        items: selectedIds.map((id) => ({ source, id })),
      }),
    })
      .then((res) => setCompared(res.compared))
      .catch(() => setCompared([]))
      .finally(() => setLoading(false));
  }, [selectedIds, source]);

  const toggleSelect = (id: number) => {
    if (selectedIds.includes(id)) {
      if (selectedIds.length > 2) {
        setSelectedIds(selectedIds.filter((x) => x !== id));
      }
      return;
    }
    if (selectedIds.length >= 3) {
      setSelectedIds([...selectedIds.slice(1), id]);
    } else {
      setSelectedIds([...selectedIds, id]);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-bold text-teal-700 ring-1 ring-teal-200">
            <Scale className="h-3.5 w-3.5" />
            Side-by-Side Comparison
          </span>
          <h1 className="mt-2 text-3xl font-extrabold tracking-tight text-[#0B192C]">
            Compare Properties
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Select 2 or 3 properties below to compare price, size, lot area, year
            built, and condition.
          </p>
        </div>

        <div className="flex rounded-xl border border-slate-200 bg-white p-1">
          {[
            { key: "king_county" as const, label: "King County, WA" },
            { key: "ames" as const, label: "Ames, IA" },
            { key: "usa" as const, label: "US Listings" },
          ].map((tab) => (
            <button
              key={tab.key}
              onClick={() => setSource(tab.key)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-bold transition ${
                source === tab.key
                  ? "bg-[#0B192C] text-white"
                  : "text-slate-600 hover:text-[#0B192C]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Selector Strip */}
      <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-5">
        <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
          Select 2 or 3 Properties ({selectedIds.length}/3 selected)
        </div>
        <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {catalog.slice(0, 9).map((item) => {
            const active = selectedIds.includes(item.id);
            return (
              <button
                key={item.id}
                onClick={() => toggleSelect(item.id)}
                className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-left text-xs transition ${
                  active
                    ? "border-teal-600 bg-teal-50/70 text-[#0B192C]"
                    : "border-slate-200 text-slate-600 hover:border-slate-300"
                }`}
              >
                <div className="truncate pr-2">
                  <div className="truncate font-bold">{item.title}</div>
                  <div className="text-slate-500">{formatUSD(item.price)}</div>
                </div>
                {active && (
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-teal-600 text-white">
                    <Check className="h-3 w-3" />
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Comparison Cards */}
      {loading ? (
        <div className="mt-8 grid gap-6 md:grid-cols-3">
          <div className="h-96 animate-pulse rounded-2xl bg-slate-200" />
          <div className="h-96 animate-pulse rounded-2xl bg-slate-200" />
        </div>
      ) : (
        <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {compared.map((prop) => (
            <div
              key={`${prop.source}-${prop.id}`}
              className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
            >
              <img
                src={getPropertyImage(prop.id)}
                alt={prop.title}
                className="h-44 w-full object-cover"
              />
              <div className="p-6">
                <div className="text-2xl font-extrabold text-[#0B192C]">
                  {formatUSD(prop.price)}
                </div>
                <p className="mt-1 flex items-center gap-1 text-sm font-medium text-slate-600">
                  <MapPin className="h-3.5 w-3.5 text-teal-600" />
                  {prop.location}
                </p>

                <dl className="mt-5 space-y-2.5 border-t border-slate-100 pt-4 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Bedrooms</dt>
                    <dd className="font-bold text-[#0B192C]">{prop.bedrooms ?? "—"}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Bathrooms</dt>
                    <dd className="font-bold text-[#0B192C]">{prop.bathrooms ?? "—"}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Living Area</dt>
                    <dd className="font-bold text-[#0B192C]">
                      {prop.sqft_living ? `${Math.round(prop.sqft_living).toLocaleString()} sqft` : "—"}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Land Area</dt>
                    <dd className="font-bold text-[#0B192C]">
                      {prop.sqft_lot ? `${Math.round(prop.sqft_lot).toLocaleString()} sqft` : "—"}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Price / Sqft</dt>
                    <dd className="font-bold text-teal-600">
                      {prop.price_per_sqft ? `$${Math.round(prop.price_per_sqft)}/sqft` : "—"}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Year Built</dt>
                    <dd className="font-bold text-[#0B192C]">{prop.year_built ?? "Not recorded"}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Condition / Quality</dt>
                    <dd className="font-semibold text-[#0B192C]">{prop.condition}</dd>
                  </div>
                </dl>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
