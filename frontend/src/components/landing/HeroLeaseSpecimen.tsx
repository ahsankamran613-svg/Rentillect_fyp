"use client";

/**
 * Rentillect — Interactive Landing Hero Kiraya Nama & AI Privacy Specimen
 *
 * Lets first-time visitors, adjudicators, and interviewers experience Rentillect's
 * two signature technical differentiators in the first 3 seconds:
 *   1. Live Jurisdiction Switcher (Islamabad IRRO / Cantonment Act 1963 / Punjab PRPA)
 *   2. Interactive PII Scrubber Toggle showing CNIC, IBAN, and Party Names redacted
 *      before AI compliance analysis.
 */

import { useState } from "react";
import Link from "next/link";
import {
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Eye,
  Lock,
  Scale,
  ShieldCheck,
} from "lucide-react";

type SpecimenJurisdiction = "islamabad" | "cantonment" | "punjab";

interface SpecimenConfig {
  id: SpecimenJurisdiction;
  shortLabel: string;
  deedCode: string;
  propertyLabel: string;
  statute: string;
  deadline: string;
  score: number;
  statusLabel: string;
  isCantonment: boolean;
  isHighRisk: boolean;
  clauseTitle: string;
  rawText: {
    party: string;
    cnic: string;
    iban: string;
    body: string;
  };
  aiFinding: string;
}

const SPECIMENS: readonly SpecimenConfig[] = [
  {
    id: "islamabad",
    shortLabel: "Islamabad (ICT)",
    deedCode: "DEED-ICT-F10",
    propertyLabel: "10 Marla Upper Portion · Sector F-10/3",
    statute: "Islamabad Rent Restriction Ordinance, 2001",
    deadline: "30-day Rent Controller filing",
    score: 92,
    statusLabel: "Compliant",
    isCantonment: false,
    isHighRisk: false,
    clauseTitle: "Clause 3 · Rent & Annual Escalation",
    rawText: {
      party: "Chaudhry Tariq",
      cnic: "61101-4829103-1",
      iban: "PK36MEZN0002140104928172",
      body: "agrees to PKR 115,000/month with a 10% annual renewal cap and 30-day mutual written notice.",
    },
    aiFinding:
      "Compliant with IRRO 2001 Sec. 10(2) — 11-month term avoids Sub-Registrar stamp overhead.",
  },
  {
    id: "cantonment",
    shortLabel: "Cantt Boards",
    deedCode: "DEED-LHR-CANTT",
    propertyLabel: "1 Kanal Upper Portion · DHA Phase 5 Cantt",
    statute: "Cantonments Rent Restriction Act, 1963",
    deadline: "Cantt Board statutory routing",
    score: 52,
    statusLabel: "3 Law Conflicts",
    isCantonment: true,
    isHighRisk: true,
    clauseTitle: "Clause 5 · Utility Cutoff Penalty (Flagged)",
    rawText: {
      party: "Chaudhry Tariq",
      cnic: "61101-4829103-1",
      iban: "PK36MEZN0002140104928172",
      body: "may disconnect LESCO electricity & SNGPL gas if rent is 5 days late and evict within 7 days.",
    },
    aiFinding:
      "Violation: CRRA 1963 Sec. 18 & IDA 2005 prohibit utility disconnections and lockout evictions.",
  },
  {
    id: "punjab",
    shortLabel: "Punjab (Lahore)",
    deedCode: "DEED-LHR-GLB",
    propertyLabel: "10 Marla Upper Portion · Gulberg III",
    statute: "Punjab Rented Premises Act, 2009",
    deadline: "15-day Rent Registrar & Police App",
    score: 88,
    statusLabel: "Compliant",
    isCantonment: false,
    isHighRisk: false,
    clauseTitle: "Clause 4 · Security Deposit & Police Filing",
    rawText: {
      party: "Hamza Qureshi",
      cnic: "35202-6381920-5",
      iban: "PK48HABB0009127900451203",
      body: "holds PKR 220,000 refundable deposit against verified LESCO/SNGPL move-out meter readings.",
    },
    aiFinding:
      "Compliant with PRPA 2009 Sec. 5 & 9 — avoids the 10% Landlord / 5% Tenant tribunal fine.",
  },
] as const;

export function HeroLeaseSpecimen() {
  const [selectedId, setSelectedId] = useState<SpecimenJurisdiction>("islamabad");
  const [piiRedacted, setPiiRedacted] = useState(true);

  const spec =
    SPECIMENS.find((item) => item.id === selectedId) ?? SPECIMENS[0];

  const ringRadius = 18;
  const ringCircumference = 2 * Math.PI * ringRadius;
  const ringOffset = ringCircumference * (1 - spec.score / 100);
  const ringColor = spec.isHighRisk ? "var(--destructive)" : "var(--jade)";

  return (
    <div className="rounded-xl border border-border bg-card shadow-sm overflow-hidden">
      {/* Deep Civic Navy Kashi Header + Live Jurisdiction Switcher */}
      <div className="kashi-navy-surface border-b border-[var(--navy-border)] px-5 py-4 text-white space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="font-mono text-[10px] font-medium uppercase tracking-wider text-[#FDE68A]">
              {spec.deedCode} · Live Kiraya Nama Preview
            </p>
            <p className="font-heading text-sm font-semibold text-white truncate mt-0.5">
              {spec.propertyLabel}
            </p>
          </div>
          <span
            className={`shrink-0 inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-semibold ${
              spec.isCantonment
                ? "border-[#F59E0B]/45 bg-[#B4690E]/25 text-[#FDE68A]"
                : "border-blue-400/35 bg-blue-500/20 text-blue-100"
            }`}
          >
            <Scale className="h-3 w-3" aria-hidden="true" />
            {spec.isCantonment ? "Cantt Board" : "Provincial / ICT"}
          </span>
        </div>

        {/* Interactive Jurisdiction Selector Pills */}
        <div
          className="grid grid-cols-3 gap-1 rounded-lg bg-[var(--navy-subtle)] p-1 border border-[var(--navy-border)]"
          role="tablist"
          aria-label="Preview Pakistani rent law jurisdiction"
        >
          {SPECIMENS.map((item) => {
            const active = item.id === selectedId;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setSelectedId(item.id)}
                className={`rounded-md px-2 py-1 text-[11px] font-medium transition-colors truncate ${
                  active
                    ? item.isCantonment
                      ? "bg-[#FEF7E6] text-[#854D0E] font-semibold shadow-2xs"
                      : "bg-white text-[var(--navy)] font-semibold shadow-2xs"
                    : "text-[#CBD5E1] hover:bg-[var(--navy-muted)] hover:text-white"
                }`}
              >
                {item.shortLabel}
              </button>
            );
          })}
        </div>
      </div>

      {/* Body: Interactive PII Scrubber Preview + AI Compliance Score */}
      <div className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold text-foreground">
            {spec.clauseTitle}
          </span>
          <button
            type="button"
            onClick={() => setPiiRedacted((prev) => !prev)}
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
              piiRedacted
                ? "border-[var(--ai)]/30 bg-[var(--ai-soft)] text-[var(--ai-ink)]"
                : "border-border bg-muted text-foreground hover:bg-background"
            }`}
          >
            {piiRedacted ? (
              <>
                <Lock className="h-3 w-3 text-[var(--ai)]" aria-hidden="true" />
                PII Redacted for AI
              </>
            ) : (
              <>
                <Eye className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
                Original Deed
              </>
            )}
          </button>
        </div>

        {/* Interactive Clause Box */}
        <div className="rounded-lg border border-border bg-background/85 p-3.5 text-xs leading-relaxed text-muted-foreground">
          {piiRedacted ? (
            <p>
              Landlord{" "}
              <span className="mx-0.5 inline-flex items-center gap-1 rounded bg-[var(--navy)] px-1.5 py-0.25 font-mono text-[10px] font-medium text-indigo-100">
                <Lock className="h-2.5 w-2.5 text-emerald-300" aria-hidden="true" />
                LANDLORD_NAME
              </span>{" "}
              (CNIC{" "}
              <span className="mx-0.5 inline-flex items-center gap-1 rounded bg-[var(--navy)] px-1.5 py-0.25 font-mono text-[10px] font-medium text-indigo-100">
                <Lock className="h-2.5 w-2.5 text-emerald-300" aria-hidden="true" />
                CNIC redacted
              </span>
              , IBAN{" "}
              <span className="mx-0.5 inline-flex items-center gap-1 rounded bg-[var(--navy)] px-1.5 py-0.25 font-mono text-[10px] font-medium text-indigo-100">
                <Lock className="h-2.5 w-2.5 text-emerald-300" aria-hidden="true" />
                IBAN redacted
              </span>
              ) {spec.rawText.body}
            </p>
          ) : (
            <p>
              Landlord{" "}
              <strong className="font-semibold text-foreground">
                {spec.rawText.party}
              </strong>{" "}
              (CNIC{" "}
              <span className="font-mono text-[11px] tabular-nums text-foreground">
                {spec.rawText.cnic}
              </span>
              , IBAN{" "}
              <span className="font-mono text-[11px] tabular-nums text-foreground">
                {spec.rawText.iban}
              </span>
              ) {spec.rawText.body}
            </p>
          )}
        </div>

        {/* Live AI Compliance Verdict Strip */}
        <div
          className={`flex items-center gap-3.5 rounded-lg border p-3 ${
            spec.isHighRisk
              ? "border-[var(--destructive)]/30 bg-[var(--destructive-soft)]/70"
              : "border-[var(--jade)]/30 bg-[var(--jade-soft)]/60"
          }`}
        >
          <div className="relative flex h-11 w-11 shrink-0 items-center justify-center">
            <svg className="h-11 w-11 -rotate-90" viewBox="0 0 44 44">
              <circle
                cx="22"
                cy="22"
                r={ringRadius}
                fill="none"
                stroke="var(--divider)"
                strokeWidth="4"
              />
              <circle
                cx="22"
                cy="22"
                r={ringRadius}
                fill="none"
                stroke={ringColor}
                strokeWidth="4"
                strokeLinecap="round"
                strokeDasharray={ringCircumference}
                strokeDashoffset={ringOffset}
                className="transition-[stroke-dashoffset] duration-500 ease-out"
              />
            </svg>
            <span
              className={`absolute font-heading text-xs font-bold tabular-nums ${
                spec.isHighRisk ? "text-[var(--destructive)]" : "text-[var(--jade)]"
              }`}
            >
              {spec.score}
            </span>
          </div>

          <div className="min-w-0 flex-1 space-y-0.5">
            <div className="flex flex-wrap items-center gap-1.5">
              {spec.isHighRisk ? (
                <AlertOctagon
                  className="h-3.5 w-3.5 text-[var(--destructive)] shrink-0"
                  aria-hidden="true"
                />
              ) : (
                <CheckCircle2
                  className="h-3.5 w-3.5 text-[var(--jade)] shrink-0"
                  aria-hidden="true"
                />
              )}
              <span
                className={`text-xs font-semibold ${
                  spec.isHighRisk
                    ? "text-[var(--destructive-ink)]"
                    : "text-[var(--jade-ink)]"
                }`}
              >
                {spec.statusLabel} · {spec.statute}
              </span>
            </div>
            <p className="text-[11px] leading-snug text-muted-foreground">
              {spec.aiFinding}
            </p>
          </div>
        </div>

        {/* Compact Ledger Specs Row */}
        <dl className="grid grid-cols-3 gap-2 border-t border-[var(--divider)] pt-3 text-center">
          <div>
            <dt className="text-[10px] text-muted-foreground">Coverage</dt>
            <dd className="text-xs font-semibold tabular-nums text-foreground">
              6 cities · 45 areas
            </dd>
          </div>
          <div>
            <dt className="text-[10px] text-muted-foreground">Rent Laws</dt>
            <dd className="text-xs font-semibold tabular-nums text-foreground">
              248 sections
            </dd>
          </div>
          <div>
            <dt className="text-[10px] text-muted-foreground">Filing Rule</dt>
            <dd className="text-xs font-semibold text-primary truncate" title={spec.deadline}>
              {spec.deadline.split(" ")[0]} {spec.deadline.split(" ")[1]}
            </dd>
          </div>
        </dl>
      </div>

      {/* Footer CTA */}
      <div className="border-t border-border bg-muted px-5 py-3 flex items-center justify-between text-xs">
        <span className="inline-flex items-center gap-1.5 text-muted-foreground">
          <ShieldCheck className="h-3.5 w-3.5 text-[var(--jade)]" aria-hidden="true" />
          Try this live in Smart Lease AI
        </span>
        <Link
          href="/login#demo"
          className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
        >
          Open 1-click demo
          <ArrowRight className="h-3 w-3" aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
