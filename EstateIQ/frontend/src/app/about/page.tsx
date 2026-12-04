"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { TrendingUp, MapPin, ShieldCheck, ArrowRight } from "lucide-react";
import { apiFetch, formatUSD } from "@/lib/api";

interface MarketInsightsData {
  national_summary: {
    total_records: number;
    states_covered: number;
    median_listing_price: number;
    avg_listing_price: number;
    median_house_size: number;
    note: string;
  };
  top_markets: {
    state: string;
    listing_count: number;
    median_price: number;
    avg_price: number;
    median_ppsf: number | null;
  }[];
  king_county_trend: { period: string; median_price: number; sales: number }[];
  ames_trend: { period: string; median_price: number; sales: number }[];
}

export default function AboutPage() {
  const [insights, setInsights] = useState<MarketInsightsData | null>(null);

  useEffect(() => {
    apiFetch<MarketInsightsData>("/api/market/insights")
      .then((res) => setInsights(res))
      .catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      {/* Intro */}
      <div className="max-w-3xl">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-bold text-teal-700 ring-1 ring-teal-200">
          <TrendingUp className="h-3.5 w-3.5" />
          About EstateIQ &amp; Market Insights
        </span>
        <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-[#0B192C] sm:text-4xl">
          Transparent Property Intelligence for Everyone
        </h1>
        <p className="mt-3 text-base leading-relaxed text-slate-600">
          EstateIQ helps buyers, sellers, and real estate investors understand
          true property values using verified historical US housing datasets and
          region-specific machine learning models.
        </p>
      </div>

      {/* National Market Summary */}
      {insights && (
        <>
          <div className="mt-10 grid gap-5 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Average Historical Listing Price
              </div>
              <div className="mt-2 text-3xl font-extrabold text-[#0B192C]">
                {formatUSD(insights.national_summary.avg_listing_price)}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Across {insights.national_summary.total_records.toLocaleString()} US records
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Median Historical Listing Price
              </div>
              <div className="mt-2 text-3xl font-extrabold text-teal-600">
                {formatUSD(insights.national_summary.median_listing_price)}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Covering {insights.national_summary.states_covered} states &amp; territories
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Median Living Space
              </div>
              <div className="mt-2 text-3xl font-extrabold text-[#0B192C]">
                {insights.national_summary.median_house_size.toLocaleString()} sqft
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Where residential size is reported
              </p>
            </div>
          </div>

          {/* Location-Based Price Information */}
          <section className="mt-12">
            <h2 className="text-2xl font-extrabold text-[#0B192C]">
              Location-Based Price Snapshot
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Click any state to explore historical listings in that market.
            </p>
            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {insights.top_markets.map((m) => (
                <Link
                  key={m.state}
                  href={`/explore?state=${encodeURIComponent(m.state)}`}
                  className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-teal-500 hover:shadow-md"
                >
                  <div className="flex items-center gap-1.5 text-sm font-bold text-[#0B192C]">
                    <MapPin className="h-4 w-4 text-teal-600" />
                    {m.state}
                  </div>
                  <div className="mt-3 text-xl font-extrabold text-teal-600">
                    {formatUSD(m.median_price)}
                  </div>
                  <div className="text-xs text-slate-500">
                    Median • {m.median_ppsf ? `$${m.median_ppsf}/sqft` : "N/A"}
                  </div>
                </Link>
              ))}
            </div>
          </section>

          {/* Historical Market Trends (Simple & Visual) */}
          <section className="mt-12 grid gap-6 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-6">
              <h3 className="text-lg font-bold text-[#0B192C]">
                King County, WA Historical Trend (2014–2015)
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Monthly median completed sale prices from the King County dataset.
              </p>
              <div className="mt-5 flex h-36 items-end gap-1.5">
                {insights.king_county_trend.map((pt) => {
                  const max = Math.max(...insights.king_county_trend.map((x) => x.median_price));
                  const hPct = Math.max(20, Math.round((pt.median_price / max) * 100));
                  return (
                    <div key={pt.period} className="group flex flex-1 flex-col items-center">
                      <div
                        title={`${pt.period}: ${formatUSD(pt.median_price)} (${pt.sales} sales)`}
                        className="w-full rounded-t-md bg-teal-500/80 transition group-hover:bg-[#0B192C]"
                        style={{ height: `${hPct}%` }}
                      />
                    </div>
                  );
                })}
              </div>
              <div className="mt-2 flex justify-between text-[11px] font-medium text-slate-400">
                <span>{insights.king_county_trend[0]?.period}</span>
                <span>{insights.king_county_trend[insights.king_county_trend.length - 1]?.period}</span>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6">
              <h3 className="text-lg font-bold text-[#0B192C]">
                Ames, IA Historical Trend (2006–2010)
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Quarterly median completed sale prices from the Ames Housing dataset.
              </p>
              <div className="mt-5 flex h-36 items-end gap-1.5">
                {insights.ames_trend.map((pt) => {
                  const max = Math.max(...insights.ames_trend.map((x) => x.median_price));
                  const hPct = Math.max(20, Math.round((pt.median_price / max) * 100));
                  return (
                    <div key={pt.period} className="group flex flex-1 flex-col items-center">
                      <div
                        title={`${pt.period}: ${formatUSD(pt.median_price)} (${pt.sales} sales)`}
                        className="w-full rounded-t-md bg-[#0B192C]/80 transition group-hover:bg-teal-600"
                        style={{ height: `${hPct}%` }}
                      />
                    </div>
                  );
                })}
              </div>
              <div className="mt-2 flex justify-between text-[11px] font-medium text-slate-400">
                <span>{insights.ames_trend[0]?.period}</span>
                <span>{insights.ames_trend[insights.ames_trend.length - 1]?.period}</span>
              </div>
            </div>
          </section>
        </>
      )}

      {/* CTA */}
      <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-8">
        <div className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-6 w-6 text-teal-600" />
          <div>
            <h3 className="text-lg font-bold text-[#0B192C]">
              Ready to Estimate a Property&apos;s Value?
            </h3>
            <p className="text-sm text-slate-600">
              Try our regional AI valuation engine for King County, WA or Ames, IA.
            </p>
          </div>
        </div>
        <Link
          href="/valuation"
          className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-5 py-3 text-sm font-bold text-white transition hover:bg-teal-700"
        >
          Launch AI Valuation <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
