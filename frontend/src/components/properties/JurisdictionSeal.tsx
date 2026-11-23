"use client";

/**
 * Rentillect — Legal Jurisdiction Seal (Phase 2 / Module 2)
 *
 * Displays the auto-detected Pakistani statutory regime for a property or
 * selected sector, highlighting Cantonment Board routing in Seal Amber so
 * landlords and tenants immediately see which rent act governs the lease.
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
        className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-medium ${
          isCantt
            ? "border-[#B45309]/35 bg-[#fffbeb] text-[#92400e]"
            : "border-[#0F3D2E]/20 bg-[#edf4f0] text-[#0F3D2E]"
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
          ? "border-[#B45309]/35 bg-[#fffbeb]"
          : "border-[#0F3D2E]/25 bg-[#edf4f0]"
      } ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          className={`flex items-center gap-2 text-sm font-semibold font-heading ${
            isCantt ? "text-[#78350f]" : "text-[#0F3D2E]"
          }`}
        >
          <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{meta.statute}</span>
        </div>
        <span
          className={`rounded px-2 py-0.5 text-xs font-medium ${
            isCantt
              ? "bg-[#fef3c7] text-[#92400e]"
              : "bg-white/80 text-[#0F3D2E]"
          }`}
        >
          {meta.label}
        </span>
      </div>
      <p
        className={`text-xs leading-relaxed max-w-[70ch] ${
          isCantt ? "text-[#92400e]" : "text-[#2c5244]"
        }`}
      >
        {meta.filingHint}
      </p>
    </div>
  );
}
