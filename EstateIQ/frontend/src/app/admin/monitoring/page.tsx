"use client";

import React, { useEffect, useState } from "react";
import { Shield, Activity, Database, BarChart3 } from "lucide-react";
import { apiFetch, formatUSD } from "@/lib/api";

interface MonitoringPayload {
  model_version: string;
  regions: {
    king_county: RegionMeta;
    ames: RegionMeta;
  };
  nationwide?: {
    best_model_name: string;
    total_clean_sold_records: number;
    date_coverage: string;
    overall_untouched_test: {
      r2: number; mae: number; rmse: number; mdape_pct: number;
      within_5_pct: number; within_10_pct: number; within_15_pct: number;
    };
    wa_2026_hpi_crosscheck?: {
      r2: number; mae: number; rmse: number; mdape_pct: number;
      within_5_pct: number; within_10_pct: number; within_15_pct: number;
    };
    state_coverage_registry: Record<string, {
      state: string;
      tier: string;
      total_sold_records_2021_2022: number;
      test_records: number;
      latest_sold_date: string | null;
      fhfa_hpi_latest: string | null;
      fhfa_factor_2022_to_latest: number | null;
      test_metrics: {
        r2: number; mae: number; rmse: number; mdape_pct: number;
        within_5_pct: number; within_10_pct: number; within_15_pct: number;
      } | null;
    }>;
  };
}

interface RegionMeta {
  region_label: string;
  data_source: string;
  data_coverage: string;
  split_strategy: string;
  train_rows: number;
  val_rows: number;
  test_rows: number;
  best_model_name: string;
  best_metrics: {
    r2: number;
    mae: number;
    rmse: number;
    medae: number;
    mdape_pct: number;
    within_5_pct?: number;
    within_10_pct?: number;
    within_15_pct?: number;
  };
  hybrid_segmented?: {
    by_price: { segment: string; count: number; mae: number; mdape_pct: number; within_10_pct: number }[];
    by_zip: { zipcode: string; count: number; mae: number; mdape_pct: number; within_10_pct: number }[];
  };
}

export default function InternalMonitoringPage() {
  const [data, setData] = useState<MonitoringPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<MonitoringPayload>("/api/admin/monitoring")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load monitoring data."));
  }, []);

  if (error) {
    return <div className="mx-auto max-w-5xl p-10 text-sm text-red-600">{error}</div>;
  }

  if (!data) {
    return <div className="mx-auto max-w-5xl p-10 text-sm text-slate-500">Loading internal model monitoring...</div>;
  }

  const regions = [data.regions.king_county, data.regions.ames];

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-bold text-[#0B192C]">
            <Shield className="h-3.5 w-3.5 text-teal-600" />
            Internal Model Monitoring
          </span>
          <h1 className="mt-2 text-2xl font-extrabold text-[#0B192C] sm:text-3xl">
            Valuation Model Performance &amp; Coverage
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Model Version: <strong>{data.model_version}</strong> • Untouched Chronological Test Metrics
          </p>
        </div>
      </div>

      <div className="mt-8 space-y-10">
        {regions.map((reg) => (
          <section key={reg.region_label} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-xl font-extrabold text-[#0B192C]">{reg.region_label}</h2>
                <p className="mt-1 text-xs text-slate-500">
                  <Database className="mr-1 inline h-3.5 w-3.5 text-teal-600" />
                  {reg.data_source} • Coverage: <strong>{reg.data_coverage}</strong>
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  <Activity className="mr-1 inline h-3.5 w-3.5 text-teal-600" />
                  {reg.split_strategy} (Train: {reg.train_rows.toLocaleString()} | Val: {reg.val_rows.toLocaleString()} | Test: {reg.test_rows.toLocaleString()})
                </p>
              </div>
              <span className="rounded-xl bg-teal-50 px-3 py-1.5 text-xs font-bold text-teal-700">
                {reg.best_model_name}
              </span>
            </div>

            <div className="mt-6 grid gap-4 sm:grid-cols-4 lg:grid-cols-7">
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">R² Score</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{reg.best_metrics.r2.toFixed(4)}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">MAE</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{formatUSD(reg.best_metrics.mae)}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">RMSE</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{formatUSD(reg.best_metrics.rmse)}</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">MdAPE</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{reg.best_metrics.mdape_pct}%</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">Within 5%</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{reg.best_metrics.within_5_pct ?? "—"}%</div>
              </div>
              <div className="rounded-xl bg-teal-50 p-3.5">
                <div className="text-[11px] font-semibold text-teal-700">Within 10%</div>
                <div className="mt-1 text-lg font-extrabold text-teal-700">{reg.best_metrics.within_10_pct ?? "—"}%</div>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5">
                <div className="text-[11px] font-semibold text-slate-400">Within 15%</div>
                <div className="mt-1 text-lg font-extrabold text-[#0B192C]">{reg.best_metrics.within_15_pct ?? "—"}%</div>
              </div>
            </div>

            {reg.hybrid_segmented && (
              <div className="mt-6 grid gap-6 md:grid-cols-2">
                <div>
                  <h3 className="flex items-center gap-1.5 text-sm font-bold text-[#0B192C]">
                    <BarChart3 className="h-4 w-4 text-teal-600" />
                    Performance by Property Price Range
                  </h3>
                  <div className="mt-2 overflow-hidden rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-500">
                        <tr>
                          <th className="px-3 py-2">Price Range</th>
                          <th className="px-3 py-2">Count</th>
                          <th className="px-3 py-2">MAE</th>
                          <th className="px-3 py-2">MdAPE</th>
                          <th className="px-3 py-2">Within 10%</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {reg.hybrid_segmented.by_price.map((row) => (
                          <tr key={row.segment}>
                            <td className="px-3 py-2 font-semibold">{row.segment}</td>
                            <td className="px-3 py-2">{row.count}</td>
                            <td className="px-3 py-2">{formatUSD(row.mae)}</td>
                            <td className="px-3 py-2">{row.mdape_pct}%</td>
                            <td className="px-3 py-2 font-bold text-teal-700">{row.within_10_pct}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div>
                  <h3 className="flex items-center gap-1.5 text-sm font-bold text-[#0B192C]">
                    <BarChart3 className="h-4 w-4 text-teal-600" />
                    Performance by Top ZIP Codes
                  </h3>
                  <div className="mt-2 overflow-hidden rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-500">
                        <tr>
                          <th className="px-3 py-2">ZIP Code</th>
                          <th className="px-3 py-2">Count</th>
                          <th className="px-3 py-2">MAE</th>
                          <th className="px-3 py-2">MdAPE</th>
                          <th className="px-3 py-2">Within 10%</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {reg.hybrid_segmented.by_zip.map((row) => (
                          <tr key={row.zipcode}>
                            <td className="px-3 py-2 font-semibold">{row.zipcode}</td>
                            <td className="px-3 py-2">{row.count}</td>
                            <td className="px-3 py-2">{formatUSD(row.mae)}</td>
                            <td className="px-3 py-2">{row.mdape_pct}%</td>
                            <td className="px-3 py-2 font-bold text-teal-700">{row.within_10_pct}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </section>
        ))}

        {data.nationwide && (
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-extrabold text-[#0B192C]">
              Nationwide Base Model &amp; 50-State Coverage Registry
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {data.nationwide.best_model_name} • {data.nationwide.total_clean_sold_records.toLocaleString()} sold records ({data.nationwide.date_coverage}) • Overall Untouched Test: R² {data.nationwide.overall_untouched_test.r2} | MAE {formatUSD(data.nationwide.overall_untouched_test.mae)} | Within 10%: {data.nationwide.overall_untouched_test.within_10_pct}%
            </p>
            <div className="mt-4 max-h-[520px] overflow-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-50 text-slate-500">
                  <tr>
                    <th className="px-3 py-2">State</th>
                    <th className="px-3 py-2">Coverage Tier</th>
                    <th className="px-3 py-2">Sold Records</th>
                    <th className="px-3 py-2">Latest Sold</th>
                    <th className="px-3 py-2">FHFA HPI</th>
                    <th className="px-3 py-2">R²</th>
                    <th className="px-3 py-2">MAE</th>
                    <th className="px-3 py-2">MdAPE</th>
                    <th className="px-3 py-2">Within 10%</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.values(data.nationwide.state_coverage_registry).map((st) => (
                    <tr key={st.state}>
                      <td className="px-3 py-2 font-semibold">{st.state}</td>
                      <td className="px-3 py-2">
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${st.tier === "tier_2_hpi_indexed" ? "bg-teal-50 text-teal-700" : "bg-amber-50 text-amber-700"}`}>
                          {st.tier === "tier_2_hpi_indexed" ? "Tier 2 (HPI-Indexed)" : "Tier 3 (Insufficient)"}
                        </span>
                      </td>
                      <td className="px-3 py-2">{st.total_sold_records_2021_2022.toLocaleString()}</td>
                      <td className="px-3 py-2">{st.latest_sold_date || "—"}</td>
                      <td className="px-3 py-2">{st.fhfa_factor_2022_to_latest ? `${st.fhfa_factor_2022_to_latest}x (${st.fhfa_hpi_latest})` : "—"}</td>
                      <td className="px-3 py-2">{st.test_metrics ? st.test_metrics.r2.toFixed(3) : "—"}</td>
                      <td className="px-3 py-2">{st.test_metrics ? formatUSD(st.test_metrics.mae) : "—"}</td>
                      <td className="px-3 py-2">{st.test_metrics ? `${st.test_metrics.mdape_pct}%` : "—"}</td>
                      <td className="px-3 py-2 font-bold text-teal-700">{st.test_metrics ? `${st.test_metrics.within_10_pct}%` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
