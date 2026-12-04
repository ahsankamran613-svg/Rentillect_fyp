"use client";

/**
 * Rentillect — Public Landing Page (Civic Navy & Multani Cobalt)
 *
 * Presents the full Pakistani residential rental lifecycle, 6-jurisdiction
 * legal coverage, live discovery and 1-click demo entry points, and real-time
 * API connectivity telemetry in the Civic Navy & Multani Cobalt design system.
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
    accentClass: "bg-[var(--primary-soft)] text-primary",
  },
  {
    step: "02",
    title: "Fast CNIC & tenant verification",
    detail:
      "Clear photo quality checks, automatic CNIC reading, and instant name/CNIC matching so landlords can review applicants with confidence.",
    icon: ShieldCheck,
    accentClass: "bg-[var(--jade-soft)] text-[var(--jade)]",
  },
  {
    step: "03",
    title: "Kiraya Nama & legal checklist",
    detail:
      "Ready-to-sign rental agreements (default 11 months) with step-by-step stamp paper, witness, police registration, and Rent Controller checklists.",
    icon: FileCheck2,
    accentClass: "bg-[var(--navy)]/10 text-[var(--navy)]",
  },
  {
    step: "04",
    title: "Smart Lease AI in English & Roman Urdu",
    detail:
      "Your personal details are hidden before AI checks your agreement against local rent laws and answers your questions in English or Roman Urdu.",
    icon: BrainCircuit,
    accentClass: "bg-[var(--ai-soft)] text-[var(--ai)]",
  },
  {
    step: "05",
    title: "Monthly rent receipts & repairs",
    detail:
      "Verify IBFT/Raast rent slips with official Rent Receipt PDFs, log move-in/move-out meter readings, calculate deposit refunds, and book local technicians.",
    icon: Wrench,
    accentClass: "bg-[var(--brass-soft)] text-[var(--brass)]",
  },
  {
    step: "06",
    title: "Direct landlord-tenant chat & PDF proof",
    detail:
      "Keep messages, payment slips, and repair updates in one place — and download a full chat & payment proof PDF anytime if mediation is needed.",
    icon: MessageSquareText,
    accentClass: "bg-[var(--primary-soft)] text-primary",
  },
];

const JURISDICTIONS = [
  {
    name: "Islamabad (ICT)",
    statute: "IRRO 2001 & 2021 Amendment",
    deadline: "30-day Rent Controller filing",
    isCantonment: false,
  },
  {
    name: "Punjab",
    statute: "PRPA 2009 & PITRA 2015",
    deadline: "15-day Rent Registrar & Police App",
    isCantonment: false,
  },
  {
    name: "Sindh",
    statute: "SRPO 1979 & SITRA 2015",
    deadline: "48-hr TRUST Portal registration",
    isCantonment: false,
  },
  {
    name: "Khyber Pakhtunkhwa",
    statute: "KP Security Act 2014 & WP 1959",
    deadline: "24-hr local Police Station submission",
    isCantonment: false,
  },
  {
    name: "Balochistan",
    statute: "Balochistan Rent Ordinance 1959",
    deadline: "Stamp execution & Police intimation",
    isCantonment: false,
  },
  {
    name: "Cantonment Boards",
    statute: "Cantonments Rent Restriction Act, 1963",
    deadline: "Dedicated Cantt Board statutory routing",
    isCantonment: true,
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
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <PublicHeader />

      <main className="flex-1 mx-auto w-full max-w-6xl px-5 py-12 sm:px-6 lg:py-20 space-y-16">
        {/* Hero */}
        <section className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3.5 py-1 text-xs font-medium text-[var(--navy)] shadow-xs">
              <Scale className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Built for rent laws across all major Pakistani cities &amp; Cantt areas</span>
            </div>

            <h1 className="font-heading text-3xl sm:text-5xl font-semibold leading-[1.08] tracking-tight text-foreground">
              Residential rentals built for Pakistani law and everyday paperwork.
            </h1>

            <p className="text-base sm:text-lg leading-relaxed text-muted-foreground max-w-2xl">
              Rentillect brings together property search, fast CNIC verification,
              ready-to-sign 11-month <em>Kiraya Nama</em> agreements, AI rent-law
              checks in English &amp; Roman Urdu, monthly rent receipts, and fair
              security deposit refunds in one place.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/properties"
                className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-3 text-sm font-medium text-primary-foreground shadow-xs transition-colors hover:bg-[var(--primary-hover)]"
              >
                <Building2 className="h-4 w-4" aria-hidden="true" />
                Browse 50+ listings on map
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>

              <Link
                href="/login#demo"
                className="inline-flex items-center gap-2 rounded-lg border border-[var(--ai)]/30 bg-[var(--ai-soft)] px-5 py-3 text-sm font-medium text-[var(--ai-ink)] transition-colors hover:bg-[var(--ai)]/15"
              >
                <Sparkles className="h-4 w-4 text-[var(--ai)]" aria-hidden="true" />
                Try 1-click live demo
              </Link>

              <Link
                href="/signup"
                className="inline-flex items-center rounded-lg border border-input bg-card px-4 py-3 text-sm font-medium text-foreground shadow-xs transition-colors hover:bg-muted"
              >
                Create account
              </Link>
            </div>
          </div>

          {/* Right Architectural Ledger Summary Card */}
          <div className="lg:col-span-5">
            <div className="rounded-xl border border-border bg-card shadow-sm overflow-hidden">
              <div className="border-b border-[var(--navy-border)] bg-[var(--navy)] px-5 py-4 text-white">
                <p className="text-[11px] font-medium uppercase tracking-wider text-[#FDE68A]">
                  End-to-End Tenancy Ledger
                </p>
                <p className="font-heading text-base font-semibold mt-0.5">
                  One account — Landlord &amp; Tenant views
                </p>
              </div>
              <dl className="divide-y divide-[var(--divider)] text-sm">
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-muted-foreground">Cities &amp; sectors covered</dt>
                  <dd className="font-semibold tabular-nums text-foreground">
                    6 cities · 45 areas
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-muted-foreground">Rent laws covered</dt>
                  <dd className="font-semibold tabular-nums text-foreground">
                    All major cities &amp; Cantt areas
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-muted-foreground">Official rent-law rules</dt>
                  <dd className="font-semibold tabular-nums text-foreground">
                    Backed by 248 Pakistani rules
                  </dd>
                </div>
                <div className="flex items-center justify-between px-5 py-3.5">
                  <dt className="text-muted-foreground">Agreements &amp; forms</dt>
                  <dd className="inline-flex items-center gap-1.5 font-semibold text-primary">
                    <Receipt className="h-3.5 w-3.5" aria-hidden="true" />
                    7 ready-to-sign templates
                  </dd>
                </div>
              </dl>
              <div className="border-t border-border bg-muted px-5 py-3 flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Want to explore right away?</span>
                <Link
                  href="/login#demo"
                  className="font-semibold text-primary hover:underline"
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
            <h2 className="font-heading text-xl sm:text-2xl font-semibold text-foreground">
              Complete Pakistani rental lifecycle
            </h2>
            <p className="text-sm text-muted-foreground">
              Every module feeds verified data forward—no duplicate forms from
              discovery to move-out settlement.
            </p>
          </div>

          <div className="grid gap-px bg-border border border-border rounded-xl overflow-hidden shadow-xs sm:grid-cols-2 lg:grid-cols-3">
            {LIFECYCLE_STAGES.map((stage) => {
              const Icon = stage.icon;
              return (
                <div key={stage.step} className="bg-card p-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span
                      className={`inline-flex h-9 w-9 items-center justify-center rounded-lg ${stage.accentClass}`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <span className="font-mono text-xs font-semibold tabular-nums text-muted-foreground">
                      {stage.step}
                    </span>
                  </div>
                  <h3 className="font-heading text-base font-semibold text-foreground">
                    {stage.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">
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
              <h2 className="font-heading text-xl sm:text-2xl font-semibold text-foreground">
                Automatic local rent-law matching
              </h2>
              <p className="text-sm text-muted-foreground">
                Pick your sector or Cantt area and Rentillect automatically
                applies the right local rent law, checklist, and forms—including
                separate Cantonment Board rules.
              </p>
            </div>
            <Link
              href="/properties"
              className="text-xs font-semibold text-primary hover:underline"
            >
              Filter by city or Cantt area →
            </Link>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {JURISDICTIONS.map((item) => (
              <div
                key={item.name}
                className="rounded-xl border border-border bg-card p-4 shadow-xs space-y-1.5"
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full shrink-0 ${
                      item.isCantonment ? "bg-[var(--brass)]" : "bg-primary"
                    }`}
                    aria-hidden="true"
                  />
                  <p
                    className={`font-heading text-sm font-semibold ${
                      item.isCantonment
                        ? "text-[var(--brass-ink)]"
                        : "text-[var(--navy)]"
                    }`}
                  >
                    {item.name}
                  </p>
                </div>
                <p className="text-xs font-medium text-foreground">
                  {item.statute}
                </p>
                <p className="text-xs text-muted-foreground">{item.deadline}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-card">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-6 text-xs text-muted-foreground">
          <span>Rentillect Pakistan — Residential Rental Management</span>
          <div className="flex items-center gap-2 tabular-nums">
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "ok"
                  ? "bg-[var(--jade)]"
                  : apiError
                    ? "bg-[var(--brass)]"
                    : "bg-input"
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
