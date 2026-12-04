"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Building2, Menu, X, User } from "lucide-react";

const NAV_LINKS = [
  { href: "/", label: "Home" },
  { href: "/explore", label: "Explore Properties" },
  { href: "/valuation", label: "AI Valuation" },
  { href: "/compare", label: "Compare" },
  { href: "/about", label: "About" },
];

export default function Navbar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [userName, setUserName] = useState<string | null>(null);

  useEffect(() => {
    const stored = typeof window !== "undefined" ? localStorage.getItem("estateiq_user") : null;
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        setUserName(parsed.full_name || null);
      } catch {
        setUserName(null);
      }
    }
  }, [pathname]);

  const handleSignOut = () => {
    localStorage.removeItem("estateiq_user");
    setUserName(null);
  };

  return (
    <header className="sticky top-0 z-50 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        {/* Brand Logo */}
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0B192C] text-teal-400 shadow-sm transition group-hover:bg-teal-600 group-hover:text-white">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <span className="text-xl font-extrabold tracking-tight text-[#0B192C]">
              Estate<span className="text-teal-600">IQ</span>
            </span>
          </div>
        </Link>

        {/* Desktop Nav */}
        <nav className="hidden items-center gap-7 md:flex">
          {NAV_LINKS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`text-sm font-semibold transition-colors ${
                  active
                    ? "text-teal-600"
                    : "text-slate-600 hover:text-[#0B192C]"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        {/* Auth Actions */}
        <div className="hidden items-center gap-3 md:flex">
          {userName ? (
            <div className="flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1.5 text-xs font-semibold text-[#0B192C]">
                <User className="h-3.5 w-3.5 text-teal-600" />
                {userName}
              </span>
              <button
                onClick={handleSignOut}
                className="text-xs font-semibold text-slate-500 hover:text-[#0B192C]"
              >
                Sign Out
              </button>
            </div>
          ) : (
            <>
              <Link
                href="/auth?mode=signin"
                className="rounded-xl px-4 py-2 text-sm font-semibold text-[#0B192C] transition hover:bg-slate-100"
              >
                Sign In
              </Link>
              <Link
                href="/auth?mode=signup"
                className="rounded-xl bg-[#0B192C] px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-600"
              >
                Get Started
              </Link>
            </>
          )}
        </div>

        {/* Mobile Menu Toggle */}
        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 md:hidden"
          aria-label="Toggle Menu"
        >
          {mobileOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
        </button>
      </div>

      {/* Mobile Dropdown */}
      {mobileOpen && (
        <div className="border-t border-slate-200 bg-white px-4 py-4 md:hidden">
          <div className="flex flex-col gap-3">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`rounded-lg px-3 py-2 text-sm font-semibold ${
                  pathname === item.href
                    ? "bg-teal-50 text-teal-700"
                    : "text-slate-700 hover:bg-slate-50"
                }`}
              >
                {item.label}
              </Link>
            ))}
            <div className="mt-2 flex gap-2 border-t border-slate-100 pt-3">
              <Link
                href="/auth?mode=signin"
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-xl border border-slate-200 py-2 text-center text-sm font-semibold text-[#0B192C]"
              >
                Sign In
              </Link>
              <Link
                href="/auth?mode=signup"
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-xl bg-[#0B192C] py-2 text-center text-sm font-semibold text-white"
              >
                Get Started
              </Link>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
