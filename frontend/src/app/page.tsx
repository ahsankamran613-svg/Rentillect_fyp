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
  Scale,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";

import { HeroLeaseSpecimen } from "@/components/landing/HeroLeaseSpecimen";
import { PublicHeader } from "@/components/shell/PublicHeader";
import { fetchApiHealth, type HealthStatus } from "@/lib/api";

const LIFECYCLE_STAGES = [
  {
    step: "01",
    title: "Interactive city map & local rent laws",
    detail:
      "Search by Marla/Kanal size, separate electricity and gas meters, and automatic local rent-law matching across 45 Pakistani sectors & Cantt areas.",
    icon: MapPin,
    accentClass: "bg-gradient-to-br from-blue-500 to-indigo-500 text-white",
  },
  {
    step: "02",
    title: "Fast CNIC & tenant verification",
    detail:
      "Clear photo quality checks, automatic CNIC reading, and instant name/CNIC matching so landlords can review applicants with confidence.",
    icon: ShieldCheck,
    accentClass: "bg-gradient-to-br from-emerald-500 to-teal-500 text-white",
  },
  {
    step: "03",
    title: "Kiraya Nama & legal checklist",
    detail:
      "Ready-to-sign rental agreements (default 11 months) with step-by-step stamp paper, witness, police registration, and Rent Controller checklists.",
    icon: FileCheck2,
    accentClass: "bg-gradient-to-br from-slate-700 to-indigo-900 text-white",
  },
  {
    step: "04",
    title: "Smart Lease AI in English & Roman Urdu",
    detail:
      "Your personal details are hidden before AI checks your agreement against local rent laws and answers your questions in English or Roman Urdu.",
    icon: BrainCircuit,
    accentClass: "bg-gradient-to-br from-violet-500 to-fuchsia-500 text-white",
  },
  {
    step: "05",
    title: "Monthly rent receipts & repairs",
    detail:
      "Verify IBFT/Raast rent slips with official Rent Receipt PDFs, log move-in/move-out meter readings, calculate deposit refunds, and book local technicians.",
    icon: Wrench,
    accentClass: "bg-gradient-to-br from-amber-400 to-orange-500 text-white",
  },
  {
    step: "06",
    title: "Direct landlord-tenant chat & PDF proof",
    detail:
      "Keep messages, payment slips, and repair updates in one place — and download a full chat & payment proof PDF anytime if mediation is needed.",
    icon: MessageSquareText,
    accentClass: "bg-gradient-to-br from-sky-500 to-blue-600 text-white",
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

      <main className="flex-1">
        {/* Hero */}
        <section className="hero-travertine-grid border-b border-border">
          <div className="mx-auto grid w-full max-w-6xl gap-12 px-5 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-24">
            <div className="lg:col-span-7 space-y-7">
              <div className="inline-flex items-center gap-2 rounded-full bg-card/80 px-3 py-1 text-xs font-medium text-[var(--navy)] ring-1 ring-indigo-200 backdrop-blur">
                <span className="flex h-4 w-4 items-center justify-center rounded-full bg-brand-gradient">
                  <Scale className="h-2.5 w-2.5 text-white" aria-hidden="true" />
                </span>
                <span>Built for rent laws across all major Pakistani cities &amp; Cantt areas</span>
              </div>

              <h1 className="font-heading text-4xl sm:text-5xl lg:text-[3.5rem] font-semibold leading-[1.05] tracking-tight text-foreground">
                Residential rentals built for{" "}
                <span className="text-brand-gradient">Pakistani law</span> and
                everyday paperwork.
              </h1>

              <p className="text-base sm:text-lg leading-relaxed text-muted-foreground max-w-xl">
                Rentillect brings together property search, fast CNIC verification,
                ready-to-sign 11-month <em>Kiraya Nama</em> agreements, AI rent-law
                checks in English &amp; Roman Urdu, monthly rent receipts, and fair
                security deposit refunds in one place.
              </p>

              <div className="flex flex-wrap items-center gap-3">
                <Link
                  href="/properties"
                  className="group inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-medium text-primary-foreground shadow-sm transition-colors hover:bg-[var(--primary-hover)] shadow-glow"
                >
                  <Building2 className="h-4 w-4" aria-hidden="true" />
                  Browse 50+ listings on map
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>

                <Link
                  href="/login#demo"
                  className="inline-flex items-center gap-2 rounded-xl border border-violet-200 bg-card/90 px-5 py-3 text-sm font-semibold text-violet-800 shadow-xs backdrop-blur transition-colors hover:bg-violet-50"
                >
                  <Sparkles className="h-4 w-4 text-[var(--ai)]" aria-hidden="true" />
                  Try 1-click live demo
                </Link>
              </div>

              <p className="text-sm text-muted-foreground">
                New here?{" "}
                <Link
                  href="/signup"
                  className="font-medium text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
                >
                  Create account
                </Link>
              </p>

              <dl className="grid max-w-xl grid-cols-3 gap-3 pt-2">
                {[
                  { value: "6", label: "Rent-law jurisdictions", tone: "text-primary" },
                  { value: "EN / Urdu", label: "Smart Lease AI", tone: "text-[var(--ai)]" },
                  { value: "11-month", label: "Kiraya Nama ready", tone: "text-[var(--jade)]" },
                ].map((stat) => (
                  <div
                    key={stat.label}
                    className="rounded-xl bg-card/70 px-3.5 py-3 ring-1 ring-border/80 backdrop-blur"
                  >
                    <dt className="text-[11px] text-muted-foreground">{stat.label}</dt>
                    <dd className={`font-heading text-lg font-semibold ${stat.tone}`}>
                      {stat.value}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Right Interactive Kiraya Nama & AI Privacy Specimen */}
            <div className="lg:col-span-5">
              <HeroLeaseSpecimen />
            </div>
          </div>
        </section>

        <div className="mx-auto w-full max-w-6xl px-5 py-20 sm:px-6 space-y-24">
          {/* 6-Stage Rental Lifecycle Grid */}
          <section className="space-y-10">
            <div className="max-w-2xl space-y-3">
              <p className="inline-flex rounded-full bg-[var(--primary-soft)] px-3 py-1 text-xs font-semibold text-primary">How it works</p>
              <h2 className="font-heading text-2xl sm:text-3xl font-semibold text-foreground">
                Complete Pakistani rental lifecycle
              </h2>
              <p className="text-base text-muted-foreground">
                Every module feeds verified data forward—no duplicate forms from
                discovery to move-out settlement.
              </p>
            </div>

            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {LIFECYCLE_STAGES.map((stage) => {
                const Icon = stage.icon;
                return (
                  <div
                    key={stage.step}
                    className="group relative space-y-3 rounded-2xl border border-border bg-card p-6 shadow-xs transition-all hover:-translate-y-1 hover:shadow-[var(--shadow-card-hover)]"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span
                        className={`inline-flex h-11 w-11 items-center justify-center rounded-xl shadow-sm ${stage.accentClass}`}
                      >
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </span>
                      <span className="font-mono text-xs tabular-nums text-muted-foreground/70">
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
          <section className="grid gap-10 lg:grid-cols-12">
            <div className="lg:col-span-5 space-y-4">
              <p className="inline-flex rounded-full bg-[var(--brass-soft)] px-3 py-1 text-xs font-semibold text-[var(--brass-ink)]">Legal coverage</p>
              <h2 className="font-heading text-2xl sm:text-3xl font-semibold text-foreground">
                Automatic local rent-law matching
              </h2>
              <p className="text-base text-muted-foreground">
                Pick your sector or Cantt area and Rentillect automatically
                applies the right local rent law, checklist, and forms—including
                separate Cantonment Board rules.
              </p>
              <Link
                href="/properties"
                className="group inline-flex items-center gap-1 text-sm font-medium text-primary"
              >
                Filter by city or Cantt area
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="lg:col-span-7 rounded-2xl border border-border bg-card shadow-xs divide-y divide-[var(--divider)]">
              {JURISDICTIONS.map((item) => (
                <div
                  key={item.name}
                  className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-4"
                >
                  <div className="flex items-center gap-3">
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                        item.isCantonment
                          ? "bg-[var(--brass-soft)] text-[var(--brass)]"
                          : "bg-[var(--primary-soft)] text-primary"
                      }`}
                      aria-hidden="true"
                    >
                      <Scale className="h-4 w-4" />
                    </span>
                    <div>
                      <p
                        className={`font-heading text-sm font-semibold ${
                          item.isCantonment
                            ? "text-[var(--brass-ink)]"
                            : "text-foreground"
                        }`}
                      >
                        {item.name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {item.statute}
                      </p>
                    </div>
                  </div>
                  <p className="rounded-full bg-muted px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
                    {item.deadline}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* Closing call to action */}
          <section className="relative overflow-hidden rounded-3xl kashi-navy-surface px-6 py-12 text-center text-white sm:px-12">
            <div className="pointer-events-none absolute -left-10 -top-16 h-56 w-56 rounded-full bg-blue-400/25 blur-3xl" aria-hidden="true" />
            <div className="pointer-events-none absolute -bottom-20 -right-10 h-64 w-64 rounded-full bg-fuchsia-400/25 blur-3xl" aria-hidden="true" />
            <div className="relative mx-auto max-w-2xl space-y-5">
              <h2 className="font-heading text-2xl sm:text-3xl font-semibold">
                Residential rentals built for Pakistani law and everyday paperwork.
              </h2>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Link
                  href="/login#demo"
                  className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-semibold text-[var(--navy)] shadow-sm transition-colors hover:bg-indigo-50"
                >
                  <Sparkles className="h-4 w-4 text-[var(--ai)]" aria-hidden="true" />
                  Try 1-click live demo
                </Link>
                <Link
                  href="/properties"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-sm font-semibold text-white backdrop-blur transition-colors hover:bg-white/20"
                >
                  Browse 50+ listings on map
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </section>
        </div>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-6 sm:px-6 text-xs text-muted-foreground">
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
