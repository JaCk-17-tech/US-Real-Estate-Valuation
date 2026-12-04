import React from "react";
import Link from "next/link";
import { Building2 } from "lucide-react";

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0B192C] text-teal-400">
                <Building2 className="h-4 w-4" />
              </div>
              <span className="text-lg font-extrabold text-[#0B192C]">
                Estate<span className="text-teal-600">IQ</span>
              </span>
            </div>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-600">
              Discover Properties. Understand Value. Invest Smarter. EstateIQ
              combines verified US residential property datasets with regional
              machine learning valuation models.
            </p>
            <p className="mt-3 text-xs text-slate-400">
              Listings shown are historical dataset records from the USA Real Estate,
              King County, and Ames Housing datasets — not live MLS availability.
            </p>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Platform
            </h4>
            <ul className="mt-3 space-y-2 text-sm font-medium text-slate-600">
              <li><Link href="/explore" className="hover:text-teal-600">Explore Properties</Link></li>
              <li><Link href="/valuation" className="hover:text-teal-600">AI Property Valuation</Link></li>
              <li><Link href="/compare" className="hover:text-teal-600">Compare Homes</Link></li>
              <li><Link href="/about" className="hover:text-teal-600">Market Insights & About</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Regional Models
            </h4>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              <li>King County, WA (21,612 sales)</li>
              <li>Ames, IA (2,930 sales)</li>
              <li>USA Listings (2.22M+ records)</li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-slate-100 pt-6 text-center text-xs text-slate-400">
          © {new Date().getFullYear()} EstateIQ Real Estate Intelligence Platform.
        </div>
      </div>
    </footer>
  );
}
