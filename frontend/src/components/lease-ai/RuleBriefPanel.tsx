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
      <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-4">
        <div className="space-y-1.5">
          <h3 className="font-heading text-base font-semibold text-[#13201B]">
            Generate 3-pillar rule brief
          </h3>
          <p className="text-sm text-[#4C5E56] max-w-[66ch] leading-relaxed">
            Summarizes your anonymized agreement into plain-English financial
            obligations, tenure and exit terms, and property restrictions under{" "}
            <strong className="font-medium text-[#13201B]">{statuteName}</strong>.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-xs text-[#991B1B]"
          >
            {error}
          </div>
        )}

        <button
          type="button"
          disabled={!hasSourcePdf || loading}
          onClick={() => void onGenerate(false)}
          className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-50"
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
      title: "Financial obligations",
      subtitle: "Rent, security deposit, advance, increments, and utility split",
      icon: Banknote,
      items: summary.financials,
    },
    {
      title: "Tenure and exit terms",
      subtitle: "Lease duration, notice period, renewals, and deposit refund",
      icon: CalendarClock,
      items: summary.tenure_and_exit,
    },
    {
      title: "Restrictions and repairs",
      subtitle: "Occupancy rules, subletting limits, and landlord vs tenant upkeep",
      icon: ShieldAlert,
      items: summary.restrictions_and_repairs,
    },
  ];

  return (
    <div className="space-y-4">
      {error && (
        <div
          role="alert"
          className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-xs text-[#991B1B]"
        >
          {error}
        </div>
      )}

      <section className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D5DED8] bg-[#F7F8F6] px-5 py-3.5">
          <div>
            <h3 className="font-heading text-sm font-semibold text-[#13201B]">
              3-pillar lease rule brief
            </h3>
            <p className="text-xs text-[#4C5E56]">
              Grounded strictly in the anonymized clauses of this agreement.
            </p>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={() => void onGenerate(true)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD6CF] bg-white px-3 py-1.5 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6] disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {loading ? "Refreshing..." : "Refresh brief"}
          </button>
        </div>

        <div className="divide-y divide-[#E6ECE8]">
          {pillars.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <div key={pillar.title} className="p-5 space-y-2.5">
                <div className="flex items-start gap-2.5">
                  <Icon
                    className="h-4 w-4 shrink-0 text-[#0F3D2E] mt-0.5"
                    aria-hidden="true"
                  />
                  <div>
                    <h4 className="font-heading text-sm font-semibold text-[#13201B]">
                      {pillar.title}
                    </h4>
                    <p className="text-xs text-[#4C5E56]">{pillar.subtitle}</p>
                  </div>
                </div>

                <ul className="space-y-1.5 pl-6 list-disc text-xs leading-relaxed text-[#2c3b34] max-w-[66ch]">
                  {pillar.items.map((point, idx) => (
                    <li key={idx}>{point}</li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>

        <div className="border-t border-[#D5DED8] bg-[#EDF4F0]/75 px-5 py-3.5 flex items-start gap-2.5">
          <Scale
            className="h-4 w-4 shrink-0 text-[#0F3D2E] mt-0.5"
            aria-hidden="true"
          />
          <p className="text-xs leading-relaxed text-[#0F3D2E] max-w-[68ch]">
            {summary.jurisdiction_note}
          </p>
        </div>
      </section>
    </div>
  );
}
