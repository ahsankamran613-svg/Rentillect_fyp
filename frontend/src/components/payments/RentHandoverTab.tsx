"use client";

/**
 * Rentillect — Rent & Handover Unified Workspace Tab (Phase 6 / Module 7)
 *
 * Replaces the Phase 6 placeholder in `LeaseWorkspace`. Surfaces a single-line
 * Tenancy Balance Strip above a 3-view accounting ribbon:
 *   1. Rent ledger (monthly register, IBFT/Raast slips, Official Rent Receipts)
 *   2. Utility handovers (Move-In / Move-Out meter readings & confirmation)
 *   3. Settlement & renewal (Deposit Reconciliation Statement & Chained Renewal)
 */

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Gauge,
  Loader2,
  Receipt,
  Scale,
} from "lucide-react";

import {
  ApiError,
  confirmLeaseHandover,
  fetchLeaseHandovers,
  fetchLeasePayments,
  fetchSecuritySettlement,
  formatPKR,
  proposeSecuritySettlement,
  recordLeaseHandover,
  renewLeaseAgreement,
  respondSecuritySettlement,
  submitRentPaymentProof,
  verifyRentPayment,
} from "@/lib/api";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import type {
  HandoverType,
  LeaseDetail,
  LeaseRenewPayload,
  OtherDeductionItem,
  PaymentMethod,
} from "@/types";
import { RentLedgerPanel } from "./RentLedgerPanel";
import { SettlementRenewalPanel } from "./SettlementRenewalPanel";
import { UtilityHandoverPanel } from "./UtilityHandoverPanel";

type SubView = "ledger" | "handovers" | "settlement";

interface RentHandoverTabProps {
  lease: LeaseDetail;
  currentUserId: string;
  isLandlord: boolean;
  onRefreshLease: () => Promise<void>;
  onBanner: (message: string) => void;
}

export function RentHandoverTab({
  lease,
  currentUserId,
  isLandlord,
  onRefreshLease,
  onBanner,
}: RentHandoverTabProps) {
  const queryClient = useQueryClient();
  const [subView, setSubView] = useState<SubView>("ledger");

  const getToken = useCallback(
    () =>
      getRequiredAccessToken(
        "Session expired. Sign in again to manage rent records."
      ),
    []
  );

  const {
    data: bundle,
    isLoading: loading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.leaseRentBundle(lease.id),
    queryFn: async () => {
      const token = await getToken();
      const [ledger, handovers, settlement] = await Promise.all([
        fetchLeasePayments(token, lease.id),
        fetchLeaseHandovers(token, lease.id),
        fetchSecuritySettlement(token, lease.id),
      ]);
      return { ledger, handovers, settlement };
    },
  });

  const ledger = bundle?.ledger ?? null;
  const handovers = bundle?.handovers ?? null;
  const settlement = bundle?.settlement ?? null;
  const loadError =
    queryError instanceof ApiError || queryError instanceof Error
      ? queryError.message
      : null;

  const loadAll = useCallback(async () => {
    await refetch();
    void queryClient.invalidateQueries({
      queryKey: queryKeys.landlordPendingActions,
    });
  }, [queryClient, refetch]);

  async function handleSubmitProof(
    paymentId: string,
    payload: {
      payment_method: PaymentMethod;
      transaction_ref?: string;
      notes?: string;
      file: File;
    }
  ) {
    const token = await getToken();
    await submitRentPaymentProof(token, paymentId, payload);
    await loadAll();
    onBanner("Payment slip uploaded and sent to the landlord for verification.");
  }

  async function handleVerifyPayment(
    paymentId: string,
    payload: { action: "approve" | "reject"; notes?: string }
  ) {
    const token = await getToken();
    await verifyRentPayment(token, paymentId, payload);
    await Promise.all([loadAll(), onRefreshLease()]);
    onBanner(
      payload.action === "approve"
        ? "Payment confirmed and Official Rent Receipt PDF saved to your private vault."
        : "Payment slip returned as unpaid with your note."
    );
  }

  async function handleRecordHandover(payload: {
    handover_type: HandoverType;
    electricity_meter_reading?: number | null;
    gas_meter_reading?: number | null;
    pending_utility_dues?: number;
    property_condition_notes?: string;
    electricity_photo?: File | null;
    gas_photo?: File | null;
  }) {
    const token = await getToken();
    await recordLeaseHandover(token, lease.id, payload);
    await Promise.all([loadAll(), onRefreshLease()]);
    onBanner(
      `${payload.handover_type === "move_in" ? "Move-in" : "Move-out"} meter readings saved and sent for confirmation.`
    );
  }

  async function handleConfirmHandover(handoverId: string) {
    const token = await getToken();
    await confirmLeaseHandover(token, handoverId);
    await loadAll();
    onBanner("Utility meter readings jointly confirmed.");
  }

  async function handleProposeSettlement(payload: {
    other_deductions: OtherDeductionItem[];
    status: "draft" | "proposed";
  }) {
    const token = await getToken();
    await proposeSecuritySettlement(token, lease.id, payload);
    await Promise.all([loadAll(), onRefreshLease()]);
    onBanner("Security Deposit Settlement statement generated and saved to Vault.");
  }

  async function handleRespondSettlement(
    settlementId: string,
    payload: { action: "accept" | "escalate" | "settle"; reason?: string }
  ) {
    const token = await getToken();
    await respondSecuritySettlement(token, settlementId, payload);
    await loadAll();
    if (payload.action === "accept") {
      onBanner("Settlement statement accepted.");
    } else if (payload.action === "escalate") {
      onBanner("Deposit dispute escalated to Admin Mediation with the settlement PDF attached.");
    } else {
      onBanner("Security deposit marked settled.");
    }
  }

  async function handleRenewLease(payload: LeaseRenewPayload): Promise<LeaseDetail> {
    const token = await getToken();
    const renewed = await renewLeaseAgreement(token, lease.id, payload);
    onBanner("Renewal lease draft created.");
    return renewed;
  }

  if (loading) {
    return (
      <section className="rounded-lg border border-border bg-white p-8 flex items-center justify-center gap-2.5 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        <span>Loading rent register, meter handovers, and deposit settlement...</span>
      </section>
    );
  }

  if (loadError || !ledger || !handovers || !settlement) {
    return (
      <section className="rounded-lg border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] p-5 flex items-start gap-2.5 text-sm text-[var(--destructive-ink)]">
        <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
        <span>{loadError || "Unable to load rent and settlement records."}</span>
      </section>
    );
  }

  const pendingCount = ledger.payments.filter(
    (p) => p.status === "pending_verification"
  ).length;

  return (
    <div className="space-y-5">
      {/* Hairline Tenancy Balance Strip */}
      <div className="grid gap-px rounded-lg border border-border bg-border overflow-hidden sm:grid-cols-4">
        <div className="bg-white px-4 py-3">
          <p className="text-[11px] text-muted-foreground">
            {isLandlord ? "Verified rent collected" : "Rent paid & confirmed"}
          </p>
          <p className="font-heading text-base font-semibold tabular-nums text-primary">
            {formatPKR(ledger.total_paid)}
          </p>
          <p className="text-[11px] tabular-nums text-muted-foreground">
            {ledger.paid_count} of {ledger.total_count} months paid
          </p>
        </div>
        <div className="bg-white px-4 py-3">
          <p className="text-[11px] text-muted-foreground">Awaiting confirmation</p>
          <p className="font-heading text-base font-semibold tabular-nums text-[var(--brass-ink)]">
            {formatPKR(ledger.total_pending_verification)}
          </p>
          <p className="text-[11px] tabular-nums text-muted-foreground">
            {pendingCount} slip{pendingCount === 1 ? "" : "s"} pending review
          </p>
        </div>
        <div className="bg-white px-4 py-3">
          <p className="text-[11px] text-muted-foreground">Upcoming scheduled rent</p>
          <p className="font-heading text-base font-semibold tabular-nums text-foreground">
            {formatPKR(ledger.total_unpaid)}
          </p>
          <p className="text-[11px] text-muted-foreground">Remaining months</p>
        </div>
        <div className="bg-white px-4 py-3">
          <p className="text-[11px] text-muted-foreground">Security deposit held</p>
          <p className="font-heading text-base font-semibold tabular-nums text-foreground">
            {formatPKR(settlement.held_deposit)}
          </p>
          <p className="text-[11px] tabular-nums text-muted-foreground">
            {settlement.maintenance_deduction > 0
              ? `${formatPKR(settlement.maintenance_deduction)} repair deductions`
              : "No repair deductions"}
          </p>
        </div>
      </div>

      {/* Sub-Navigation Ribbon */}
      <div className="flex flex-wrap gap-2">
        {(
          [
            {
              key: "ledger" as const,
              label: "Rent Payments",
              icon: Receipt,
              count: ledger.total_count > 0 ? String(ledger.total_count) : undefined,
            },
            {
              key: "handovers" as const,
              label: "Meter Readings",
              icon: Gauge,
              count: `${(handovers.move_in ? 1 : 0) + (handovers.move_out ? 1 : 0)}/2`,
            },
            {
              key: "settlement" as const,
              label: "Deposit & Renewal",
              icon: Scale,
              count: settlement.settlement?.status,
            },
          ]
        ).map((item) => {
          const Icon = item.icon;
          const active = subView === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setSubView(item.key)}
              className={`inline-flex items-center gap-2 rounded-md border px-3.5 py-2 text-xs font-medium transition-colors ${
                active
                  ? "border-primary bg-primary text-white"
                  : "border-border bg-white text-muted-foreground hover:border-primary/50 hover:text-foreground"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{item.label}</span>
              {item.count && (
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] tabular-nums ${
                    active
                      ? "bg-white/15 text-white"
                      : "bg-muted text-muted-foreground"
                  }`}
                >
                  {item.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {subView === "ledger" && (
        <RentLedgerPanel
          lease={lease}
          payments={ledger.payments}
          isLandlord={isLandlord}
          onSubmitProof={handleSubmitProof}
          onVerifyPayment={handleVerifyPayment}
        />
      )}

      {subView === "handovers" && (
        <UtilityHandoverPanel
          handovers={handovers}
          currentUserId={currentUserId}
          onRecordHandover={handleRecordHandover}
          onConfirmHandover={handleConfirmHandover}
        />
      )}

      {subView === "settlement" && (
        <SettlementRenewalPanel
          lease={lease}
          preview={settlement}
          isLandlord={isLandlord}
          onProposeSettlement={handleProposeSettlement}
          onRespondSettlement={handleRespondSettlement}
          onRenewLease={handleRenewLease}
        />
      )}
    </div>
  );
}
