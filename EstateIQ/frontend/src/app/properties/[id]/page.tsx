"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  BedDouble,
  Bath,
  Maximize2,
  Trees,
  MapPin,
  Sparkles,
  Calendar,
  Info,
} from "lucide-react";
import {
  apiFetch,
  formatUSD,
  PLACEHOLDER_IMAGES,
  PropertyListing,
} from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";

interface PropertyDetailResponse {
  property: PropertyListing;
  similar_properties: PropertyListing[];
}

export default function PropertyDetailPage() {
  const params = useParams();
  const propertyId = params?.id as string;

  const [detail, setDetail] = useState<PropertyDetailResponse | null>(null);
  const [activeImage, setActiveImage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!propertyId) return;
    setLoading(true);
    apiFetch<PropertyDetailResponse>(`/api/properties/${propertyId}`)
      .then((res) => {
        setDetail(res);
        setActiveImage(Number(propertyId) % PLACEHOLDER_IMAGES.length);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Property not found."))
      .finally(() => setLoading(false));
  }, [propertyId]);

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12">
        <div className="h-96 animate-pulse rounded-3xl bg-slate-200" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-[#0B192C]">Property Not Found</h1>
        <p className="mt-2 text-sm text-slate-600">{error}</p>
        <Link
          href="/explore"
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-[#0B192C] px-5 py-2.5 text-sm font-bold text-white"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Explore
        </Link>
      </div>
    );
  }

  const { property, similar_properties } = detail;

  const valuationHref = property.supported_valuation_region
    ? `/valuation?region=${property.supported_valuation_region}&beds=${property.bedrooms || 3}&baths=${property.bathrooms || 2}&sqft=${property.house_size || 1800}&zip=${property.zip_code || ""}`
    : "/valuation";

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        href="/explore"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-[#0B192C]"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Explore Properties
      </Link>

      {/* Gallery */}
      <div className="mt-5 grid gap-4 lg:grid-cols-12">
        <div className="overflow-hidden rounded-3xl bg-slate-100 lg:col-span-8">
          <img
            src={PLACEHOLDER_IMAGES[activeImage]}
            alt={`${property.city}, ${property.state}`}
            className="h-[360px] w-full object-cover sm:h-[460px]"
          />
        </div>
        <div className="grid grid-cols-4 gap-3 lg:col-span-4 lg:grid-cols-2">
          {PLACEHOLDER_IMAGES.map((img, idx) => (
            <button
              key={img}
              onClick={() => setActiveImage(idx)}
              className={`overflow-hidden rounded-2xl border-2 transition ${
                activeImage === idx
                  ? "border-teal-600 ring-2 ring-teal-500/20"
                  : "border-transparent opacity-80 hover:opacity-100"
              }`}
            >
              <img src={img} alt="Property view" className="h-24 w-full object-cover lg:h-[222px]" />
            </button>
          ))}
        </div>
      </div>

      {/* Main Info + Action Card */}
      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-full bg-teal-50 px-3 py-1 text-xs font-bold text-teal-700 ring-1 ring-teal-200">
              {property.dataset_label}
            </span>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
              Status: {property.status}
            </span>
          </div>

          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-[#0B192C] sm:text-4xl">
            {formatUSD(property.price)}
          </h1>
          <p className="mt-2 flex items-center gap-1.5 text-base font-medium text-slate-600">
            <MapPin className="h-4 w-4 text-teal-600" />
            {property.city}, {property.state}
            {property.zip_code ? ` ${property.zip_code}` : ""}
          </p>

          {/* Key Specs Strip */}
          <div className="mt-6 grid grid-cols-2 gap-4 rounded-2xl border border-slate-200 bg-white p-5 sm:grid-cols-4">
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-400">
                <BedDouble className="h-4 w-4 text-teal-600" /> Bedrooms
              </div>
              <div className="mt-1 text-xl font-extrabold text-[#0B192C]">
                {property.bedrooms !== null ? Math.round(property.bedrooms) : "—"}
              </div>
            </div>
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-400">
                <Bath className="h-4 w-4 text-teal-600" /> Bathrooms
              </div>
              <div className="mt-1 text-xl font-extrabold text-[#0B192C]">
                {property.bathrooms !== null ? property.bathrooms : "—"}
              </div>
            </div>
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-400">
                <Maximize2 className="h-4 w-4 text-teal-600" /> Living Area
              </div>
              <div className="mt-1 text-xl font-extrabold text-[#0B192C]">
                {property.house_size !== null
                  ? `${Math.round(property.house_size).toLocaleString()} sqft`
                  : "—"}
              </div>
            </div>
            <div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-400">
                <Trees className="h-4 w-4 text-teal-600" /> Land Area
              </div>
              <div className="mt-1 text-xl font-extrabold text-[#0B192C]">
                {property.acre_lot !== null ? `${property.acre_lot.toFixed(2)} ac` : "—"}
              </div>
            </div>
          </div>

          {/* Dataset Details */}
          <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-6">
            <h2 className="text-lg font-bold text-[#0B192C]">
              Property Specifications &amp; Dataset Information
            </h2>
            <div className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">Record ID</span>
                <span className="font-semibold text-[#0B192C]">#{property.id}</span>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">Price per Sqft</span>
                <span className="font-semibold text-[#0B192C]">
                  {property.price_per_sqft ? `$${Math.round(property.price_per_sqft)}/sqft` : "N/A"}
                </span>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <span className="text-slate-500">ZIP Code</span>
                <span className="font-semibold text-[#0B192C]">{property.zip_code || "N/A"}</span>
              </div>
              <div className="flex justify-between border-b border-slate-100 pb-2">
                <span className="flex items-center gap-1 text-slate-500">
                  <Calendar className="h-3.5 w-3.5" /> Prev. Sold Date
                </span>
                <span className="font-semibold text-[#0B192C]">
                  {property.prev_sold_date || "Not recorded"}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Action Card */}
        <div className="lg:col-span-4">
          <div className="sticky top-24 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="text-lg font-bold text-[#0B192C]">
              AI Property Valuation
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              {property.supported_valuation_region
                ? `This property falls within a supported regional ML valuation market (${property.supported_valuation_region === "king_county" ? "King County, WA" : "Ames, IA"}).`
                : "Regional ML valuation models are trained for King County, WA and Ames, IA. Click below to run an AI valuation in our supported markets."}
            </p>
            <Link
              href={valuationHref}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-teal-700"
            >
              <Sparkles className="h-4 w-4" />
              Estimate This Property&apos;s Value
            </Link>

            <Link
              href="/compare"
              className="mt-3 flex w-full items-center justify-center rounded-xl border border-slate-200 px-5 py-2.5 text-sm font-semibold text-[#0B192C] transition hover:border-teal-500"
            >
              Compare With Other Homes
            </Link>

            <div className="mt-5 flex items-start gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-500">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
              <span>
                Photos are licensed architectural placeholders. Price and specs
                come directly from the USA Real Estate dataset.
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Similar Properties */}
      {similar_properties.length > 0 && (
        <section className="mt-14">
          <h2 className="text-2xl font-extrabold text-[#0B192C]">
            Similar Properties in {property.state}
          </h2>
          <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {similar_properties.map((sim) => (
              <PropertyCard key={sim.id} property={sim} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
