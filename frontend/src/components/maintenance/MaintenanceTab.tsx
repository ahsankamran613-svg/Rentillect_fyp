"use client";

/**
 * Rentillect — Autonomous Maintenance Workbench Tab (Phase 6 / Module 8)
 *
 * Replaces the Phase 6 maintenance placeholder inside `LeaseWorkspace`.
 * Combines a 5/7 split Ticket Queue Rail and Legal Liability Triage Dossier,
 * plus the Tenant bilingual complaint intake drawer.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Loader2, Plus, Wrench } from "lucide-react";

import {
  ApiError,
  createLeaseTicket,
  decideMaintenanceTicket,
  fetchLeaseCityVendors,
  fetchLeaseTickets,
  formatPKR,
} from "@/lib/api";
import {
  formatEstimatedCostRange,
  MAINTENANCE_CATEGORY_META,
  RESPONSIBILITY_META,
  TICKET_STATUS_META,
  URGENCY_META,
} from "@/lib/phase6Meta";
import { JURISDICTION_META } from "@/lib/propertyMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import type {
  LeaseDetail,
  MaintenanceTicket,
  TicketDecisionPayload,
  Vendor,
} from "@/types";
import { TicketDossierPanel } from "./TicketDossierPanel";
import { TicketIntakeForm } from "./TicketIntakeForm";

interface MaintenanceTabProps {
  lease: LeaseDetail;
  isLandlord: boolean;
  onBanner: (message: string) => void;
}

export function MaintenanceTab({
  lease,
  isLandlord,
  onBanner,
}: MaintenanceTabProps) {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [intakeOpen, setIntakeOpen] = useState(false);

  const lawMeta = JURISDICTION_META[lease.jurisdiction];
  const areaLabel =
    lease.property?.area_name || lease.property?.city_name || "your area";

  const getToken = useCallback(
    () =>
      getRequiredAccessToken(
        "Session expired. Sign in again to manage maintenance."
      ),
    []
  );

  const {
    data: bundle,
    isLoading: loading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.leaseMaintenanceBundle(lease.id),
    queryFn: async () => {
      const token = await getToken();
      const [tickets, vendors] = await Promise.all([
        fetchLeaseTickets(token, lease.id),
        fetchLeaseCityVendors(token, lease.id),
      ]);
      return { tickets, vendors };
    },
  });

  const tickets = useMemo(() => bundle?.tickets ?? [], [bundle?.tickets]);
  const vendors = useMemo(() => bundle?.vendors ?? [], [bundle?.vendors]);
  const loadError =
    queryError instanceof ApiError || queryError instanceof Error
      ? queryError.message
      : null;

  useEffect(() => {
    setSelectedId((prev) =>
      prev && tickets.some((t) => t.id === prev)
        ? prev
        : tickets[0]?.id ?? null
    );
  }, [tickets]);

  const loadData = useCallback(async () => {
    await refetch();
  }, [refetch]);

  async function handleCreateTicket(payload: {
    description: string;
    photos: File[];
  }) {
    const token = await getToken();
    const created = await createLeaseTicket(token, lease.id, payload);
    queryClient.setQueryData<{ tickets: MaintenanceTicket[]; vendors: Vendor[] }>(
      queryKeys.leaseMaintenanceBundle(lease.id),
      (prev) => ({
        tickets: [created, ...(prev?.tickets ?? [])],
        vendors: prev?.vendors ?? [],
      })
    );
    void queryClient.invalidateQueries({
      queryKey: queryKeys.landlordPendingActions,
    });
    setSelectedId(created.id);
    setIntakeOpen(false);
    onBanner(
      "Repair request checked and sent to the landlord for approval."
    );
  }

  async function handleDecide(
    ticketId: string,
    payload: TicketDecisionPayload
  ) {
    const token = await getToken();
    const updated = await decideMaintenanceTicket(token, ticketId, payload);
    queryClient.setQueryData<{ tickets: MaintenanceTicket[]; vendors: Vendor[] }>(
      queryKeys.leaseMaintenanceBundle(lease.id),
      (prev) => ({
        tickets: (prev?.tickets ?? []).map((t) =>
          t.id === updated.id ? updated : t
        ),
        vendors: prev?.vendors ?? [],
      })
    );
    void queryClient.invalidateQueries({
      queryKey: queryKeys.landlordPendingActions,
    });
    if (payload.action === "approve") {
      onBanner("Technician approved and dispatch notice posted to chat.");
    } else if (payload.action === "start_work") {
      onBanner("Repair ticket marked in progress.");
    } else if (payload.action === "complete") {
      void queryClient.invalidateQueries({
        queryKey: queryKeys.leaseRentBundle(lease.id),
      });
      onBanner(
        updated.deduct_from_security
          ? `Repair completed (${formatPKR(updated.actual_cost ?? 0)}) and synced to Move-Out Security Settlement.`
          : `Repair completed (${formatPKR(updated.actual_cost ?? 0)}).`
      );
    } else {
      onBanner("Maintenance request rejected.");
    }
  }

  if (loading) {
    return (
      <section className="rounded-xl border border-border bg-card shadow-xs p-8 flex items-center justify-center gap-2.5 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        <span>Loading maintenance dispatch and local technician catalog...</span>
      </section>
    );
  }

  if (loadError) {
    return (
      <section className="rounded-lg border border-transparent bg-[var(--destructive-soft)] p-5 flex flex-wrap items-center justify-between gap-3 text-sm text-[var(--destructive-ink)]">
        <div className="flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{loadError}</span>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          className="rounded-md border border-[var(--destructive)]/40 bg-card px-3 py-1.5 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)]"
        >
          Retry
        </button>
      </section>
    );
  }

  const awaitingCount = tickets.filter(
    (t) => t.status === "awaiting_approval"
  ).length;
  const activeCount = tickets.filter(
    (t) => t.status === "approved" || t.status === "in_progress"
  ).length;
  const completedCount = tickets.filter((t) => t.status === "completed").length;
  const selected = tickets.find((t) => t.id === selectedId) ?? tickets[0] ?? null;

  return (
    <div className="space-y-5">
      {/* Top Action & Queue Summary Bar */}
      <div className="rounded-lg border border-border bg-card px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <span className="text-muted-foreground">
            Awaiting approval:{" "}
            <strong className="font-semibold tabular-nums text-[var(--brass-ink)]">
              {awaitingCount}
            </strong>
          </span>
          <span className="text-muted-foreground">
            Active repairs:{" "}
            <strong className="font-semibold tabular-nums text-primary">
              {activeCount}
            </strong>
          </span>
          <span className="text-muted-foreground">
            Completed:{" "}
            <strong className="font-semibold tabular-nums text-foreground">
              {completedCount}
            </strong>
          </span>
        </div>

        {!isLandlord && (
          <button
            type="button"
            onClick={() => setIntakeOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Report repair issue
          </button>
        )}
      </div>

      {intakeOpen && !isLandlord && (
        <TicketIntakeForm
          areaLabel={areaLabel}
          statuteLabel={lawMeta.shortStatute}
          onSubmit={handleCreateTicket}
          onCancel={() => setIntakeOpen(false)}
        />
      )}

      {tickets.length === 0 ? (
        <section className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-primary">
            <Wrench className="h-4 w-4" aria-hidden="true" />
            <h3 className="font-heading text-base font-semibold text-foreground">
              No maintenance tickets filed yet
            </h3>
          </div>
          <p className="text-sm text-muted-foreground max-w-[65ch] leading-relaxed">
            {isLandlord
              ? `When your tenant reports a repair, Rentillect will inspect the lease clauses and ${lawMeta.shortStatute}, determine liability, and recommend verified technicians in ${areaLabel} for your approval.`
              : `Report any plumbing, electrical, gas geyser, AC, or ceiling seepage issue in English or Roman Urdu. Rentillect will cite your lease and ${lawMeta.shortStatute} and match a verified technician in ${areaLabel}.`}
          </p>
          {!isLandlord && !intakeOpen && (
            <div className="pt-1">
              <button
                type="button"
                onClick={() => setIntakeOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Report first repair issue
              </button>
            </div>
          )}
        </section>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          {/* Left 5 Columns: Hairline Ticket Queue Rail */}
          <aside className="lg:col-span-5 rounded-lg border border-border bg-card overflow-hidden">
            <div className="px-4 py-3 border-b border-[var(--divider)] bg-background">
              <h3 className="font-heading text-xs font-semibold text-foreground">
                Repair queue ({tickets.length})
              </h3>
            </div>
            <ul className="divide-y divide-[var(--divider)]">
              {tickets.map((t) => {
                const isSelected = selected?.id === t.id;
                const sMeta = TICKET_STATUS_META[t.status];
                const uMeta = t.urgency ? URGENCY_META[t.urgency] : null;
                const rMeta = t.responsibility
                  ? RESPONSIBILITY_META[t.responsibility]
                  : null;
                const catName = t.category
                  ? MAINTENANCE_CATEGORY_META[t.category]?.label
                  : "Maintenance";

                return (
                  <li key={t.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(t.id)}
                      className={`w-full text-left px-4 py-3.5 space-y-2 transition-colors ${
                        isSelected
                          ? "bg-[var(--primary-soft)]/70 border-l-2 border-l-primary"
                          : "hover:bg-background"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="text-[11px] font-medium text-muted-foreground">
                          {catName}
                        </span>
                        <span
                          className={`rounded-full border px-1.5 py-0.5 text-[11px] font-medium ${sMeta.badgeClass}`}
                        >
                          {sMeta.label}
                        </span>
                      </div>

                      <p className="text-xs font-medium text-foreground line-clamp-2 leading-snug">
                        {t.description}
                      </p>

                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap gap-1.5">
                          {uMeta && (
                            <span
                              className={`rounded-full border px-1.5 py-0.5 text-[11px] font-medium ${uMeta.badgeClass}`}
                            >
                              {uMeta.label}
                            </span>
                          )}
                          {rMeta && (
                            <span
                              className={`rounded-full border px-1.5 py-0.5 text-[11px] font-medium ${rMeta.badgeClass}`}
                            >
                              {rMeta.label}
                            </span>
                          )}
                        </div>
                        <span className="text-[11px] font-semibold tabular-nums text-foreground">
                          {t.actual_cost !== null
                            ? formatPKR(t.actual_cost)
                            : formatEstimatedCostRange(
                                t.estimated_cost_min,
                                t.estimated_cost_max
                              )}
                        </span>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </aside>

          {/* Right 7 Columns: Active Triage Dossier */}
          <div className="lg:col-span-7">
            {selected && (
              <TicketDossierPanel
                ticket={selected}
                cityVendors={vendors}
                isLandlord={isLandlord}
                areaName={lease.property?.area_name ?? null}
                onDecide={handleDecide}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
