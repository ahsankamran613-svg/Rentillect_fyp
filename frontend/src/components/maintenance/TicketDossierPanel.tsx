"use client";

/**
 * Rentillect — Maintenance Triage Dossier & Vendor Dispatch Panel
 * (Phase 6 / Module 8)
 *
 * Signature element of the Maintenance tab: pairs the tenant's plain repair
 * complaint against the Legal Liability Verdict (cited lease clause + governing
 * Pakistani statute), displays sector-ranked local technicians, and exposes
 * human-in-the-loop Landlord controls (1-click Approve, Reject, In Progress,
 * Complete with automatic Security Deposit deduction sync).
 */

import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Loader2,
  MapPin,
  Phone,
  Play,
  Scale,
  Star,
  Wrench,
  XCircle,
} from "lucide-react";

import { formatPKR } from "@/lib/api";
import { formatStatuteSection } from "@/lib/leaseAiMeta";
import {
  formatEstimatedCostRange,
  MAINTENANCE_CATEGORY_META,
  RESPONSIBILITY_META,
  TICKET_STATUS_META,
  URGENCY_META,
} from "@/lib/phase6Meta";
import type {
  MaintenanceTicket,
  TicketDecisionPayload,
  Vendor,
} from "@/types";

interface TicketDossierPanelProps {
  ticket: MaintenanceTicket;
  cityVendors: Vendor[];
  isLandlord: boolean;
  areaName: string | null;
  onDecide: (
    ticketId: string,
    payload: TicketDecisionPayload
  ) => Promise<void>;
}

export function TicketDossierPanel({
  ticket,
  cityVendors,
  isLandlord,
  areaName,
  onDecide,
}: TicketDossierPanelProps) {
  const [selectedVendorId, setSelectedVendorId] = useState<string>(
    ticket.assigned_vendor_id || ticket.recommended_vendor_id || ""
  );
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [actualCost, setActualCost] = useState(
    ticket.actual_cost !== null
      ? String(ticket.actual_cost)
      : ticket.estimated_cost_min !== null
        ? String(ticket.estimated_cost_min)
        : ""
  );
  const [deductFromSecurity, setDeductFromSecurity] = useState(
    ticket.responsibility === "tenant"
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedVendorId(
      ticket.assigned_vendor_id || ticket.recommended_vendor_id || ""
    );
    setRejectOpen(false);
    setRejectReason("");
    setActualCost(
      ticket.actual_cost !== null
        ? String(ticket.actual_cost)
        : ticket.estimated_cost_min !== null
          ? String(ticket.estimated_cost_min)
          : ""
    );
    setDeductFromSecurity(
      ticket.status === "completed"
        ? ticket.deduct_from_security
        : ticket.responsibility === "tenant"
    );
    setError(null);
  }, [ticket]);

  const statusMeta = TICKET_STATUS_META[ticket.status];
  const urgencyMeta = ticket.urgency ? URGENCY_META[ticket.urgency] : null;
  const respMeta = ticket.responsibility
    ? RESPONSIBILITY_META[ticket.responsibility]
    : null;
  const catLabel = ticket.category
    ? MAINTENANCE_CATEGORY_META[ticket.category]?.label
    : "Maintenance";

  async function runAction(payload: TicketDecisionPayload) {
    setBusy(true);
    setError(null);
    try {
      await onDecide(ticket.id, payload);
      setRejectOpen(false);
      setRejectReason("");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update repair ticket."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-lg border border-border bg-white overflow-hidden">
      {/* Dossier Header */}
      <div className="px-5 py-4 border-b border-[var(--divider)] space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded border px-2 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
          >
            {statusMeta.label}
          </span>
          {urgencyMeta && (
            <span
              className={`rounded border px-2 py-0.5 text-[11px] font-medium ${urgencyMeta.badgeClass}`}
            >
              {urgencyMeta.label}
            </span>
          )}
          <span className="rounded border border-border bg-background px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
            {catLabel}
          </span>
        </div>

        <p className="text-sm font-medium text-foreground leading-relaxed">
          {ticket.description}
        </p>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>
            Reported by{" "}
            <strong className="font-medium text-foreground">
              {ticket.reported_by_name || "Tenant"}
            </strong>
          </span>
          {ticket.estimated_cost_min !== null && (
            <span className="tabular-nums font-medium text-foreground">
              {formatEstimatedCostRange(
                ticket.estimated_cost_min,
                ticket.estimated_cost_max
              )}
            </span>
          )}
        </div>

        {ticket.photo_urls.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {ticket.photo_urls.map((url, idx) => (
              <a
                key={url}
                href={url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded border border-input bg-background px-2.5 py-1 text-[11px] font-medium text-primary hover:bg-[var(--primary-soft)]"
              >
                Repair photo {idx + 1}
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            ))}
          </div>
        )}
      </div>

      <div className="p-5 space-y-5">
        {error && (
          <div className="flex items-start gap-2 rounded border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive-ink)]">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {/* Signature Element: AI Legal Liability Verdict Block */}
        {respMeta && (
          <div className="rounded-xl border border-[var(--ai)]/30 bg-[var(--ai-soft)]/60 p-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Scale className="h-4 w-4 text-[var(--ai)]" aria-hidden="true" />
                <h4 className="font-heading text-xs font-semibold text-[var(--ai-ink)]">
                  Who pays for this repair?
                </h4>
              </div>
              <span
                className={`rounded border px-2 py-0.5 text-[11px] font-semibold ${respMeta.badgeClass}`}
              >
                {respMeta.label}
              </span>
            </div>

            <p className="text-xs text-foreground leading-relaxed">
              {ticket.responsibility_reasoning || respMeta.summary}
            </p>

            {(ticket.cited_clauses.length > 0 ||
              ticket.cited_statutes.length > 0) && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {ticket.cited_clauses.map((c) => (
                  <span
                    key={`cl-${c.clause_index}`}
                    className="rounded border border-input bg-white px-2 py-0.5 text-[11px] text-muted-foreground"
                  >
                    Clause {c.clause_index}
                    {c.clause_heading ? `: ${c.clause_heading}` : ""}
                  </span>
                ))}
                {ticket.cited_statutes.map((s) => {
                  const secLabel = formatStatuteSection(s.section_number);
                  return (
                    <span
                      key={`${s.statute_name}-${s.section_number}`}
                      className="rounded border border-primary/25 bg-[var(--primary-soft)] px-2 py-0.5 text-[11px] font-medium text-primary"
                    >
                      {s.statute_name}
                      {secLabel ? ` (${secLabel})` : ""}
                    </span>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Repair Summary (role-aware so tenants never see landlord-addressed drafts) */}
        {(isLandlord ? Boolean(ticket.approval_draft) : true) && (
          <div className="rounded-md border border-[var(--divider)] bg-white p-3.5 space-y-1">
            <p className="text-[11px] font-medium text-muted-foreground">
              Repair summary
            </p>
            <p className="text-xs text-muted-foreground leading-relaxed">
              {isLandlord
                ? ticket.approval_draft
                : ticket.status === "awaiting_approval"
                  ? `Your repair request has been checked and sent to your landlord for technician approval${ticket.matched_vendors[0] ? ` (suggested technician: ${ticket.matched_vendors[0].name})` : ""}.`
                  : ticket.status === "approved" || ticket.status === "in_progress"
                    ? `Your landlord has approved this repair${ticket.assigned_vendor ? ` and assigned ${ticket.assigned_vendor.name}` : ""}.`
                    : ticket.status === "completed"
                      ? `This repair has been marked complete${ticket.actual_cost !== null ? ` at a final cost of ${formatPKR(ticket.actual_cost)}` : ""}.`
                      : "This repair request was declined by the landlord."}
            </p>
          </div>
        )}

        {/* Sector-Aware Matched Technicians */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h4 className="font-heading text-xs font-semibold text-foreground">
              {ticket.assigned_vendor
                ? "Assigned local technician"
                : `Recommended technicians${areaName ? ` for ${areaName}` : ""}`}
            </h4>
            {ticket.assigned_vendor && (
              <span className="text-[11px] font-medium text-primary">
                Dispatched
              </span>
            )}
          </div>

          {ticket.assigned_vendor ? (
            <div className="rounded-md border border-primary/30 bg-[var(--primary-soft)]/60 p-3.5 flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-0.5">
                <p className="text-xs font-semibold text-foreground">
                  {ticket.assigned_vendor.name}
                </p>
                <p className="text-[11px] text-muted-foreground flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 tabular-nums">
                    <Phone className="h-3 w-3" aria-hidden="true" />
                    {ticket.assigned_vendor.phone}
                  </span>
                  <span className="text-muted-foreground" aria-hidden="true">
                    {" · "}
                  </span>
                  <span className="inline-flex items-center gap-1 tabular-nums">
                    <Star className="h-3 w-3 text-[var(--brass)]" aria-hidden="true" />
                    Rating {ticket.assigned_vendor.rating.toFixed(1)}
                  </span>
                </p>
              </div>
              <span className="text-xs font-semibold tabular-nums text-primary">
                Visit fee: {formatPKR(ticket.assigned_vendor.visit_fee_pkr)}
              </span>
            </div>
          ) : ticket.matched_vendors.length > 0 ? (
            <div className="space-y-2">
              {ticket.matched_vendors.map((vendor) => {
                const isPicked = selectedVendorId === vendor.id;
                return (
                  <label
                    key={vendor.id}
                    className={`flex items-start justify-between gap-3 rounded-md border p-3 transition-colors ${
                      isLandlord && ticket.status === "awaiting_approval"
                        ? "cursor-pointer"
                        : ""
                    } ${
                      isPicked
                        ? "border-primary bg-[var(--primary-soft)]/55"
                        : "border-[var(--divider)] bg-white hover:border-input"
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      {isLandlord && ticket.status === "awaiting_approval" && (
                        <input
                          type="radio"
                          name="assigned-vendor"
                          checked={isPicked}
                          onChange={() => setSelectedVendorId(vendor.id)}
                          className="mt-1 accent-primary"
                        />
                      )}
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-semibold text-foreground">
                            {vendor.name}
                          </span>
                          {vendor.serves_property_area && areaName && (
                            <span className="inline-flex items-center gap-0.5 rounded bg-[var(--primary-soft)] px-1.5 py-0.5 text-[10px] font-medium text-primary">
                              <MapPin className="h-2.5 w-2.5" aria-hidden="true" />
                              Serves {areaName}
                            </span>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                          <span className="tabular-nums">{vendor.phone}</span>
                          <span className="text-muted-foreground" aria-hidden="true">
                            {" · "}
                          </span>
                          <span className="inline-flex items-center gap-1 tabular-nums">
                            <Star className="h-3 w-3 text-[var(--brass)]" aria-hidden="true" />
                            Rating {vendor.rating.toFixed(1)}
                          </span>
                        </div>
                      </div>
                    </div>
                    <span className="text-xs font-medium tabular-nums text-foreground shrink-0">
                      {formatPKR(vendor.visit_fee_pkr)} visit
                    </span>
                  </label>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              No matching city technicians listed for this specialty yet.
            </p>
          )}

          {/* Custom City Vendor Override Selector (Landlord awaiting_approval) */}
          {isLandlord &&
            ticket.status === "awaiting_approval" &&
            cityVendors.length > 0 && (
              <div className="pt-1 space-y-1">
                <label
                  htmlFor="custom-vendor-select"
                  className="block text-[11px] text-muted-foreground"
                >
                  Or assign another verified city technician
                </label>
                <select
                  id="custom-vendor-select"
                  value={selectedVendorId}
                  onChange={(e) => setSelectedVendorId(e.target.value)}
                  className="w-full rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                >
                  <option value="">Use recommended technician</option>
                  {cityVendors.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name} ({MAINTENANCE_CATEGORY_META[v.specialty].label} —{" "}
                      {formatPKR(v.visit_fee_pkr)})
                    </option>
                  ))}
                </select>
              </div>
            )}
        </div>

        {/* Landlord Human-in-the-Loop Decision Bar */}
        {isLandlord && ticket.status === "awaiting_approval" && (
          <div className="border-t border-[var(--divider)] pt-4 space-y-3">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  void runAction({
                    action: "approve",
                    assigned_vendor_id: selectedVendorId || undefined,
                  })
                }
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md bg-primary px-4 py-2.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
              >
                {busy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                Approve technician
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setRejectOpen((v) => !v)}
                className="inline-flex items-center justify-center gap-1.5 rounded-md border border-[var(--destructive)]/35 bg-white px-4 py-2.5 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)]"
              >
                <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                Reject request
              </button>
            </div>

            {rejectOpen && (
              <div className="rounded-md border border-[var(--divider)] bg-background p-3 space-y-2">
                <input
                  type="text"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Provide reason for rejecting this maintenance ticket..."
                  className="w-full rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                />
                <button
                  type="button"
                  disabled={busy || !rejectReason.trim()}
                  onClick={() =>
                    void runAction({
                      action: "reject",
                      notes: rejectReason.trim(),
                    })
                  }
                  className="rounded-md bg-[var(--destructive)] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[var(--destructive)] disabled:opacity-60"
                >
                  Confirm rejection
                </button>
              </div>
            )}
          </div>
        )}

        {/* Landlord Active Repair Progression & Security Deduction Completion */}
        {isLandlord &&
          (ticket.status === "approved" || ticket.status === "in_progress") && (
            <div className="border-t border-[var(--divider)] pt-4 space-y-3">
              {ticket.status === "approved" && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void runAction({ action: "start_work" })}
                  className="inline-flex items-center gap-1.5 rounded-md border border-primary bg-white px-3.5 py-2 text-xs font-medium text-primary hover:bg-[var(--primary-soft)]"
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  Mark repair in progress
                </button>
              )}

              <div className="rounded-md border border-border bg-background p-4 space-y-3">
                <h5 className="font-heading text-xs font-semibold text-foreground">
                  Complete repair &amp; record final cost
                </h5>
                <div className="grid gap-3 sm:grid-cols-2 items-center">
                  <div className="space-y-1">
                    <label className="block text-[11px] font-medium text-muted-foreground">
                      Actual repair cost (PKR)
                    </label>
                    <input
                      type="number"
                      min="0"
                      step="100"
                      value={actualCost}
                      onChange={(e) => setActualCost(e.target.value)}
                      placeholder="e.g. 4500"
                      className="w-full rounded-md border border-input bg-white px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                    />
                  </div>
                  <label className="flex items-start gap-2 pt-4 text-xs text-foreground cursor-pointer">
                    <input
                      type="checkbox"
                      checked={deductFromSecurity}
                      onChange={(e) => setDeductFromSecurity(e.target.checked)}
                      className="mt-0.5 accent-primary"
                    />
                    <span>
                      Deduct from tenant security deposit (auto-syncs to Move-Out
                      Settlement)
                    </span>
                  </label>
                </div>

                <button
                  type="button"
                  disabled={busy || !actualCost.trim()}
                  onClick={() =>
                    void runAction({
                      action: "complete",
                      actual_cost: Number(actualCost),
                      deduct_from_security: deductFromSecurity,
                    })
                  }
                  className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
                >
                  {busy ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Mark work completed
                </button>
              </div>
            </div>
          )}

        {/* Completed Summary Bar */}
        {ticket.status === "completed" && (
          <div className="rounded-md border border-primary/25 bg-[var(--primary-soft)] px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-medium text-primary">
              Repair completed — Actual cost:{" "}
              <strong className="tabular-nums">
                {formatPKR(ticket.actual_cost ?? 0)}
              </strong>
            </span>
            <span
              className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                ticket.deduct_from_security
                  ? "border-[var(--brass)]/35 bg-[var(--brass-soft)] text-[var(--brass-ink)]"
                  : "border-primary/30 bg-white text-primary"
              }`}
            >
              {ticket.deduct_from_security
                ? "Synced to security deposit deductions"
                : "Covered outside security deposit"}
            </span>
          </div>
        )}
      </div>
    </section>
  );
}
