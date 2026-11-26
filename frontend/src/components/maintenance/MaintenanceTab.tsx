"use client";

/**
 * Rentillect — Autonomous Maintenance Workbench Tab (Phase 6 / Module 8)
 *
 * Replaces the Phase 6 maintenance placeholder inside `LeaseWorkspace`.
 * Combines a 5/7 split Ticket Queue Rail and Legal Liability Triage Dossier,
 * plus the Tenant bilingual complaint intake drawer.
 */

import { useCallback, useEffect, useState } from "react";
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
import { createClient } from "@/lib/supabase/client";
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
  const [tickets, setTickets] = useState<MaintenanceTicket[]>([]);
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [intakeOpen, setIntakeOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const lawMeta = JURISDICTION_META[lease.jurisdiction];
  const areaLabel =
    lease.property?.area_name || lease.property?.city_name || "your area";

  const getToken = useCallback(async (): Promise<string> => {
    const {
      data: { session },
    } = await createClient().auth.getSession();
    if (!session?.access_token) {
      throw new Error("Session expired. Sign in again to manage maintenance.");
    }
    return session.access_token;
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const token = await getToken();
      const [ticketList, vendorList] = await Promise.all([
        fetchLeaseTickets(token, lease.id),
        fetchLeaseCityVendors(token, lease.id),
      ]);
      setTickets(ticketList);
      setVendors(vendorList);
      setSelectedId((prev) =>
        prev && ticketList.some((t) => t.id === prev)
          ? prev
          : ticketList[0]?.id ?? null
      );
    } catch (err) {
      setLoadError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not load maintenance tickets."
      );
    } finally {
      setLoading(false);
    }
  }, [getToken, lease.id]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleCreateTicket(payload: {
    description: string;
    photos: File[];
  }) {
    const token = await getToken();
    const created = await createLeaseTicket(token, lease.id, payload);
    setTickets((prev) => [created, ...prev]);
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
    setTickets((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    if (payload.action === "approve") {
      onBanner("Technician approved and dispatch notice posted to chat.");
    } else if (payload.action === "start_work") {
      onBanner("Repair ticket marked in progress.");
    } else if (payload.action === "complete") {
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
      <section className="rounded-lg border border-[#D5DED8] bg-white p-8 flex items-center justify-center gap-2.5 text-sm text-[#4C5E56]">
        <Loader2 className="h-4 w-4 animate-spin text-[#0F3D2E]" />
        <span>Loading maintenance dispatch and local technician catalog...</span>
      </section>
    );
  }

  if (loadError) {
    return (
      <section className="rounded-lg border border-[#B91C1C]/30 bg-[#FEF2F2] p-5 flex flex-wrap items-center justify-between gap-3 text-sm text-[#991B1B]">
        <div className="flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{loadError}</span>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          className="rounded-md border border-[#B91C1C]/40 bg-white px-3 py-1.5 text-xs font-medium text-[#991B1B] hover:bg-[#FEE2E2]"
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
      <div className="rounded-lg border border-[#D5DED8] bg-white px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <span className="text-[#4C5E56]">
            Awaiting approval:{" "}
            <strong className="font-semibold tabular-nums text-[#92400E]">
              {awaitingCount}
            </strong>
          </span>
          <span className="text-[#4C5E56]">
            Active repairs:{" "}
            <strong className="font-semibold tabular-nums text-[#0F3D2E]">
              {activeCount}
            </strong>
          </span>
          <span className="text-[#4C5E56]">
            Completed:{" "}
            <strong className="font-semibold tabular-nums text-[#13201B]">
              {completedCount}
            </strong>
          </span>
        </div>

        {!isLandlord && (
          <button
            type="button"
            onClick={() => setIntakeOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#194d3b]"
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
        <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-[#0F3D2E]">
            <Wrench className="h-4 w-4" aria-hidden="true" />
            <h3 className="font-heading text-base font-semibold text-[#13201B]">
              No maintenance tickets filed yet
            </h3>
          </div>
          <p className="text-sm text-[#4C5E56] max-w-[65ch] leading-relaxed">
            {isLandlord
              ? `When your tenant reports a repair, Rentillect will inspect the lease clauses and ${lawMeta.shortStatute}, determine liability, and recommend verified technicians in ${areaLabel} for your approval.`
              : `Report any plumbing, electrical, gas geyser, AC, or ceiling seepage issue in English or Roman Urdu. Rentillect will cite your lease and ${lawMeta.shortStatute} and match a verified technician in ${areaLabel}.`}
          </p>
          {!isLandlord && !intakeOpen && (
            <div className="pt-1">
              <button
                type="button"
                onClick={() => setIntakeOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-4 py-2 text-xs font-medium text-white hover:bg-[#194d3b]"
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
          <aside className="lg:col-span-5 rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
            <div className="px-4 py-3 border-b border-[#E6ECE8] bg-[#F7F8F6]">
              <h3 className="font-heading text-xs font-semibold text-[#13201B]">
                Repair queue ({tickets.length})
              </h3>
            </div>
            <ul className="divide-y divide-[#E6ECE8]">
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
                          ? "bg-[#EDF4F0]/70 border-l-2 border-l-[#0F3D2E]"
                          : "hover:bg-[#F7F8F6]"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="text-[11px] font-medium text-[#4C5E56]">
                          {catName}
                        </span>
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${sMeta.badgeClass}`}
                        >
                          {sMeta.label}
                        </span>
                      </div>

                      <p className="text-xs font-medium text-[#13201B] line-clamp-2 leading-snug">
                        {t.description}
                      </p>

                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap gap-1.5">
                          {uMeta && (
                            <span
                              className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${uMeta.badgeClass}`}
                            >
                              {uMeta.label}
                            </span>
                          )}
                          {rMeta && (
                            <span
                              className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${rMeta.badgeClass}`}
                            >
                              {rMeta.label}
                            </span>
                          )}
                        </div>
                        <span className="text-[11px] font-semibold tabular-nums text-[#13201B]">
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
