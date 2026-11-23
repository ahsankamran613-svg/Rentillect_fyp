"use client";

/**
 * Rentillect — Public Entry Page (Phase 1 / Module 1)
 *
 * Introduces Rentillect's Pakistani rental lifecycle platform with direct
 * sign-in/signup entry points and live backend connectivity status.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchApiHealth, type HealthStatus } from "@/lib/api";

const PILLARS = [
  {
    title: "Dual-role Pakistani identity",
    detail:
      "One account for landlords and tenants with NADRA CNIC formatting, permanent address records, and optional IBAN rent payout details.",
  },
  {
    title: "Six legal jurisdictions",
    detail:
      "Automatic legal routing across Islamabad, Punjab, Sindh, Khyber Pakhtunkhwa, Balochistan, and Cantonment Boards.",
  },
  {
    title: "11-month Kiraya Nama compliance",
    detail:
      "Structured checklists, police verification packets, rent receipts, and lease compliance audits built around Pakistani rent statutes.",
  },
];

export default function HomePage() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchApiHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setApiError(err instanceof Error ? err.message : "Backend offline");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-[#13201B] flex flex-col">
      <header className="border-b border-[#D5DED8] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#0F3D2E] text-white font-heading text-sm font-bold">
              R
            </span>
            <span className="font-heading text-lg font-semibold text-[#13201B]">
              Rentillect
            </span>
          </Link>

          <nav className="flex items-center gap-3">
            <Link
              href="/properties"
              className="rounded-md px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#EDF2EE]"
            >
              Browse listings
            </Link>
            <Link
              href="/login"
              className="rounded-md px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#EDF2EE]"
            >
              Sign in
            </Link>
            <Link
              href="/signup"
              className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
            >
              Create account
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-6xl px-6 py-16 lg:py-24 space-y-16">
        <section className="max-w-2xl space-y-6">
          <h1 className="font-heading text-4xl sm:text-5xl font-semibold leading-[1.1] text-[#13201B]">
            Residential rentals built for Pakistani law and everyday paperwork.
          </h1>
          <p className="text-base sm:text-lg leading-relaxed text-[#4C5E56]">
            Rentillect connects landlords and tenants from CNIC verification and
            11-month Kiraya Nama drafting through monthly rent receipts,
            maintenance triage, and security deposit settlement.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              href="/properties"
              className="rounded-md bg-[#0F3D2E] px-5 py-3 text-sm font-medium text-white hover:bg-[#1F5C48]"
            >
              Browse listings on map
            </Link>
            <Link
              href="/signup"
              className="rounded-md border border-[#CBD6CF] bg-white px-5 py-3 text-sm font-medium text-[#13201B] hover:bg-[#EDF2EE]"
            >
              Create account
            </Link>
          </div>
        </section>

        <section className="grid gap-px bg-[#D5DED8] border border-[#D5DED8] rounded-lg overflow-hidden md:grid-cols-3">
          {PILLARS.map((pillar) => (
            <div key={pillar.title} className="bg-white p-6 space-y-2">
              <h2 className="font-heading text-base font-semibold text-[#13201B]">
                {pillar.title}
              </h2>
              <p className="text-sm leading-relaxed text-[#4C5E56]">
                {pillar.detail}
              </p>
            </div>
          ))}
        </section>
      </main>

      <footer className="border-t border-[#D5DED8] bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4 text-xs text-[#4C5E56]">
          <span>Rentillect Pakistan</span>
          <div className="flex items-center gap-2 tabular-nums">
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "ok"
                  ? "bg-[#0F3D2E]"
                  : apiError
                    ? "bg-[#B45309]"
                    : "bg-[#9eb3a8]"
              }`}
            />
            {health ? (
              <span>
                API {health.status}, database {health.db}, {health.cities_count}{" "}
                cities seeded
              </span>
            ) : apiError ? (
              <span>API offline ({apiError})</span>
            ) : (
              <span>Checking API status</span>
            )}
          </div>
        </div>
      </footer>
    </div>
  );
}
