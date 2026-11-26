"use client";

/**
 * Rentillect — Dynamic Jurisdiction Compliance Checklist Tab (Phase 4 / Module 5)
 *
 * Displays the sequential Pakistani legal execution steps auto-seeded for this
 * lease's exact jurisdiction (`punjab`, `sindh`, `islamabad`, `kpk`,
 * `balochistan`, or `cantonment`), surfaces Registration Act Sec. 17 notices
 * for 12+ month leases, and lets either party mark steps complete or upload
 * statutory proof directly into the private vault.
 */

import { useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Circle,
  Clock,
  ExternalLink,
  Loader2,
  Paperclip,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { ApiError, updateComplianceStep } from "@/lib/api";
import { formatLeaseDate, formatStatutoryDeadline } from "@/lib/leaseMeta";
import { createClient } from "@/lib/supabase/client";
import type { ComplianceStep, LeaseDetail } from "@/types";

interface ComplianceChecklistTabProps {
  lease: LeaseDetail;
  onRefresh: () => Promise<void>;
  onBanner: (message: string) => void;
}

export function ComplianceChecklistTab({
  lease,
  onRefresh,
  onBanner,
}: ComplianceChecklistTabProps) {
  const [busyStepId, setBusyStepId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputs = useRef<Record<string, HTMLInputElement | null>>({});

  async function handleToggle(step: ComplianceStep) {
    setBusyStepId(step.id);
    setError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to update compliance steps.");
        return;
      }
      const nextCompleted = !step.is_completed;
      await updateComplianceStep(session.access_token, step.id, {
        is_completed: nextCompleted,
      });
      await onRefresh();
      onBanner(
        nextCompleted
          ? `Marked "${step.title}" complete.`
          : `Marked "${step.title}" pending.`
      );
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not update compliance step."
      );
    } finally {
      setBusyStepId(null);
    }
  }

  async function handleProofUpload(step: ComplianceStep, file: File | null) {
    if (!file) return;
    setBusyStepId(step.id);
    setError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to upload compliance proof.");
        return;
      }
      await updateComplianceStep(session.access_token, step.id, {
        is_completed: true,
        file,
      });
      await onRefresh();
      onBanner(`Uploaded proof and completed "${step.title}".`);
    } catch (err) {
      setError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not upload proof document."
      );
    } finally {
      setBusyStepId(null);
      const input = fileInputs.current[step.id];
      if (input) input.value = "";
    }
  }

  return (
    <div className="space-y-5">
      <JurisdictionSeal jurisdiction={lease.jurisdiction} variant="panel" />

      {lease.requires_sub_registrar && (
        <div className="flex items-start gap-3 rounded-lg border border-[#B45309]/40 bg-[#FFFBEB] p-4">
          <AlertTriangle
            className="h-5 w-5 shrink-0 text-[#B45309] mt-0.5"
            aria-hidden="true"
          />
          <div className="space-y-1 max-w-[74ch]">
            <h2 className="font-heading text-sm font-semibold text-[#78350F]">
              Registration Act, 1908 (Section 17) applies to this{" "}
              {lease.duration_months}-month lease
            </h2>
            <p className="text-xs leading-relaxed text-[#92400E]">
              Because this tenancy is 12 months or longer, compulsory
              registration with the Sub-Registrar is required alongside your
              provincial or cantonment rent filing. Leases shorter than 12
              months remain exempt from Sub-Registrar registration.
            </p>
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-xs text-[#991B1B]"
        >
          {error}
        </div>
      )}

      <section className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
        <div className="border-b border-[#D5DED8] bg-[#F7F8F6] px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-heading text-sm font-semibold text-[#13201B]">
              Statutory execution sequence
            </h2>
            <p className="text-xs text-[#4C5E56]">
              Complete each step in order and attach official receipts or meter
              photos directly into the private vault.
            </p>
          </div>
          <span className="text-xs font-medium tabular-nums text-[#0F3D2E]">
            {lease.compliance_completed} of {lease.compliance_total} completed
          </span>
        </div>

        <ol className="divide-y divide-[#E6ECE8]">
          {lease.compliance_checklist.map((step, index) => {
            const busy = busyStepId === step.id;
            const deadlineLabel = formatStatutoryDeadline(step.deadline_days);
            const isUrgent =
              step.deadline_days != null &&
              step.deadline_days <= 2 &&
              !step.is_completed;
            const isSubRegistrar =
              step.step_key === "sub_registrar_registration";

            return (
              <li
                key={step.id}
                className={`px-5 py-4 flex flex-wrap items-start justify-between gap-4 ${
                  step.is_completed ? "bg-[#F7F8F6]/60" : "bg-white"
                }`}
              >
                <div className="flex items-start gap-3.5 min-w-0 flex-1">
                  {/* Sequential legal step marker */}
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded border text-xs font-semibold tabular-nums mt-0.5 ${
                      step.is_completed
                        ? "border-[#0F3D2E] bg-[#0F3D2E] text-white"
                        : isSubRegistrar || isUrgent
                          ? "border-[#B45309]/45 bg-[#FFFBEB] text-[#92400E]"
                          : "border-[#CBD6CF] bg-[#F7F8F6] text-[#4C5E56]"
                    }`}
                  >
                    {index + 1}
                  </span>

                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <p
                        className={`text-sm font-medium ${
                          step.is_completed
                            ? "text-[#4C5E56] line-through"
                            : "text-[#13201B]"
                        }`}
                      >
                        {step.title}
                      </p>

                      {deadlineLabel && (
                        <span
                          className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${
                            step.is_completed
                              ? "border-[#D5DED8] bg-[#EEF2EF] text-[#4C5E56]"
                              : isUrgent
                                ? "border-[#B45309]/45 bg-[#FFFBEB] text-[#92400E]"
                                : "border-[#0F3D2E]/25 bg-[#EDF4F0] text-[#0F3D2E]"
                          }`}
                        >
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {deadlineLabel}
                          {step.due_date
                            ? ` (by ${formatLeaseDate(step.due_date)})`
                            : ""}
                        </span>
                      )}
                    </div>

                    {step.legal_reference && (
                      <p className="text-xs leading-relaxed text-[#4C5E56] max-w-[72ch]">
                        {step.legal_reference}
                      </p>
                    )}

                    {step.proof_document && (
                      <div className="flex items-center gap-2 pt-0.5">
                        {step.proof_document.signed_url ? (
                          <a
                            href={step.proof_document.signed_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-medium text-[#0F3D2E] hover:underline"
                          >
                            <ExternalLink
                              className="h-3 w-3"
                              aria-hidden="true"
                            />
                            {step.proof_document.title}
                          </a>
                        ) : (
                          <span className="text-xs text-[#4C5E56]">
                            Proof attached: {step.proof_document.title}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <input
                    ref={(el) => {
                      fileInputs.current[step.id] = el;
                    }}
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.webp"
                    className="hidden"
                    onChange={(e) =>
                      void handleProofUpload(step, e.target.files?.[0] ?? null)
                    }
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => fileInputs.current[step.id]?.click()}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD6CF] bg-white px-3 py-1.5 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6] disabled:opacity-60"
                  >
                    <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
                    Attach proof
                  </button>

                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleToggle(step)}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-60 ${
                      step.is_completed
                        ? "border border-[#CBD6CF] bg-white text-[#4C5E56] hover:text-[#13201B]"
                        : "bg-[#0F3D2E] text-white hover:bg-[#1F5C48]"
                    }`}
                  >
                    {busy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : step.is_completed ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#0F3D2E]" />
                    ) : (
                      <Circle className="h-3.5 w-3.5" />
                    )}
                    {step.is_completed ? "Completed" : "Mark complete"}
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}
