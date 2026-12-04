"use client";

import React from "react";
import Link from "next/link";
import { BedDouble, Bath, Maximize2, MapPin } from "lucide-react";
import { formatUSD, getPropertyImage, PropertyListing } from "@/lib/api";

interface Props {
  property: PropertyListing;
}

export default function PropertyCard({ property }: Props) {
  const statusMap: Record<string, { label: string; cls: string }> = {
    for_sale: {
      label: "Dataset Listing",
      cls: "bg-teal-50 text-teal-700 border-teal-200",
    },
    sold: {
      label: "Historical Sold",
      cls: "bg-slate-100 text-slate-700 border-slate-200",
    },
    ready_to_build: {
      label: "Ready to Build",
      cls: "bg-amber-50 text-amber-700 border-amber-200",
    },
  };

  const badge = statusMap[property.status] || statusMap.for_sale;

  return (
    <Link
      href={`/properties/${property.id}`}
      className="group block overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl"
    >
      <div className="relative h-52 w-full overflow-hidden bg-slate-100">
        <img
          src={getPropertyImage(property.id)}
          alt={`${property.city}, ${property.state} residence`}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />
        <div className="absolute left-3 top-3">
          <span
            className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold backdrop-blur-sm ${badge.cls}`}
          >
            {badge.label}
          </span>
        </div>
        {property.price_per_sqft ? (
          <div className="absolute bottom-3 right-3 rounded-lg bg-[#0B192C]/80 px-2.5 py-1 text-xs font-semibold text-white backdrop-blur-sm">
            ${Math.round(property.price_per_sqft)}/sqft
          </div>
        ) : null}
      </div>

      <div className="p-5">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="text-xl font-extrabold tracking-tight text-[#0B192C]">
            {formatUSD(property.price)}
          </h3>
        </div>

        <p className="mt-1 flex items-center gap-1 text-sm font-medium text-slate-600">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-teal-600" />
          <span className="truncate">
            {property.city}, {property.state}
            {property.zip_code ? ` ${property.zip_code}` : ""}
          </span>
        </p>

        <div className="mt-4 flex items-center gap-4 border-t border-slate-100 pt-3.5 text-xs font-semibold text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <BedDouble className="h-4 w-4 text-slate-400" />
            {property.bedrooms !== null ? `${Math.round(property.bedrooms)} bd` : "— bd"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Bath className="h-4 w-4 text-slate-400" />
            {property.bathrooms !== null ? `${property.bathrooms} ba` : "— ba"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Maximize2 className="h-3.5 w-3.5 text-slate-400" />
            {property.house_size !== null
              ? `${Math.round(property.house_size).toLocaleString()} sqft`
              : "— sqft"}
          </span>
        </div>
      </div>
    </Link>
  );
}
