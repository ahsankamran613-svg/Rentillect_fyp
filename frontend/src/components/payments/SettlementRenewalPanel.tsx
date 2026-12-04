"use client";

/**
 * Rentillect — Security Deposit Reconciliation & Lease Renewal Panel
 * (Phase 6 / Module 7)
 *
 * Signature element of the Rent & Handover tab: a double-ruled institutional
 * Deposit Reconciliation Statement that live-syncs unpaid rent, move-out utility
 * dues, and Module 8 tenant-liable completed repairs, computes clamped Net
 * Refundable PKR, exports a ReportLab Statement PDF, supports Tenant accept or
 * Dispute escalation, and includes a Chained Lease Renewal drawer for Landlords.
 */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Download,
  Loader2,
  Plus,
  RefreshCw,
  Scale,
  Trash2,
} from "lucide-react";

import { formatPKR } from "@/lib/api";
import { formatLeaseDate } from "@/lib/leaseMeta";
import {
  calculateRenewedRent,
  calculateSettlementPreview,
  getNextRenewalStartDate,
  SETTLEMENT_STATUS_META,
} from "@/lib/phase6Meta";
import type {
  LeaseDetail,
  LeaseRenewPayload,
  OtherDeductionItem,
  SettlementPreview,
} from "@/types";

interface SettlementRenewalPanelProps {
  lease: LeaseDetail;
  preview: SettlementPreview;
  isLandlord: boolean;
  onProposeSettlement: (payload: {
    other_deductions: OtherDeductionItem[];
    status: "draft" | "proposed";
  }) => Promise<void>;
  onRespondSettlement: (
    settlementId: string,
    payload: { action: "accept" | "escalate" | "settle"; reason?: string }
  ) => Promise<void>;
  onRenewLease: (payload: LeaseRenewPayload) => Promise<LeaseDetail>;
}

export function SettlementRenewalPanel({
  lease,
  preview,
  isLandlord,
  onProposeSettlement,
  onRespondSettlement,
  onRenewLease,
}: SettlementRenewalPanelProps) {
  const router = useRouter();
  const existing = preview.settlement;

  const [otherItems, setOtherItems] = useState<OtherDeductionItem[]>(
    existing?.other_deductions ?? []
  );
  useEffect(() => {
    setOtherItems(existing?.other_deductions ?? []);
  }, [existing?.id, existing?.updated_at, existing?.other_deductions]);
  const [newReason, setNewReason] = useState("");
  const [newAmount, setNewAmount] = useState("");
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Lease renewal form state (Landlord only)
  const [renewalMonths, setRenewalMonths] = useState(
    String(lease.duration_months || 11)
  );
  const [incrementPct, setIncrementPct] = useState(
    String(lease.annual_increment_pct ?? 10)
  );
  const [renewBusy, setRenewBusy] = useState(false);
  const [renewError, setRenewError] = useState<string | null>(null);

  const liveMath = calculateSettlementPreview({
    heldDeposit: preview.held_deposit,
    unpaidRent: preview.unpaid_rent_deduction,
    utilityDues: preview.utility_dues_deduction,
    maintenanceDeduction: preview.maintenance_deduction,
    otherDeductions: otherItems,
  });

  const isLocked =
    existing?.status === "accepted" || existing?.status === "settled";
  const projectedRent = calculateRenewedRent(
    lease.monthly_rent,
    Number(incrementPct) || 0
  );
  const renewalStartIso = getNextRenewalStartDate(
    lease.start_date,
    lease.end_date
  );

  function addCustomDeduction() {
    const clean = newReason.trim();
    const amt = Number(newAmount);
    if (clean.length < 2 || !Number.isFinite(amt) || amt <= 0) {
      setError("Enter a deduction description and positive PKR amount.");
      return;
    }
    setOtherItems((prev) => [...prev, { reason: clean, amount: Math.round(amt) }]);
    setNewReason("");
    setNewAmount("");
    setError(null);
  }

  async function handlePropose(targetStatus: "draft" | "proposed") {
    setBusy(true);
    setError(null);
    try {
      await onProposeSettlement({
        other_deductions: otherItems,
        status: targetStatus,
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not generate settlement statement."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleRespond(action: "accept" | "escalate" | "settle") {
    if (!existing) return;
    if (action === "escalate" && escalateReason.trim().length < 10) {
      setError(
        "Explain which deduction you are disputing (at least 10 characters)."
      );
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onRespondSettlement(existing.id, {
        action,
        reason: action === "escalate" ? escalateReason.trim() : undefined,
      });
      if (action === "escalate") {
        setEscalateOpen(false);
        setEscalateReason("");
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update settlement."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleRenewSubmit(e: React.FormEvent) {
    e.preventDefault();
    setRenewBusy(true);
    setRenewError(null);
    try {
      const created = await onRenewLease({
        duration_months: Number(renewalMonths) || 11,
        annual_increment_pct: Number(incrementPct) || 0,
      });
      router.push(`/landlord/leases/${created.id}`);
    } catch (err) {
      setRenewError(
        err instanceof Error ? err.message : "Could not create renewal lease."
      );
    } finally {
      setRenewBusy(false);
    }
  }

  const statusMeta = existing ? SETTLEMENT_STATUS_META[existing.status] : null;

  return (
    <div className="grid gap-5 lg:grid-cols-12 items-start">
      {/* Left 7 Columns: Signature Double-Ruled Deposit Reconciliation Statement */}
      <section className="lg:col-span-7 rounded-lg border border-border bg-white overflow-hidden">
        <div className="px-5 py-4 border-b border-[var(--divider)] flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-heading text-base font-semibold text-foreground">
              Security Deposit Refund Summary
            </h3>
            <p className="text-xs text-muted-foreground">
              Updated automatically from rent payments, move-out meters, and
              repairs paid by tenant
            </p>
          </div>
          {statusMeta && (
            <span
              className={`rounded border px-2.5 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
            >
              {statusMeta.label}
            </span>
          )}
        </div>

        <div className="divide-y divide-[var(--divider)] text-xs">
          {/* Credit Line */}
          <div className="px-5 py-3.5 flex items-center justify-between bg-background">
            <div>
              <p className="font-semibold text-foreground">
                Refundable security deposit held
              </p>
              <p className="text-[11px] text-muted-foreground">
                Recorded on lease agreement
              </p>
            </div>
            <span className="font-heading text-base font-semibold tabular-nums text-primary">
              {formatPKR(preview.held_deposit)}
            </span>
          </div>

          {/* Unpaid Rent */}
          <div className="px-5 py-3 flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">Less: Overdue unpaid rent</p>
              <p className="text-[11px] text-muted-foreground">
                {preview.unpaid_periods_count === 0
                  ? "No overdue unpaid rent months"
                  : `${preview.unpaid_periods_count} overdue unpaid month${preview.unpaid_periods_count === 1 ? "" : "s"}`}
              </p>
            </div>
            <span className="font-medium tabular-nums text-foreground">
              - {formatPKR(preview.unpaid_rent_deduction)}
            </span>
          </div>

          {/* Pending Utility Dues */}
          <div className="px-5 py-3 flex items-center justify-between">
            <div>
              <p className="font-medium text-foreground">
                Less: Move-out utility dues
              </p>
              <p className="text-[11px] text-muted-foreground">
                {preview.has_move_out_handover
                  ? "Pulled from move-out meter handover"
                  : "Record a move-out handover if utility bills remain unpaid"}
              </p>
            </div>
            <span className="font-medium tabular-nums text-foreground">
              - {formatPKR(preview.utility_dues_deduction)}
            </span>
          </div>

          {/* Synced Module 8 Tenant-Liable Maintenance */}
          <div className="px-5 py-3 space-y-2">
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-foreground">
                  Less: Repairs paid by tenant
                </p>
                <p className="text-[11px] text-muted-foreground">
                  Added automatically from completed maintenance tickets marked
                  for deposit deduction
                </p>
              </div>
              <span className="font-medium tabular-nums text-foreground">
                - {formatPKR(preview.maintenance_deduction)}
              </span>
            </div>

            {preview.maintenance_items.length > 0 && (
              <ul className="rounded border border-[var(--divider)] bg-background divide-y divide-[var(--divider)]">
                {preview.maintenance_items.map((item) => (
                  <li
                    key={item.ticket_id}
                    className="px-3 py-2 flex items-center justify-between gap-3 text-[11px]"
                  >
                    <span className="text-muted-foreground truncate">
                      {item.description}
                    </span>
                    <span className="font-medium tabular-nums text-foreground shrink-0">
                      {formatPKR(item.actual_cost)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Custom Itemized Deductions */}
          <div className="px-5 py-3 space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="font-medium text-foreground">
                Less: Breakdown of other deductions
              </p>
              <span className="font-medium tabular-nums text-foreground">
                - {formatPKR(liveMath.otherTotal)}
              </span>
            </div>

            {otherItems.length > 0 && (
              <ul className="space-y-1.5">
                {otherItems.map((item, idx) => (
                  <li
                    key={`${item.reason}-${idx}`}
                    className="flex items-center justify-between gap-2 rounded border border-[var(--divider)] bg-background px-3 py-1.5 text-[11px]"
                  >
                    <span className="text-foreground">{item.reason}</span>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="font-medium tabular-nums text-foreground">
                        {formatPKR(item.amount)}
                      </span>
                      {isLandlord && !isLocked && (
                        <button
                          type="button"
                          onClick={() =>
                            setOtherItems((prev) =>
                              prev.filter((_, i) => i !== idx)
                            )
                          }
                          aria-label={`Remove ${item.reason}`}
                          className="text-muted-foreground hover:text-[var(--destructive)]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {isLandlord && !isLocked && (
              <div className="flex flex-wrap sm:flex-nowrap gap-2 pt-1">
                <input
                  type="text"
                  value={newReason}
                  onChange={(e) => setNewReason(e.target.value)}
                  placeholder="Deduction reason (e.g. Missing gate remote)"
                  className="flex-1 min-w-[160px] rounded-md border border-input px-2.5 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
                />
                <input
                  type="number"
                  min="0"
                  step="100"
                  value={newAmount}
                  onChange={(e) => setNewAmount(e.target.value)}
                  placeholder="PKR"
                  className="w-28 rounded-md border border-input px-2.5 py-1.5 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                />
                <button
                  type="button"
                  onClick={addCustomDeduction}
                  className="inline-flex items-center gap-1 rounded-md border border-input bg-white px-3 py-1.5 text-xs font-medium text-foreground hover:border-primary"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add
                </button>
              </div>
            )}
          </div>

          {/* Double-Ruled Net Refundable Total */}
          <div className="px-5 py-4 bg-[var(--primary-soft)]/70 border-t-2 border-primary flex items-center justify-between">
            <div>
              <p className="font-heading text-sm font-semibold text-primary">
                Net refundable to tenant
              </p>
              <p className="text-[11px] text-muted-foreground">
                Total deductions: {formatPKR(liveMath.totalDeductions)}
              </p>
            </div>
            <span className="font-heading text-xl font-bold tabular-nums text-primary">
              {formatPKR(liveMath.netRefundable)}
            </span>
          </div>
        </div>

        {liveMath.shortfall > 0 && (
          <div className="px-5 py-3 border-t border-[var(--brass)]/25 bg-[var(--brass-soft)] flex items-start gap-2 text-xs text-[var(--brass-ink)]">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Deductions exceed the security deposit. Remaining balance:{" "}
              <strong className="tabular-nums">
                {formatPKR(liveMath.shortfall)}
              </strong>
              .
            </span>
          </div>
        )}
      </section>

      {/* Right 5 Columns: Settlement Actions + Chained Lease Renewal */}
      <div className="lg:col-span-5 space-y-5">
        <section className="rounded-lg border border-border bg-white p-5 space-y-4">
          <h4 className="font-heading text-sm font-semibold text-foreground">
            Settlement actions &amp; statement PDF
          </h4>

          {error && (
            <div className="flex items-start gap-2 rounded border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive-ink)]">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {existing?.settlement_pdf_url && (
            <a
              href={existing.settlement_pdf_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-primary/35 bg-[var(--primary-soft)] px-4 py-2 text-xs font-medium text-primary hover:bg-[var(--primary-soft)]"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              Download settlement statement PDF
            </a>
          )}

          {existing?.dispute_id && (
            <div className="rounded-md border border-[var(--brass)]/35 bg-[var(--brass-soft)] p-3 text-xs text-[var(--brass-ink)] flex items-start gap-2">
              <Scale className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>
                Escalated to Platform Mediation (Ref:{" "}
                <strong className="tabular-nums">
                  {existing.dispute_id.slice(0, 8).toUpperCase()}
                </strong>
                ). The Settlement PDF is attached for review.
              </span>
            </div>
          )}

          {/* Landlord Controls */}
          {isLandlord && (!isLocked || existing?.status === "accepted") && (
            <div className="space-y-2.5">
              {!isLocked && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handlePropose("proposed")}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
                >
                  {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  {existing
                    ? "Recompute & update settlement statement"
                    : "Generate & propose settlement statement"}
                </button>
              )}

              {existing &&
                existing.status === "accepted" &&
                !existing.dispute_id && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleRespond("settle")}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-primary bg-white px-4 py-2 text-xs font-medium text-primary hover:bg-[var(--primary-soft)] disabled:opacity-60"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Mark refund settled
                  </button>
                )}
            </div>
          )}

          {/* Tenant Controls */}
          {!isLandlord && existing && existing.status === "proposed" && (
            <div className="space-y-2.5">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleRespond("accept")}
                className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
              >
                {busy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                Accept settlement statement
              </button>

              <button
                type="button"
                disabled={busy}
                onClick={() => setEscalateOpen((v) => !v)}
                className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-[var(--destructive)]/35 bg-white px-4 py-2 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)]"
              >
                <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                Escalate deposit dispute
              </button>

              {escalateOpen && (
                <div className="rounded-md border border-[var(--divider)] bg-background p-3 space-y-2">
                  <textarea
                    rows={3}
                    value={escalateReason}
                    onChange={(e) => setEscalateReason(e.target.value)}
                    placeholder="Specify which deduction is inaccurate so Admin Mediation can review this statement..."
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleRespond("escalate")}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-[var(--destructive)] px-3 py-2 text-xs font-medium text-white hover:bg-[var(--destructive)] disabled:opacity-60"
                  >
                    Submit dispute to Admin Mediation
                  </button>
                </div>
              )}
            </div>
          )}

          {!isLandlord && !existing && (
            <p className="text-xs text-muted-foreground leading-relaxed">
              This deposit refund summary updates automatically as rent
              payments, move-out meter readings, and repairs are recorded. Once
              the landlord sends the final statement, you can accept it or
              request mediation here.
            </p>
          )}
        </section>

        {/* Chained Lease Renewal Section (Landlord only, Active/Expired) */}
        {isLandlord &&
          (lease.status === "active" || lease.status === "expired") && (
            <form
              onSubmit={handleRenewSubmit}
              className="rounded-lg border border-border bg-white p-5 space-y-3.5"
            >
              <div className="flex items-center gap-2">
                <RefreshCw
                  className="h-4 w-4 text-primary"
                  aria-hidden="true"
                />
                <h4 className="font-heading text-sm font-semibold text-foreground">
                  Renew agreement
                </h4>
              </div>
              <p className="text-xs text-muted-foreground leading-relaxed">
                Draft a renewed rental agreement starting on{" "}
                <strong className="font-medium text-foreground">
                  {formatLeaseDate(renewalStartIso)}
                </strong>
                , carrying forward the existing security deposit and creating a
                new legal checklist.
              </p>

              {renewError && (
                <p className="text-xs text-[var(--destructive-ink)]">{renewError}</p>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-foreground">
                    Renewal term (months)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="60"
                    value={renewalMonths}
                    onChange={(e) => setRenewalMonths(e.target.value)}
                    className="w-full rounded-md border border-input px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-foreground">
                    Yearly rent increase (%)
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="50"
                    step="0.5"
                    value={incrementPct}
                    onChange={(e) => setIncrementPct(e.target.value)}
                    className="w-full rounded-md border border-input px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
              </div>

              <div className="rounded-md border border-[var(--divider)] bg-background px-3.5 py-2.5 flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Revised monthly rent</span>
                <span className="font-heading font-semibold tabular-nums text-primary">
                  {formatPKR(projectedRent)} / month
                </span>
              </div>

              <button
                type="submit"
                disabled={renewBusy}
                className="inline-flex w-full items-center justify-center gap-2 rounded-md border border-primary bg-white px-4 py-2 text-xs font-medium text-primary hover:bg-[var(--primary-soft)] disabled:opacity-60"
              >
                {renewBusy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Draft renewal agreement
              </button>
            </form>
          )}
      </div>
    </div>
  );
}
