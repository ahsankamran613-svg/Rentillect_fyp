"use client";

/**
 * Rentillect — Public Landing Page (Phase 8C / UI Polish)
 *
 * Presents the full Pakistani residential rental lifecycle, 6-jurisdiction
 * legal coverage, live discovery and 1-click demo entry points, and real-time
 * API connectivity telemetry in the Chinar Forest / Margalla Limestone palette.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BrainCircuit,
  Building2,
  FileCheck2,
  MapPin,
  MessageSquareText,
  Receipt,
  Scale,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";

import { PublicHeader } from "@/components/shell/PublicHeader";
import { fetchApiHealth, type HealthStatus } from "@/lib/api";

const LIFECYCLE_STAGES = [
  {
    step: "01",
    title: "Interactive city map & local rent laws",
    detail:
      "Search by Marla/Kanal size, separate electricity and gas meters, and automatic local rent-law matching across 45 Pakistani sectors & Cantt areas.",
    icon: MapPin,
  },
  {
    step: "02",
    title: "Fast CNIC & tenant verification",
    detail:
      "Clear photo quality checks, automatic CNIC reading, and instant name/CNIC matching so landlords can review applicants with confidence.",
    icon: ShieldCheck,
  },
  {
    step: "03",
    title: "Kiraya Nama & legal checklist",
    detail:
      "Ready-to-sign rental agreements (default 11 months) with step-by-step stamp paper, witness, police registration, and Rent Controller checklists.",
    icon: FileCheck2,
  },
  {
    step: "04",
    title: "Smart Lease AI in English & Roman Urdu",
    detail:
      "Your personal details are hidden before AI checks your agreement against local rent laws and answers your questions in English or Roman Urdu.",
    icon: BrainCircuit,
  },
  {
    step: "05",
    title: "Monthly rent receipts & repairs",
    detail:
      "Verify IBFT/Raast rent slips with official Rent Receipt PDFs, log move-in/move-out meter readings, calculate deposit refunds, and book local technicians.",
    icon: Wrench,
  },
  {
    step: "06",
    title: "Direct landlord-tenant chat & PDF proof",
    detail:
      "Keep messages, payment slips, and repair updates in one place — and download a full chat & payment proof PDF anytime if mediation is needed.",
    icon: MessageSquareText,
  },
];

const JURISDICTIONS = [
  {
    name: "Islamabad (ICT)",
    statute: "IRRO 2001 & 2021 Amendment",
    deadline: "30-day Rent Controller filing",
  },
  {
    name: "Punjab",
    statute: "PRPA 2009 & PITRA 2015",
    deadline: "15-day Rent Registrar & Police App",
  },
  {
    name: "Sindh",
    statute: "SRPO 1979 & SITRA 2015",
    deadline: "48-hr TRUST Portal registration",
  },
  {
    name: "Khyber Pakhtunkhwa",
    statute: "KP Security Act 2014 & WP 1959",
    deadline: "24-hr local Police Station submission",
  },
  {
    name: "Balochistan",
    statute: "Balochistan Rent Ordinance 1959",
    deadline: "Stamp execution & Police intimation",
  },
  {
    name: "Cantonment Boards",
    statute: "Cantonments Rent Restriction Act, 1963",
    deadline: "Dedicated Cantt Board statutory routing",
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
      <PublicHeader />

      <main className="flex-1 mx-auto w-full max-w-6xl px-5 py-12 sm:px-6 lg:py-20 space-y-16">
        {/* Hero */}
        <section className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#CBD6CF] bg-white px-3 py-1 text-xs font-medium text-[#0F3D2E]">
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Built for rent laws across all major Pakistani cities &amp; Cantt areas</span>
            </div>

            <h1 className="font-heading text-3xl sm:text-5xl font-semibold leading-[1.08] tracking-tight text-[#13201B]">
              Residential rentals built for Pakistani law and everyday paperwork.
            </h1>

            <p className="text-base sm:text-lg leading-relaxed text-[#4C5E56] max-w-2xl">
              Rentillect brings together property search, fast CNIC verification,
              ready-to-sign 11-month <em>Kiraya Nama</em> agreements, AI rent-law
              checks in English &amp; Roman Urdu, monthly rent receipts, and fair
              security deposit refunds in one place.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/properties"
                className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-5 py-3 text-sm font-medium text-white transition-colors hover:bg-[#1F5C48]"
              >
                <Building2 className="h-4 w-4" aria-hidden="true" />
                Browse 50+ listings on map
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>

              <Link
                href="/login#demo"
                className="inline-flex items-center gap-2 rounded-md border border-[#0F3D2E]/30 bg-[#EDF4F0] px-5 py-3 text-sm font-medium text-[#0F3D2E] transition-colors hover:bg-[#e1ede7]"
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                Try 1-click live demo
              </Link>

              <Link
                href="/signup"
                className="inline-flex items-center rounded-md border border-[#CBD6CF] bg-white px-4 py-3 text-sm font-medium text-[#13201B] transition-colors hover:bg-[#EDF2EE]"
              >
                Create account
              </Link>
            </div>
          </div>

          {/* Right Architectural Ledger Summary Card */}
          <div className="lg:col-span-5">
            <div className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
              <div className="border-b border-[#D5DED8] bg-[#0F3D2E] px-5 py-4 text-white">
                <p className="text-[11px] uppercase tracking-wider text-[#9fc2b3]">
                  End-to-End Tenancy Ledger
                </p>
                <p className="font-heading text-base font-semibold mt-0.5">
                  One account — Landlord &amp; Tenant views
                </p>
              </div>
              <dl className="divide-y divide-[#E6ECE8] text-sm">
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-[#4C5E56]">Cities &amp; sectors covered</dt>
                  <dd className="font-semibold tabular-nums text-[#13201B]">
                    6 cities · 45 areas
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-[#4C5E56]">Rent laws covered</dt>
                  <dd className="font-semibold tabular-nums text-[#13201B]">
                    All major cities &amp; Cantt areas
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-[#4C5E56]">Official rent-law rules</dt>
                  <dd className="font-semibold tabular-nums text-[#13201B]">
                    Backed by 248 Pakistani rules
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-[#4C5E56]">Agreements &amp; forms</dt>
                  <dd className="inline-flex items-center gap-1.5 font-semibold text-[#0F3D2E]">
                    <Receipt className="h-3.5 w-3.5" aria-hidden="true" />
                    7 ready-to-sign templates
                  </dd>
                </div>
              </dl>
              <div className="border-t border-[#D5DED8] bg-[#F7F8F6] px-5 py-3 flex items-center justify-between text-xs">
                <span className="text-[#4C5E56]">Want to explore right away?</span>
                <Link
                  href="/login#demo"
                  className="font-semibold text-[#0F3D2E] hover:underline"
                >
                  Open demo personas →
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 6-Stage Rental Lifecycle Grid */}
        <section className="space-y-5">
          <div className="space-y-1">
            <h2 className="font-heading text-xl sm:text-2xl font-semibold text-[#13201B]">
              Complete Pakistani rental lifecycle
            </h2>
            <p className="text-sm text-[#4C5E56]">
              Every module feeds verified data forward—no duplicate forms from
              discovery to move-out settlement.
            </p>
          </div>

          <div className="grid gap-px bg-[#D5DED8] border border-[#D5DED8] rounded-lg overflow-hidden sm:grid-cols-2 lg:grid-cols-3">
            {LIFECYCLE_STAGES.map((stage) => {
              const Icon = stage.icon;
              return (
                <div key={stage.step} className="bg-white p-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[#EDF4F0] text-[#0F3D2E]">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <span className="text-xs font-semibold tabular-nums text-[#72857D]">
                      {stage.step}
                    </span>
                  </div>
                  <h3 className="font-heading text-base font-semibold text-[#13201B]">
                    {stage.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-[#4C5E56]">
                    {stage.detail}
                  </p>
                </div>
              );
            })}
          </div>
        </section>

        {/* 6 Pakistani Legal Jurisdictions Band */}
        <section className="space-y-5">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="space-y-1">
              <h2 className="font-heading text-xl sm:text-2xl font-semibold text-[#13201B]">
                Automatic local rent-law matching
              </h2>
              <p className="text-sm text-[#4C5E56]">
                Pick your sector or Cantt area and Rentillect automatically
                applies the right local rent law, checklist, and forms—including
                separate Cantonment Board rules.
              </p>
            </div>
            <Link
              href="/properties"
              className="text-xs font-semibold text-[#0F3D2E] hover:underline"
            >
              Filter by city or Cantt area →
            </Link>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {JURISDICTIONS.map((item) => (
              <div
                key={item.name}
                className="rounded-lg border border-[#D5DED8] bg-white p-4 space-y-1.5"
              >
                <p className="font-heading text-sm font-semibold text-[#0F3D2E]">
                  {item.name}
                </p>
                <p className="text-xs font-medium text-[#13201B]">
                  {item.statute}
                </p>
                <p className="text-xs text-[#4C5E56]">{item.deadline}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-[#D5DED8] bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-6 text-xs text-[#4C5E56]">
          <span>Rentillect Pakistan — Residential Rental Management</span>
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
            {health?.status === "ok" ? (
              <span>
                All systems online · {health.cities_count} Pakistani cities
                supported
              </span>
            ) : apiError ? (
              <span>Service temporarily unavailable</span>
            ) : (
              <span>Checking service status</span>
            )}
          </div>
        </div>
      </footer>
    </div>
  );
}
