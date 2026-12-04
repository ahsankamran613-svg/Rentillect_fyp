"use client";

/**
 * Rentillect — Legal Jurisdiction Seal (Civic Navy & Multani Cobalt)
 *
 * Displays the auto-detected Pakistani statutory regime for a property or
 * selected sector: Burnished Brass for Cantonment Boards and Slate-Cobalt
 * for Provincial / ICT regimes, visually separating statutory seals from
 * Verified Jade trust indicators.
 */

import { Scale, ShieldCheck } from "lucide-react";
import { JURISDICTION_META } from "@/lib/propertyMeta";
import type { LegalJurisdiction } from "@/types";

interface JurisdictionSealProps {
  jurisdiction: LegalJurisdiction;
  variant?: "badge" | "panel";
  className?: string;
}

export function JurisdictionSeal({
  jurisdiction,
  variant = "badge",
  className = "",
}: JurisdictionSealProps) {
  const meta = JURISDICTION_META[jurisdiction];
  const isCantt = Boolean(meta.isCantonment);

  if (variant === "badge") {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium ${
          isCantt
            ? "border-[var(--brass)]/35 bg-[var(--brass-soft)] text-[var(--brass-ink)]"
            : "border-primary/25 bg-[var(--primary-soft)] text-primary"
        } ${className}`}
        title={meta.statute}
      >
        <Scale className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span>{meta.shortStatute}</span>
      </span>
    );
  }

  return (
    <div
      className={`rounded-lg border p-4 space-y-1.5 ${
        isCantt
          ? "border-[var(--brass)]/35 bg-[var(--brass-soft)]"
          : "border-primary/25 bg-[var(--primary-soft)]"
      } ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          className={`flex items-center gap-2 text-sm font-semibold font-heading ${
            isCantt ? "text-[var(--brass-ink)]" : "text-[var(--navy)]"
          }`}
        >
          <ShieldCheck
            className={`h-4 w-4 shrink-0 ${
              isCantt ? "text-[var(--brass)]" : "text-primary"
            }`}
            aria-hidden="true"
          />
          <span>{meta.statute}</span>
        </div>
        <span
          className={`rounded-md px-2 py-0.5 text-xs font-medium ${
            isCantt
              ? "bg-[var(--brass)]/15 text-[var(--brass-ink)]"
              : "bg-card/90 text-primary"
          }`}
        >
          {meta.label}
        </span>
      </div>
      <p
        className={`text-xs leading-relaxed max-w-[70ch] ${
          isCantt ? "text-[var(--brass-ink)]" : "text-[var(--navy-muted)]"
        }`}
      >
        {meta.filingHint}
      </p>
    </div>
  );
}
