"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import {
  MapPin,
  Home,
  Award,
  Sparkles,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  AlertCircle,
} from "lucide-react";
import { apiFetch, formatUSD, ValuationResponse } from "@/lib/api";
import LocationAutocomplete, { LocationSuggestion } from "@/components/LocationAutocomplete";

interface ResolvedLocation {
  supported: boolean;
  display_location: string;
  region: "king_county" | "ames" | "nationwide" | null;
  state?: string | null;
  zipcode: string | null;
  neighborhood: string | null;
  message_title: string | null;
  message_body: string | null;
}

const STEPS = [
  { id: 1, title: "Enter Location", icon: MapPin },
  { id: 2, title: "Property Details", icon: Home },
  { id: 3, title: "Property Quality", icon: Award },
  { id: 4, title: "Valuation Results", icon: Sparkles },
];

function ValuationContent() {
  const searchParams = useSearchParams();
  const prefillZip = searchParams.get("zip") || "";
  const prefillRegion = searchParams.get("region");

  const [step, setStep] = useState(1);
  const [locationInput, setLocationInput] = useState(
    prefillZip || (prefillRegion === "ames" ? "Ames, Iowa" : "")
  );
  const [resolved, setResolved] = useState<ResolvedLocation | null>(null);
  const [resolving, setResolving] = useState(false);

  // Property Details
  const [bedrooms, setBedrooms] = useState(Number(searchParams.get("beds")) || 3);
  const [bathrooms, setBathrooms] = useState(Number(searchParams.get("baths")) || 2);
  const [sqftLiving, setSqftLiving] = useState(Number(searchParams.get("sqft")) || 2050);
  const [sqftLot, setSqftLot] = useState(6500);
  const [sqftBasement, setSqftBasement] = useState(400);
  const [yrBuilt, setYrBuilt] = useState(1995);

  // Property Quality
  const [yrRenovated, setYrRenovated] = useState(0);
  const [condition, setCondition] = useState(3);
  const [grade, setGrade] = useState(8);
  const [overallQual, setOverallQual] = useState(7);
  const [waterfront, setWaterfront] = useState(0);
  const [garageCars, setGarageCars] = useState(2);

  const [result, setResult] = useState<ValuationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const resolveAndAdvance = async (queryOverride?: string) => {
    const q = (queryOverride ?? locationInput).trim();
    if (!q) {
      setResolved({
        supported: false,
        display_location: "",
        region: null,
        zipcode: null,
        neighborhood: null,
        message_title: "Please enter a property location.",
        message_body: "Enter a city, state, address, or ZIP code to continue.",
      });
      return;
    }

    setResolving(true);
    try {
      const res = await apiFetch<ResolvedLocation>("/api/location/resolve", {
        method: "POST",
        body: JSON.stringify({ query: q }),
      });
      setResolved(res);
      if (res.supported) {
        setStep(2);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify location.");
    } finally {
      setResolving(false);
    }
  };

  useEffect(() => {
    if (prefillZip || prefillRegion === "ames") {
      const q = prefillZip || "Ames, Iowa";
      apiFetch<ResolvedLocation>("/api/location/resolve", {
        method: "POST",
        body: JSON.stringify({ query: q }),
      })
        .then((res) => setResolved(res))
        .catch(() => {});
    }
  }, [prefillZip, prefillRegion]);

  const handleSuggestionSelect = (s: LocationSuggestion) => {
    setLocationInput(s.query);
    resolveAndAdvance(s.query);
  };

  const handlePredict = async () => {
    if (!resolved?.supported || !resolved.region) return;
    setLoading(true);
    setError(null);
    try {
      const payload = {
        region: resolved.region,
        state: resolved.state || null,
        zipcode: resolved.zipcode || "98103",
        neighborhood: resolved.neighborhood || "NAmes",
        bedrooms,
        bathrooms,
        sqft_living: sqftLiving,
        sqft_lot: sqftLot,
        sqft_basement: sqftBasement,
        yr_built: yrBuilt,
        yr_renovated: yrRenovated,
        condition: resolved.region === "ames" ? Math.min(9, condition + 2) : condition,
        grade,
        overall_qual: overallQual,
        waterfront,
        garage_cars: garageCars,
      };
      const res = await apiFetch<ValuationResponse>("/api/valuation/predict", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setResult(res);
      setStep(4);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Valuation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3.5 py-1 text-xs font-bold text-teal-700 ring-1 ring-teal-200">
          <Sparkles className="h-3.5 w-3.5" />
          AI Property Valuation
        </span>
        <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-[#0B192C] sm:text-4xl">
          Discover What Your Property Is Worth
        </h1>
        <p className="mx-auto mt-2 max-w-xl text-sm text-slate-600">
          Enter your property location and details for an instant AI-powered
          valuation estimate.
        </p>
      </div>

      {/* Stepper */}
      <div className="mt-10 grid grid-cols-4 gap-2 sm:gap-4">
        {STEPS.map((s) => {
          const Icon = s.icon;
          const active = step === s.id;
          const done = step > s.id;
          const canJump = s.id === 1 || (resolved?.supported && (s.id < 4 || result));
          return (
            <button
              key={s.id}
              type="button"
              onClick={() => (canJump ? setStep(s.id) : null)}
              className={`flex flex-col items-center rounded-2xl border p-3 text-center transition sm:flex-row sm:justify-center sm:gap-2 sm:p-4 ${
                active
                  ? "border-teal-600 bg-teal-50/70 text-[#0B192C] shadow-sm"
                  : done
                  ? "border-slate-200 bg-white text-teal-700"
                  : "border-slate-200/70 bg-white/60 text-slate-400"
              }`}
            >
              {done ? (
                <CheckCircle2 className="h-5 w-5 text-teal-600" />
              ) : (
                <Icon className={`h-5 w-5 ${active ? "text-teal-600" : ""}`} />
              )}
              <span className="mt-1 text-xs font-bold sm:mt-0 sm:text-sm">
                {s.title}
              </span>
            </button>
          );
        })}
      </div>

      {/* Main Card */}
      <motion.div
        key={step}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="mt-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8"
      >
        {step === 1 && (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-extrabold text-[#0B192C]">
                Where is your property located?
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Type an address, city, state, or ZIP code. EstateIQ automatically
                detects your market.
              </p>
            </div>

            <LocationAutocomplete
              value={locationInput}
              onChange={(val) => {
                setLocationInput(val);
                if (resolved) setResolved(null);
              }}
              onSelect={handleSuggestionSelect}
              placeholder="Enter property address, city, state or ZIP code..."
              showValuationBadge
            />

            {resolved && !resolved.supported && (
              <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                <div>
                  <div className="font-bold">{resolved.message_title}</div>
                  <p className="mt-1 text-amber-800">{resolved.message_body}</p>
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <div className="flex flex-wrap gap-2 text-xs text-slate-500">
                <span>Try:</span>
                {["Seattle, Washington", "Austin, Texas", "Miami, Florida"].map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => {
                      setLocationInput(ex);
                      resolveAndAdvance(ex);
                    }}
                    className="rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-[#0B192C] transition hover:bg-teal-50 hover:text-teal-700"
                  >
                    {ex}
                  </button>
                ))}
              </div>

              <button
                type="button"
                disabled={resolving}
                onClick={() => resolveAndAdvance()}
                className="inline-flex items-center gap-2 rounded-xl bg-[#0B192C] px-6 py-3 text-sm font-bold text-white transition hover:bg-teal-600 disabled:opacity-60"
              >
                {resolving ? "Checking Location..." : "Continue"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {step === 2 && resolved?.supported && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-xl font-bold text-[#0B192C]">
                  Property Details
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  Location detected:{" "}
                  <strong className="text-teal-700">
                    {resolved.display_location}
                  </strong>
                </p>
              </div>
              <button
                type="button"
                onClick={() => setStep(1)}
                className="text-xs font-semibold text-teal-600 hover:underline"
              >
                Change location
              </button>
            </div>

            <div className="grid gap-5 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Bedrooms
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={bedrooms}
                  onChange={(e) => setBedrooms(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Bathrooms
                </label>
                <input
                  type="number"
                  min={0.5}
                  max={8}
                  step={0.25}
                  value={bathrooms}
                  onChange={(e) => setBathrooms(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Year Built
                </label>
                <input
                  type="number"
                  min={1880}
                  max={2026}
                  value={yrBuilt}
                  onChange={(e) => setYrBuilt(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Living Area (sqft)
                </label>
                <input
                  type="number"
                  min={400}
                  max={12000}
                  step={50}
                  value={sqftLiving}
                  onChange={(e) => setSqftLiving(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Land / Lot Area (sqft)
                </label>
                <input
                  type="number"
                  min={500}
                  max={200000}
                  step={250}
                  value={sqftLot}
                  onChange={(e) => setSqftLot(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Basement Area (sqft)
                </label>
                <input
                  type="number"
                  min={0}
                  max={5000}
                  step={50}
                  value={sqftBasement}
                  onChange={(e) => setSqftBasement(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
            </div>

            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-600"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="inline-flex items-center gap-2 rounded-xl bg-[#0B192C] px-6 py-3 text-sm font-bold text-white transition hover:bg-teal-600"
              >
                Continue to Quality <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {step === 3 && resolved?.supported && (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-[#0B192C]">
                Property Quality &amp; Condition
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Tell us about the home&apos;s condition, build quality, and updates.
              </p>
            </div>

            <div className="grid gap-6 sm:grid-cols-2">
              {resolved.region === "king_county" ? (
                <>
                  <div>
                    <label className="flex justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                      <span>Building Quality (1–13)</span>
                      <span className="text-teal-600">{grade}</span>
                    </label>
                    <input
                      type="range"
                      min={3}
                      max={13}
                      value={grade}
                      onChange={(e) => setGrade(Number(e.target.value))}
                      className="mt-3 w-full accent-teal-600"
                    />
                  </div>
                  <div>
                    <label className="flex justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                      <span>Overall Condition (1–5)</span>
                      <span className="text-teal-600">{condition}</span>
                    </label>
                    <input
                      type="range"
                      min={1}
                      max={5}
                      value={condition}
                      onChange={(e) => setCondition(Number(e.target.value))}
                      className="mt-3 w-full accent-teal-600"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                      Waterfront Access
                    </label>
                    <select
                      value={waterfront}
                      onChange={(e) => setWaterfront(Number(e.target.value))}
                      className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                    >
                      <option value={0}>No Waterfront</option>
                      <option value={1}>Yes — Waterfront</option>
                    </select>
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label className="flex justify-between text-xs font-bold uppercase tracking-wider text-slate-500">
                      <span>Building Quality (1–10)</span>
                      <span className="text-teal-600">{overallQual}</span>
                    </label>
                    <input
                      type="range"
                      min={1}
                      max={10}
                      value={overallQual}
                      onChange={(e) => setOverallQual(Number(e.target.value))}
                      className="mt-3 w-full accent-teal-600"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                      Garage Capacity (Cars)
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={4}
                      value={garageCars}
                      onChange={(e) => setGarageCars(Number(e.target.value))}
                      className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  Year Renovated (0 if never)
                </label>
                <input
                  type="number"
                  min={0}
                  max={2026}
                  value={yrRenovated}
                  onChange={(e) => setYrRenovated(Number(e.target.value))}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-[#0B192C]"
                />
              </div>
            </div>

            {error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-600"
              >
                <ArrowLeft className="h-4 w-4" /> Back
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={handlePredict}
                className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-7 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-teal-700 disabled:opacity-60"
              >
                <Sparkles className="h-4 w-4" />
                {loading ? "Generating Valuation..." : "Estimate Property Value"}
              </button>
            </div>
          </div>
        )}

        {step === 4 && result && (
          <div className="space-y-6">
            <div className="rounded-3xl bg-[#0B192C] px-6 py-10 text-center text-white sm:px-10 sm:py-12">
              <div className="text-xs font-bold uppercase tracking-widest text-teal-400">
                Estimated Property Value
              </div>
              <div className="mt-3 text-4xl font-extrabold tracking-tight sm:text-6xl">
                {formatUSD(result.estimated_value)}
              </div>
              <p className="mt-3 text-sm text-slate-300">
                Estimated market value of your property in{" "}
                <strong className="text-white">{resolved?.display_location}</strong>.
              </p>

              <div className="mx-auto mt-6 max-w-md rounded-2xl bg-white/10 px-5 py-4 backdrop-blur-sm">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                  Estimated Range
                </div>
                <div className="mt-1 text-lg font-extrabold text-teal-300 sm:text-xl">
                  {formatUSD(result.lower_estimate)} &ndash;{" "}
                  {formatUSD(result.upper_estimate)}
                </div>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-600">
              {result.region_key === "ames" ? (
                <p>
                  This estimate is based on historical{" "}
                  <strong className="text-[#0B192C]">2006&ndash;2010</strong>{" "}
                  completed sales in{" "}
                  <strong className="text-[#0B192C]">Ames, Iowa</strong>, as
                  current local transaction records are not yet available.
                </p>
              ) : (
                <p>
                  This estimate reflects{" "}
                  <strong className="text-[#0B192C]">
                    {resolved?.display_location}
                  </strong>{" "}
                  market data, tailored to your home&apos;s{" "}
                  <strong className="text-[#0B192C]">
                    {sqftLiving.toLocaleString()} sqft
                  </strong>{" "}
                  living space,{" "}
                  <strong className="text-[#0B192C]">
                    {bedrooms} bed / {bathrooms} bath
                  </strong>{" "}
                  layout, year built ({yrBuilt}), and overall condition.
                </p>
              )}

              <p className="mt-3 border-t border-slate-200/80 pt-3 text-xs text-slate-500">
                Estimated property value based on available property and market
                data. Actual selling prices may vary.
              </p>
            </div>

            <div className="flex justify-center pt-1">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="rounded-xl border border-slate-200 bg-white px-6 py-2.5 text-sm font-semibold text-[#0B192C] transition hover:border-teal-500 hover:text-teal-700"
              >
                Value Another Property
              </button>
            </div>
          </div>
        )}
      </motion.div>
    </div>
  );
}

export default function ValuationPage() {
  return (
    <Suspense fallback={<div className="p-12 text-center text-slate-500">Loading AI Valuation...</div>}>
      <ValuationContent />
    </Suspense>
  );
}
