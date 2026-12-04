"use client";

/**
 * Rentillect — 3-Pillar Pakistani Rule Brief Panel (Phase 5C / Module 6)
 *
 * Translates dense tenancy clauses into three plain-language pillars
 * (`Financials`, `Tenure & exit`, `Restrictions & repairs`) paired with the
 * governing Pakistani statute note.
 */

import {
  Banknote,
  CalendarClock,
  Loader2,
  RefreshCw,
  Scale,
  ShieldAlert,
} from "lucide-react";

import type { LeaseSummaryResponse } from "@/types";

interface RuleBriefPanelProps {
  summaryResponse: LeaseSummaryResponse | null;
  statuteName: string;
  hasSourcePdf: boolean;
  loading: boolean;
  error: string | null;
  onGenerate: (forceRefresh: boolean) => Promise<void>;
}

export function RuleBriefPanel({
  summaryResponse,
  statuteName,
  hasSourcePdf,
  loading,
  error,
  onGenerate,
}: RuleBriefPanelProps) {
  if (!summaryResponse) {
    return (
      <section className="rounded-xl border border-border bg-white p-6 shadow-[var(--shadow-card)] space-y-5">
        <div className="flex items-start gap-3.5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--ai)]/25 bg-[var(--ai-soft)] text-[var(--ai)]">
            <Scale className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h3 className="font-heading text-base font-semibold text-foreground">
              3-pillar agreement summary
            </h3>
            <p className="text-sm text-muted-foreground max-w-[62ch] leading-relaxed">
              Distills dense legal clauses into plain-language terms covering rent
              &amp; bills, tenure &amp; exit, and house rules under{" "}
              <strong className="font-medium text-foreground">{statuteName}</strong>.
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
          >
            {error}
          </div>
        )}

        <button
          type="button"
          disabled={!hasSourcePdf || loading}
          onClick={() => void onGenerate(false)}
          className="inline-flex items-center gap-2 rounded-md bg-[var(--ai)] px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-[var(--ai-ink)] disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Scale className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {loading ? "Drafting rule brief..." : "Generate 3-pillar brief"}
        </button>
      </section>
    );
  }

  const { summary } = summaryResponse;

  const pillars = [
    {
      title: "Rent, Deposit & Bills",
      subtitle: "Monthly rent, security deposit, yearly increase, and utilities",
      icon: Banknote,
      items: summary.financials,
    },
    {
      title: "Duration & Moving Out",
      subtitle: "Lease length, notice period, renewals, and deposit refund",
      icon: CalendarClock,
      items: summary.tenure_and_exit,
    },
    {
      title: "House Rules & Repairs",
      subtitle: "Property use, subletting limits, and landlord vs tenant repairs",
      icon: ShieldAlert,
      items: summary.restrictions_and_repairs,
    },
  ];

  return (
    <div className="space-y-4">
      {error && (
        <div
          role="alert"
          className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      <section className="rounded-xl border border-border bg-white shadow-[var(--shadow-card)] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-background px-5 py-3.5">
          <div>
            <h3 className="font-heading text-sm font-semibold text-foreground">
              Quick Agreement Summary
            </h3>
            <p className="text-xs text-muted-foreground">
              Key terms from your agreement in plain English.
            </p>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={() => void onGenerate(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-input bg-white px-3 py-1.5 text-xs font-medium text-foreground hover:bg-background disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {loading ? "Refreshing..." : "Refresh brief"}
          </button>
        </div>

        <div className="divide-y divide-[var(--divider)]">
          {pillars.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <div key={pillar.title} className="p-5 space-y-3">
                <div className="flex items-start gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[var(--ai)]/20 bg-[var(--ai-soft)] text-[var(--ai)]">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <h4 className="font-heading text-sm font-semibold text-foreground">
                      {pillar.title}
                    </h4>
                    <p className="text-xs text-muted-foreground">{pillar.subtitle}</p>
                  </div>
                </div>

                <ul className="space-y-2 pl-11 text-xs leading-relaxed text-foreground/90 max-w-[66ch]">
                  {pillar.items.map((point, idx) => (
                    <li key={idx} className="relative pl-3.5">
                      <span
                        className="absolute left-0 top-[7px] h-1.5 w-1.5 rounded-full bg-[var(--ai)]/70"
                        aria-hidden="true"
                      />
                      {point}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>

        <div className="border-t border-border bg-[var(--ai-soft)]/70 px-5 py-3.5 flex items-start gap-2.5">
          <Scale
            className="h-4 w-4 shrink-0 text-[var(--ai)] mt-0.5"
            aria-hidden="true"
          />
          <p className="text-xs leading-relaxed text-[var(--ai-ink)] max-w-[68ch]">
            {summary.jurisdiction_note}
          </p>
        </div>
      </section>
    </div>
  );
}
