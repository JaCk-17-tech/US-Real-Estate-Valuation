"use client";

import React, { useEffect, useRef, useState } from "react";
import { MapPin, Search, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

export interface LocationSuggestion {
  label: string;
  type: string;
  query: string;
  valuation_supported: boolean;
}

interface Props {
  value: string;
  onChange: (val: string) => void;
  onSelect?: (suggestion: LocationSuggestion) => void;
  placeholder?: string;
  showValuationBadge?: boolean;
  icon?: "pin" | "search";
}

export default function LocationAutocomplete({
  value,
  onChange,
  onSelect,
  placeholder = "Enter city, state, or ZIP code...",
  showValuationBadge = false,
  icon = "pin",
}: Props) {
  const [suggestions, setSuggestions] = useState<LocationSuggestion[]>([]);
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    if (!open) return;
    const timer = setTimeout(() => {
      apiFetch<{ suggestions: LocationSuggestion[] }>(
        `/api/location/autocomplete?q=${encodeURIComponent(value)}&limit=8`
      )
        .then((res) => setSuggestions(res.suggestions))
        .catch(() => setSuggestions([]));
    }, 150);
    return () => clearTimeout(timer);
  }, [value, open]);

  const IconComp = icon === "search" ? Search : MapPin;

  return (
    <div ref={containerRef} className="relative w-full">
      <div className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 transition focus-within:border-teal-600 focus-within:bg-white focus-within:ring-2 focus-within:ring-teal-500/15">
        <IconComp className="h-4 w-4 shrink-0 text-teal-600" />
        <input
          type="text"
          value={value}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
          }}
          placeholder={placeholder}
          className="w-full bg-transparent text-sm font-medium text-[#0B192C] outline-none placeholder:text-slate-400"
        />
      </div>

      {open && suggestions.length > 0 && (
        <div className="absolute left-0 right-0 z-50 mt-2 max-h-72 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xl">
          {suggestions.map((s) => (
            <button
              key={`${s.type}-${s.label}`}
              type="button"
              onClick={() => {
                onChange(s.query);
                setOpen(false);
                if (onSelect) onSelect(s);
              }}
              className="flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-sm transition hover:bg-slate-50"
            >
              <span className="flex items-center gap-2.5 font-medium text-[#0B192C]">
                <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                {s.label}
              </span>
              {showValuationBadge && s.valuation_supported && (
                <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2 py-0.5 text-[11px] font-semibold text-teal-700">
                  <Sparkles className="h-3 w-3" />
                  Supported
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
