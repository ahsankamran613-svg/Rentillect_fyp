"use client";

/**
 * Rentillect — Dynamic-Term Draft Lease Sheet (Phase 4 / Module 5)
 *
 * Opened from the Landlord Applicant Registry when accepting an applicant.
 * Lets the landlord confirm flexible lease duration (1–60 months), start date,
 * PKR financial terms, and notice period before generating the pre-filled
 * Lease Agreement PDF and jurisdiction compliance checklist.
 */

import { useEffect, useState } from "react";
import { AlertTriangle, FileText, Loader2, X } from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { ApiError, createLease, formatPKR } from "@/lib/api";
import {
  defaultNoticePeriodDays,
  requiresSubRegistrarRegistration,
} from "@/lib/leaseMeta";
import { createClient } from "@/lib/supabase/client";
import type {
  LeaseDetail,
  LegalJurisdiction,
  TenancyApplication,
} from "@/types";

interface DraftLeaseModalProps {
  application: TenancyApplication | null;
  onClose: () => void;
  onCreated: (lease: LeaseDetail) => void;
}

export function DraftLeaseModal({
  application,
  onClose,
  onCreated,
}: DraftLeaseModalProps) {
  const [durationMonths, setDurationMonths] = useState<number>(11);
  const [startDate, setStartDate] = useState<string>("");
  const [monthlyRent, setMonthlyRent] = useState<string>("");
  const [securityDeposit, setSecurityDeposit] = useState<string>("");
  const [advanceRent, setAdvanceRent] = useState<string>("");
  const [annualIncrement, setAnnualIncrement] = useState<string>("10");
  const [paymentDueDay, setPaymentDueDay] = useState<string>("5");
  const [noticePeriodDays, setNoticePeriodDays] = useState<string>("30");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!application) return;
    const months = Math.max(1, Math.min(60, application.intended_months || 11));
    const rent = application.property?.rent_amount ?? 0;
    setDurationMonths(months);
    setStartDate(application.move_in_date || "");
    setMonthlyRent(rent > 0 ? String(rent) : "");
    setSecurityDeposit(rent > 0 ? String(rent * 2) : "0");
    setAdvanceRent(rent > 0 ? String(rent) : "0");
    setAnnualIncrement("10");
    setPaymentDueDay("5");
    setNoticePeriodDays(String(defaultNoticePeriodDays(months)));
    setError(null);
  }, [application]);

  if (!application) return null;

  const needsSubRegistrar = requiresSubRegistrarRegistration(durationMonths);

  function handleDurationChange(raw: string) {
    const parsed = Number.parseInt(raw, 10);
    if (Number.isNaN(parsed)) {
      setDurationMonths(1);
      return;
    }
    const clamped = Math.max(1, Math.min(60, parsed));
    setDurationMonths(clamped);
    setNoticePeriodDays(String(defaultNoticePeriodDays(clamped)));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!application) return;

    setSubmitting(true);
    setError(null);

    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to draft this lease.");
        return;
      }

      const lease = await createLease(session.access_token, {
        application_id: application.id,
        duration_months: durationMonths,
        start_date: startDate || undefined,
        monthly_rent: Number(monthlyRent) || undefined,
        security_deposit: Number(securityDeposit),
        advance_rent: Number(advanceRent),
        annual_increment_pct: Number(annualIncrement),
        payment_due_day: Number(paymentDueDay),
        notice_period_days: Number(noticePeriodDays),
      });
      onCreated(lease);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not draft lease agreement. Check the lease terms and try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#13201B]/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="draft-lease-title"
    >
      <div className="w-full max-w-xl max-h-[92vh] overflow-y-auto rounded-lg border border-[#D5DED8] bg-white">
        <div className="flex items-start justify-between gap-4 border-b border-[#D5DED8] bg-[#F7F8F6] px-6 py-4">
          <div className="space-y-1">
            <h2
              id="draft-lease-title"
              className="font-heading text-lg font-semibold text-[#13201B]"
            >
              Draft {durationMonths}-month lease agreement
            </h2>
            <p className="text-xs text-[#4C5E56]">
              {application.applicant?.full_name || "Applicant"} —{" "}
              {application.property?.title || "Selected property"}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-[#4C5E56] hover:bg-[#E5EDE8] hover:text-[#13201B]"
            aria-label="Close lease draft dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {application.property?.jurisdiction && (
            <JurisdictionSeal
              jurisdiction={
                application.property.jurisdiction as LegalJurisdiction
              }
              variant="panel"
            />
          )}

          {needsSubRegistrar && (
            <div className="flex items-start gap-2.5 rounded-md border border-[#B45309]/40 bg-[#FFFBEB] p-3.5 text-xs text-[#92400E]">
              <AlertTriangle
                className="h-4 w-4 shrink-0 mt-0.5 text-[#B45309]"
                aria-hidden="true"
              />
              <p className="leading-relaxed">
                Leases of 12 months or longer require Sub-Registrar registration
                under Section 17 of the Registration Act, 1908. A mandatory
                Sub-Registrar step will be added to your compliance checklist.
                Terms under 12 months remain exempt.
              </p>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="lease-duration"
                className="block text-xs font-medium text-[#13201B]"
              >
                Lease duration (1–60 months)
              </label>
              <input
                id="lease-duration"
                type="number"
                min={1}
                max={60}
                required
                value={durationMonths}
                onChange={(e) => handleDurationChange(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-start"
                className="block text-xs font-medium text-[#13201B]"
              >
                Start date
              </label>
              <input
                id="lease-start"
                type="date"
                required
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-rent"
                className="block text-xs font-medium text-[#13201B]"
              >
                Monthly rent (PKR)
              </label>
              <input
                id="lease-rent"
                type="number"
                min={1}
                step="1"
                required
                value={monthlyRent}
                onChange={(e) => setMonthlyRent(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-deposit"
                className="block text-xs font-medium text-[#13201B]"
              >
                Refundable security deposit (PKR)
              </label>
              <input
                id="lease-deposit"
                type="number"
                min={0}
                step="1"
                required
                value={securityDeposit}
                onChange={(e) => setSecurityDeposit(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-advance"
                className="block text-xs font-medium text-[#13201B]"
              >
                Advance rent (PKR)
              </label>
              <input
                id="lease-advance"
                type="number"
                min={0}
                step="1"
                required
                value={advanceRent}
                onChange={(e) => setAdvanceRent(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-increment"
                className="block text-xs font-medium text-[#13201B]"
              >
                Yearly rent increase (%)
              </label>
              <input
                id="lease-increment"
                type="number"
                min={0}
                max={50}
                step="0.5"
                required
                value={annualIncrement}
                onChange={(e) => setAnnualIncrement(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-due-day"
                className="block text-xs font-medium text-[#13201B]"
              >
                Monthly due day (1–28)
              </label>
              <input
                id="lease-due-day"
                type="number"
                min={1}
                max={28}
                required
                value={paymentDueDay}
                onChange={(e) => setPaymentDueDay(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="lease-notice"
                className="block text-xs font-medium text-[#13201B]"
              >
                Notice period (days)
              </label>
              <input
                id="lease-notice"
                type="number"
                min={7}
                max={180}
                required
                value={noticePeriodDays}
                onChange={(e) => setNoticePeriodDays(e.target.value)}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm tabular-nums text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
              />
            </div>
          </div>

          <div className="rounded-md border border-[#D5DED8] bg-[#F7F8F6] px-4 py-3 text-xs text-[#3e5048] space-y-1">
            <p className="font-medium text-[#13201B]">
              What happens when you draft this lease
            </p>
            <p>
              Accepts {application.applicant?.full_name || "this applicant"},
              declines other open applications on this property, fills in both
              witnesses and verified CNIC details into{" "}
              {[8, 11, 18].includes(durationMonths) ? "an" : "a"}{" "}
              {durationMonths}-month Lease PDF (
              {formatPKR(Number(monthlyRent) || 0)} / month), and creates the
              legal checklist automatically.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#991B1B]"
            >
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 border-t border-[#E6ECE8] pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileText className="h-3.5 w-3.5" />
              )}
              {submitting ? "Generating lease draft..." : "Accept and draft lease"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
