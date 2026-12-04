"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  Search,
  Sparkles,
  ArrowRight,
  ShieldCheck,
  TrendingUp,
  Scale,
  MapPin,
} from "lucide-react";
import { apiFetch, formatUSD, PropertyListing, SearchResponse } from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";
import LocationAutocomplete from "@/components/LocationAutocomplete";

interface MarketInsights {
  national_summary: {
    total_records: number;
    states_covered: number;
    median_listing_price: number;
    avg_listing_price: number;
    median_house_size: number;
  };
  top_markets: {
    state: string;
    listing_count: number;
    median_price: number;
    avg_price: number;
  }[];
}

export default function HomePage() {
  const router = useRouter();
  const [location, setLocation] = useState("");
  const [status, setStatus] = useState("All");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [featured, setFeatured] = useState<PropertyListing[]>([]);
  const [insights, setInsights] = useState<MarketInsights | null>(null);

  useEffect(() => {
    apiFetch<SearchResponse>("/api/properties/search?page_size=6&sort=featured")
      .then((res) => setFeatured(res.items))
      .catch(() => setFeatured([]));

    apiFetch<MarketInsights>("/api/market/insights")
      .then((res) => setInsights(res))
      .catch(() => setInsights(null));
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (location.trim()) params.set("location", location.trim());
    if (status !== "All") params.set("status", status);
    if (minPrice) params.set("min_price", minPrice);
    if (maxPrice) params.set("max_price", maxPrice);
    router.push(`/explore?${params.toString()}`);
  };

  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-[#0B192C]">
        <img
          src="/images/hero-home.jpg"
          alt="Luxury residential property at twilight"
          className="absolute inset-0 h-full w-full object-cover opacity-55"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-[#0B192C]/70 via-[#0B192C]/55 to-[#0B192C]/85" />

        <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 sm:py-28 lg:px-8">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55 }}
            className="max-w-3xl"
          >
            <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-500/20 px-3.5 py-1 text-xs font-semibold text-teal-300 ring-1 ring-teal-400/30 backdrop-blur-sm">
              <Sparkles className="h-3.5 w-3.5" />
              Discover Properties. Understand Value. Invest Smarter.
            </span>

            <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight text-white sm:text-5xl lg:text-6xl">
              Find Your Place.
              <br />
              Know Its True Value.
            </h1>

            <p className="mt-4 max-w-2xl text-base text-slate-200 sm:text-lg">
              Discover properties and make smarter real estate decisions with
              AI-powered valuation.
            </p>
          </motion.div>

          {/* Search Bar Card */}
          <motion.form
            onSubmit={handleSearch}
            initial={{ opacity: 0, y: 22 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="mt-9 rounded-2xl bg-white p-4 shadow-2xl sm:p-5"
          >
            <div className="grid gap-3 md:grid-cols-12">
              <div className="md:col-span-4">
                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Location
                </label>
                <div className="mt-1">
                  <LocationAutocomplete
                    value={location}
                    onChange={setLocation}
                    placeholder="City, State, or ZIP (e.g. Seattle, CA)"
                  />
                </div>
              </div>

              <div className="md:col-span-2">
                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Listing Type
                </label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-[#0B192C] outline-none"
                >
                  <option value="All">All Types</option>
                  <option value="for_sale">Dataset Listing</option>
                  <option value="sold">Historical Sold</option>
                  <option value="ready_to_build">Ready to Build</option>
                </select>
              </div>

              <div className="md:col-span-2">
                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Min Price
                </label>
                <input
                  type="number"
                  value={minPrice}
                  onChange={(e) => setMinPrice(e.target.value)}
                  placeholder="$100,000"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-[#0B192C] outline-none placeholder:text-slate-400"
                />
              </div>

              <div className="md:col-span-2">
                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  Max Price
                </label>
                <input
                  type="number"
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  placeholder="$1,500,000"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-[#0B192C] outline-none placeholder:text-slate-400"
                />
              </div>

              <div className="flex items-end md:col-span-2">
                <button
                  type="submit"
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-teal-700"
                >
                  <Search className="h-4 w-4" />
                  Explore Properties
                </button>
              </div>
            </div>

            <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
              <p className="text-xs text-slate-500">
                Search across 2.22M+ historical US residential property records.
              </p>
              <Link
                href="/valuation"
                className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0B192C] transition hover:text-teal-600"
              >
                <Sparkles className="h-3.5 w-3.5 text-teal-600" />
                Estimate Property Value
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </motion.form>
        </div>
      </section>

      {/* Platform Introduction */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="text-center">
          <h2 className="text-2xl font-extrabold tracking-tight text-[#0B192C] sm:text-3xl">
            Built for Buyers, Sellers &amp; Real Estate Investors
          </h2>
          <p className="mx-auto mt-3 max-w-2xl text-sm text-slate-600 sm:text-base">
            EstateIQ brings institutional-grade property valuation and verified US
            market data into a clear, effortless home-discovery experience.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {[
            {
              icon: ShieldCheck,
              title: "AI Property Valuation",
              desc: "Estimate home values in supported regional markets using trained scikit-learn models with transparent confidence intervals.",
              href: "/valuation",
              cta: "Try AI Valuation",
            },
            {
              icon: Scale,
              title: "Side-by-Side Comparison",
              desc: "Compare 2 or 3 homes across price, square footage, lot size, construction year, and condition in one clean view.",
              href: "/compare",
              cta: "Compare Homes",
            },
            {
              icon: TrendingUp,
              title: "Market Price Context",
              desc: "Understand local median prices, historical sale trends, and neighborhood benchmarks before making an offer.",
              href: "/about",
              cta: "View Market Insights",
            },
          ].map((card) => (
            <div
              key={card.title}
              className="rounded-2xl border border-slate-200/80 bg-white p-7 shadow-sm transition hover:shadow-md"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-50 text-teal-600">
                <card.icon className="h-5 w-5" />
              </div>
              <h3 className="mt-5 text-lg font-bold text-[#0B192C]">
                {card.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {card.desc}
              </p>
              <Link
                href={card.href}
                className="mt-4 inline-flex items-center gap-1 text-sm font-bold text-teal-600 hover:text-teal-700"
              >
                {card.cta} <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Featured Properties */}
      <section className="bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-2xl font-extrabold tracking-tight text-[#0B192C] sm:text-3xl">
                Featured Dataset Properties
              </h2>
              <p className="mt-1.5 text-sm text-slate-500">
                Historical property records from the USA Real Estate dataset.
              </p>
            </div>
            <Link
              href="/explore"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-sm font-bold text-[#0B192C] transition hover:border-teal-500 hover:text-teal-600"
            >
              Browse All Properties <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {featured.map((prop) => (
              <PropertyCard key={prop.id} property={prop} />
            ))}
          </div>
        </div>
      </section>

      {/* Customer-Friendly Market Insights */}
      {insights && (
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="rounded-3xl bg-[#0B192C] p-8 text-white shadow-xl sm:p-12">
            <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
              <div className="lg:col-span-5">
                <span className="text-xs font-bold uppercase tracking-widest text-teal-400">
                  US Housing Snapshot
                </span>
                <h2 className="mt-2 text-2xl font-extrabold sm:text-3xl">
                  Understand National &amp; Regional Home Values
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-slate-300">
                  Aggregated from{" "}
                  {insights.national_summary.total_records.toLocaleString()}{" "}
                  historical property records across{" "}
                  {insights.national_summary.states_covered} US states and
                  territories.
                </p>
                <div className="mt-6 grid grid-cols-2 gap-4">
                  <div className="rounded-2xl bg-white/10 p-4 backdrop-blur-sm">
                    <div className="text-xs text-slate-300">Median Price</div>
                    <div className="mt-1 text-2xl font-extrabold text-teal-300">
                      {formatUSD(insights.national_summary.median_listing_price)}
                    </div>
                  </div>
                  <div className="rounded-2xl bg-white/10 p-4 backdrop-blur-sm">
                    <div className="text-xs text-slate-300">Average Price</div>
                    <div className="mt-1 text-2xl font-extrabold text-white">
                      {formatUSD(insights.national_summary.avg_listing_price)}
                    </div>
                  </div>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:col-span-7">
                {insights.top_markets.slice(0, 6).map((m) => (
                  <Link
                    key={m.state}
                    href={`/explore?state=${encodeURIComponent(m.state)}`}
                    className="flex items-center justify-between rounded-2xl bg-white/5 p-4 ring-1 ring-white/10 transition hover:bg-white/10"
                  >
                    <div>
                      <div className="font-bold text-white">{m.state}</div>
                      <div className="text-xs text-slate-400">
                        {m.listing_count.toLocaleString()} historical records
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-extrabold text-teal-300">
                        {formatUSD(m.median_price)}
                      </div>
                      <div className="text-[11px] text-slate-400">Median</div>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
