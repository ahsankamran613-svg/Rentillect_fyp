"use client";

/**
 * Rentillect — Monthly Rent Register & Slip Verification Panel (Phase 6 / Module 7)
 *
 * Renders an architectural 8/4 split accounting register:
 *   - Left (8 cols): Full N-month rent table with tabular PKR amounts, method/ref,
 *     status badges, and direct Statutory Rent Receipt PDF downloads.
 *   - Right (4 cols): Focused Action Inspector where Tenants submit IBFT / Raast /
 *     EasyPaisa / Cheque slips and Landlords inspect slips to approve or reject.
 */

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  FileUp,
  Loader2,
  Receipt,
  XCircle,
} from "lucide-react";

import { formatPKR } from "@/lib/api";
import { formatLeaseDate } from "@/lib/leaseMeta";
import {
  formatRentPeriod,
  PAYMENT_METHOD_META,
  PAYMENT_STATUS_META,
} from "@/lib/phase6Meta";
import type { LeaseDetail, PaymentMethod, RentPayment } from "@/types";

interface RentLedgerPanelProps {
  lease: LeaseDetail;
  payments: RentPayment[];
  isLandlord: boolean;
  onSubmitProof: (
    paymentId: string,
    payload: {
      payment_method: PaymentMethod;
      transaction_ref?: string;
      notes?: string;
      file: File;
    }
  ) => Promise<void>;
  onVerifyPayment: (
    paymentId: string,
    payload: { action: "approve" | "reject"; notes?: string }
  ) => Promise<void>;
}

const PAYMENT_METHODS: PaymentMethod[] = [
  "ibft",
  "raast",
  "easypaisa_jazzcash",
  "crossed_cheque",
  "govt_treasury_direct",
  "cash",
];

export function RentLedgerPanel({
  lease,
  payments,
  isLandlord,
  onSubmitProof,
  onVerifyPayment,
}: RentLedgerPanelProps) {
  const defaultSelected =
    payments.find((p) =>
      isLandlord
        ? p.status === "pending_verification"
        : p.status === "unpaid" || p.status === "overdue"
    ) ??
    payments[0] ??
    null;

  const [selectedId, setSelectedId] = useState<string | null>(
    defaultSelected?.id ?? null
  );
  const [method, setMethod] = useState<PaymentMethod>(
    lease.is_govt_hiring ? "govt_treasury_direct" : "ibft"
  );
  const [transactionRef, setTransactionRef] = useState("");
  const [proofNotes, setProofNotes] = useState("");
  const [slipFile, setSlipFile] = useState<File | null>(null);
  const [verifyNotes, setVerifyNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selected = payments.find((p) => p.id === selectedId) ?? payments[0] ?? null;

  if (payments.length === 0) {
    return (
      <section className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-2.5">
        <div className="flex items-center gap-2 text-primary">
          <Receipt className="h-4 w-4" aria-hidden="true" />
          <h3 className="font-heading text-base font-semibold text-foreground">
            Monthly rent register is not active yet
          </h3>
        </div>
        <p className="text-sm text-muted-foreground max-w-[65ch] leading-relaxed">
          {isLandlord
            ? `Upload the signed E-Stamp lease PDF in the Agreement & Vault tab to automatically generate all ${lease.duration_months} monthly rent entries (${formatPKR(lease.monthly_rent)}/month, due Day ${lease.payment_due_day}).`
            : "Once the landlord uploads the signed E-Stamp lease PDF, your monthly rent schedule will appear here for slip uploads and official receipts."}
        </p>
      </section>
    );
  }

  async function handleTenantSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    if (!slipFile) {
      setError("Attach a payment slip screenshot or PDF before submitting.");
      return;
    }
    const meta = PAYMENT_METHOD_META[method];
    if (meta.requiresRef && !transactionRef.trim()) {
      setError("Enter the transaction or cheque reference number.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmitProof(selected.id, {
        payment_method: method,
        transaction_ref: transactionRef.trim() || undefined,
        notes: proofNotes.trim() || undefined,
        file: slipFile,
      });
      setTransactionRef("");
      setProofNotes("");
      setSlipFile(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not upload payment slip."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleLandlordDecision(action: "approve" | "reject") {
    if (!selected) return;
    if (action === "reject" && !verifyNotes.trim()) {
      setError("Add a short reason before returning a payment slip as unpaid.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onVerifyPayment(selected.id, {
        action,
        notes: verifyNotes.trim() || undefined,
      });
      setVerifyNotes("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update payment status."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-12 items-start">
      {/* Left 8 Columns: Accounting Ledger Table */}
      <section className="lg:col-span-8 min-w-0 rounded-lg border border-border bg-card overflow-hidden">
        <div className="px-4 py-3.5 border-b border-[var(--divider)] flex items-center justify-between gap-3">
          <div>
            <h3 className="font-heading text-sm font-semibold text-foreground">
              Monthly Rent History
            </h3>
            <p className="text-xs text-muted-foreground">
              Due on day {lease.payment_due_day} of each month
            </p>
          </div>
          {lease.landlord?.iban && (
            <div className="text-right hidden sm:block">
              <p className="text-[11px] text-muted-foreground">
                {lease.landlord.bank_name || "Landlord bank account"}
              </p>
              <p className="font-mono text-xs font-medium tabular-nums text-foreground">
                {lease.landlord.iban}
              </p>
            </div>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[var(--divider)] bg-background text-[11px] font-medium text-muted-foreground">
                <th className="py-2.5 pl-4 pr-2">Month</th>
                <th className="py-2.5 px-2">Payment &amp; ref</th>
                <th className="py-2.5 px-2 text-right">Amount</th>
                <th className="py-2.5 px-2">Status</th>
                <th className="py-2.5 pl-2 pr-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--divider)] text-xs">
              {payments.map((row) => {
                const isSelected = selected?.id === row.id;
                const statusMeta =
                  row.is_past_due && row.status === "unpaid"
                    ? PAYMENT_STATUS_META.overdue
                    : PAYMENT_STATUS_META[row.status];
                const methodLabel = row.payment_method
                  ? PAYMENT_METHOD_META[row.payment_method]?.shortLabel
                  : null;

                return (
                  <tr
                    key={row.id}
                    onClick={() => {
                      setSelectedId(row.id);
                      setError(null);
                    }}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? "bg-[var(--primary-soft)]/60" : "hover:bg-background"
                    }`}
                  >
                    <td className="py-2.5 pl-4 pr-2 whitespace-nowrap">
                      <p className="font-medium text-foreground">
                        {formatRentPeriod(row.period_month, row.period_year)}
                      </p>
                      <p className="text-[11px] tabular-nums text-muted-foreground">
                        Due {formatLeaseDate(row.due_date)}
                      </p>
                    </td>
                    <td className="py-2.5 px-2 text-muted-foreground">
                      {methodLabel ? (
                        <div className="space-y-0.5">
                          <span className="font-medium text-foreground">
                            {methodLabel}
                          </span>
                          {row.transaction_ref && (
                            <p className="text-[11px] tabular-nums text-muted-foreground truncate max-w-[115px]">
                              {row.transaction_ref}
                            </p>
                          )}
                        </div>
                      ) : (
                        <span className="text-muted-foreground">Not submitted</span>
                      )}
                    </td>
                    <td className="py-2.5 px-2 text-right font-medium tabular-nums text-foreground whitespace-nowrap">
                      {formatPKR(row.amount)}
                    </td>
                    <td className="py-2.5 px-2 whitespace-nowrap">
                      <span
                        className={`inline-flex rounded-full border px-1.5 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
                      >
                        {statusMeta.label}
                      </span>
                    </td>
                    <td className="py-2.5 pl-2 pr-4 text-right whitespace-nowrap">
                      {row.status === "paid" && row.receipt_pdf_url ? (
                        <a
                          href={row.receipt_pdf_url}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="inline-flex items-center gap-1 rounded border border-transparent bg-[var(--jade-soft)]/60 px-2 py-1 text-[11px] font-medium text-[var(--jade-ink)] hover:bg-[var(--jade-soft)]"
                        >
                          <Download className="h-3 w-3" aria-hidden="true" />
                          Receipt PDF
                        </a>
                      ) : (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedId(row.id);
                            setError(null);
                          }}
                          className="text-[11px] font-medium text-primary hover:underline"
                        >
                          {isLandlord && row.status === "pending_verification"
                            ? "Review slip"
                            : !isLandlord &&
                                (row.status === "unpaid" || row.status === "overdue")
                              ? "Upload slip"
                              : "Inspect"}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Right 4 Columns: Focused Payment Inspector */}
      <aside className="lg:col-span-4 rounded-xl border border-border bg-card shadow-xs p-5 space-y-4">
        {selected ? (
          <>
            <div className="border-b border-[var(--divider)] pb-3 space-y-1">
              <p className="text-xs text-muted-foreground">Selected rental period</p>
              <div className="flex items-baseline justify-between gap-2">
                <h4 className="font-heading text-base font-semibold text-foreground">
                  {formatRentPeriod(selected.period_month, selected.period_year)}
                </h4>
                <span className="font-heading text-sm font-semibold tabular-nums text-primary">
                  {formatPKR(selected.amount)}
                </span>
              </div>
              <p className="text-xs text-muted-foreground">
                Scheduled due date: {formatLeaseDate(selected.due_date)}
              </p>
            </div>

            {error && (
              <div className="flex items-start gap-2 rounded border border-transparent bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive-ink)]">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            {/* Existing Proof Slip Preview (if uploaded) */}
            {selected.proof_slip_url && (
              <div className="rounded-md border border-[var(--divider)] bg-background p-3 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-foreground">
                    Attached transfer slip
                  </span>
                  <a
                    href={selected.proof_slip_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-primary font-medium hover:underline"
                  >
                    Open file
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px] text-muted-foreground">
                  <div>
                    <span className="block text-muted-foreground">Method</span>
                    <span className="font-medium text-foreground">
                      {selected.payment_method
                        ? PAYMENT_METHOD_META[selected.payment_method].label
                        : "Transfer"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-muted-foreground">Reference</span>
                    <span className="font-medium tabular-nums text-foreground">
                      {selected.transaction_ref || "Attached slip"}
                    </span>
                  </div>
                </div>
                {selected.notes && (
                  <p className="text-xs text-muted-foreground border-t border-[var(--divider)] pt-2">
                    Note: {selected.notes}
                  </p>
                )}
              </div>
            )}

            {/* Paid State: Official Receipt Download */}
            {selected.status === "paid" && (
              <div className="rounded-md border border-transparent bg-[var(--jade-soft)] p-4 space-y-3">
                <div className="flex items-start gap-2 text-xs text-[var(--jade-ink)]">
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-[var(--jade)]" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">Payment confirmed</p>
                    <p className="text-muted-foreground">
                      Official rent receipt is saved in your private vault.
                    </p>
                  </div>
                </div>
                {selected.receipt_pdf_url && (
                  <a
                    href={selected.receipt_pdf_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[var(--jade)] px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--jade-ink)]"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Download official rent receipt PDF
                  </a>
                )}
              </div>
            )}

            {/* Tenant Upload Form (Unpaid / Overdue) */}
            {!isLandlord &&
              (selected.status === "unpaid" || selected.status === "overdue") && (
                <form onSubmit={handleTenantSubmit} className="space-y-3">
                  {selected.notes && (
                    <div className="rounded border border-transparent bg-[var(--brass-soft)] p-3 text-xs text-[var(--brass-ink)]">
                      Landlord note: {selected.notes}
                    </div>
                  )}

                  <div className="space-y-1">
                    <label
                      htmlFor="payment-method"
                      className="block text-xs font-medium text-foreground"
                    >
                      Payment channel
                    </label>
                    <select
                      id="payment-method"
                      value={method}
                      onChange={(e) => setMethod(e.target.value as PaymentMethod)}
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                    >
                      {PAYMENT_METHODS.map((m) => (
                        <option key={m} value={m}>
                          {PAYMENT_METHOD_META[m].label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1">
                    <label
                      htmlFor="transaction-ref"
                      className="block text-xs font-medium text-foreground"
                    >
                      Transaction or cheque reference
                    </label>
                    <input
                      id="transaction-ref"
                      type="text"
                      value={transactionRef}
                      onChange={(e) => setTransactionRef(e.target.value)}
                      placeholder={PAYMENT_METHOD_META[method].refPlaceholder}
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                    />
                  </div>

                  <div className="space-y-1">
                    <label
                      htmlFor="payment-slip-file"
                      className="block text-xs font-medium text-foreground"
                    >
                      Transfer slip screenshot or PDF (max 4 MB)
                    </label>
                    <input
                      id="payment-slip-file"
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg,.webp"
                      onChange={(e) => setSlipFile(e.target.files?.[0] ?? null)}
                      className="w-full rounded-md border border-input bg-background px-2.5 py-2 text-xs text-muted-foreground file:mr-2.5 file:rounded file:border-0 file:bg-primary file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-white"
                    />
                  </div>

                  <div className="space-y-1">
                    <label
                      htmlFor="payment-notes"
                      className="block text-xs font-medium text-foreground"
                    >
                      Optional note
                    </label>
                    <input
                      id="payment-notes"
                      type="text"
                      value={proofNotes}
                      onChange={(e) => setProofNotes(e.target.value)}
                      placeholder="e.g. Transferred via Meezan app"
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={busy}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                  >
                    {busy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Upload payment slip
                  </button>
                </form>
              )}

            {/* Tenant Pending Notice */}
            {!isLandlord && selected.status === "pending_verification" && (
              <p className="text-xs text-muted-foreground leading-relaxed">
                Slip sent to landlord for confirmation. Once approved, your
                official rent receipt PDF will appear here automatically.
              </p>
            )}

            {/* Landlord Verification Controls */}
            {isLandlord && selected.status === "pending_verification" && (
              <div className="space-y-3">
                <div className="space-y-1">
                  <label
                    htmlFor="verify-notes"
                    className="block text-xs font-medium text-foreground"
                  >
                    Verification note (required if returning unpaid)
                  </label>
                  <textarea
                    id="verify-notes"
                    rows={2}
                    value={verifyNotes}
                    onChange={(e) => setVerifyNotes(e.target.value)}
                    placeholder="e.g. Credited in bank statement / Slip reference illegible"
                    className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleLandlordDecision("approve")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-md bg-primary px-3 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                  >
                    {busy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Approve &amp; issue receipt
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleLandlordDecision("reject")}
                    className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[var(--destructive)]/35 bg-card px-3 py-2 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)] disabled:opacity-60"
                  >
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Return unpaid
                  </button>
                </div>
              </div>
            )}

            {isLandlord &&
              (selected.status === "unpaid" || selected.status === "overdue") && (
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Waiting for tenant to upload an IBFT, Raast, mobile wallet, or
                  cheque slip for this month.
                </p>
              )}
          </>
        ) : null}
      </aside>
    </div>
  );
}
