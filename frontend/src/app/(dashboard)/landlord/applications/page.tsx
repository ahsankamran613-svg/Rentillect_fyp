"use client";

/**
 * Rentillect — Landlord Applicant Screening Registry (Phase 3 / Modules 3 & 4)
 *
 * Lists tenancy applicants across the landlord's properties sorted by Advisory
 * Fit Score DESC. Leads every dossier row with neutral factual readiness chips
 * (`CNIC Verified`, `Rent-to-Income %` with PBS/SBP context, `2 Witnesses Ready`)
 * ahead of the muted advisory badge, opens the Side-by-Side Verification Drawer,
 * and keeps "Accept & draft 11-month lease" always enabled (Zero Gatekeeping).
 */

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Building2,
  Calendar,
  CheckCircle2,
  Clock,
  FileSearch,
  Landmark,
  Loader2,
  ShieldAlert,
  Users,
} from "lucide-react";

import { DraftLeaseModal } from "@/components/leases/DraftLeaseModal";
import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { VerificationDrawer } from "@/components/verification/VerificationDrawer";
import {
  ApiError,
  fetchLandlordApplications,
  formatPKR,
  updateApplicationStatus,
} from "@/lib/api";
import {
  describeRentToIncome,
  getApplicationStatusLabel,
  getIncomeSourceLabel,
  getOccupancyTypeLabel,
} from "@/lib/applicationMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import type {
  ApplicationStatus,
  LegalJurisdiction,
  TenancyApplication,
} from "@/types";

type StatusTab = "all" | "active" | "shortlisted" | "accepted" | "closed";

const STATUS_TABS: Array<{ key: StatusTab; label: string }> = [
  { key: "all", label: "All applicants" },
  { key: "active", label: "Needs review" },
  { key: "shortlisted", label: "Shortlisted" },
  { key: "accepted", label: "Accepted" },
  { key: "closed", label: "Declined / withdrawn" },
];

export default function LandlordApplicationsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<string | null>(null);

  const [selectedPropertyId, setSelectedPropertyId] = useState<string>("all");
  const [statusTab, setStatusTab] = useState<StatusTab>("all");
  const [inspectAppId, setInspectAppId] = useState<string | null>(null);
  const [draftApp, setDraftApp] = useState<TenancyApplication | null>(null);
  const [confirmMismatchApp, setConfirmMismatchApp] =
    useState<TenancyApplication | null>(null);
  const [statusBusyId, setStatusBusyId] = useState<string | null>(null);

  const {
    data: applications = [],
    isLoading: loading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.landlordApplications,
    queryFn: async () => {
      const token = await getRequiredAccessToken(
        "Session expired. Sign in again to review applicants."
      );
      return fetchLandlordApplications(token);
    },
  });

  const error =
    mutationError ??
    (queryError instanceof Error ? queryError.message : null);

  const loadApplications = useCallback(async () => {
    setMutationError(null);
    await refetch();
    void queryClient.invalidateQueries({
      queryKey: queryKeys.landlordPendingActions,
    });
  }, [queryClient, refetch]);

  const propertyOptions = useMemo(() => {
    const map = new Map<string, string>();
    for (const app of applications) {
      if (app.property) {
        map.set(app.property.id, app.property.title);
      }
    }
    return Array.from(map.entries());
  }, [applications]);

  const filteredApplications = useMemo(() => {
    return applications.filter((app) => {
      if (
        selectedPropertyId !== "all" &&
        app.property_id !== selectedPropertyId
      ) {
        return false;
      }
      if (statusTab === "active") {
        return app.status === "submitted" || app.status === "verifying_docs";
      }
      if (statusTab === "shortlisted") return app.status === "shortlisted";
      if (statusTab === "accepted") return app.status === "accepted";
      if (statusTab === "closed") {
        return app.status === "rejected" || app.status === "withdrawn";
      }
      return true;
    });
  }, [applications, selectedPropertyId, statusTab]);

  const inspectedApp = useMemo(
    () => applications.find((a) => a.id === inspectAppId) ?? null,
    [applications, inspectAppId]
  );

  async function handleStatusChange(
    app: TenancyApplication,
    nextStatus: "shortlisted" | "accepted" | "rejected",
    confirmMismatch = false
  ): Promise<TenancyApplication | null> {
    setStatusBusyId(app.id);
    setMutationError(null);
    setActionBanner(null);

    try {
      const token = await getRequiredAccessToken("Session expired. Sign in again.");
      const updated = await updateApplicationStatus(
        token,
        app.id,
        { status: nextStatus, confirm_mismatch: confirmMismatch }
      );
      queryClient.setQueryData<TenancyApplication[]>(
        queryKeys.landlordApplications,
        (prev) => (prev ?? []).map((item) => (item.id === updated.id ? updated : item))
      );
      void queryClient.invalidateQueries({
        queryKey: queryKeys.landlordPendingActions,
      });

      if (nextStatus === "accepted") {
        setActionBanner(
          `${app.applicant?.full_name || "Applicant"} accepted for ${
            app.property?.title || "this listing"
          }. Verified CNIC details and both witnesses are ready for ${
            app.intended_months
          }-month lease drafting.`
        );
      } else if (nextStatus === "shortlisted") {
        setActionBanner(
          `${app.applicant?.full_name || "Applicant"} moved to Shortlisted.`
        );
      } else {
        setActionBanner(
          `${app.applicant?.full_name || "Applicant"} application declined.`
        );
      }
      return updated;
    } catch (err) {
      setMutationError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not update application status."
      );
      return null;
    } finally {
      setStatusBusyId(null);
    }
  }

  function handleRequestAccept(app: TenancyApplication) {
    if (app.score_breakdown?.hard_mismatch && app.status !== "accepted") {
      setConfirmMismatchApp(app);
      return;
    }
    setDraftApp(app);
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
            Applicant screening &amp; CNIC verification
          </h1>
          <p className="text-sm text-muted-foreground">
            Review applicant details and verify their CNIC before approving.
          </p>
        </div>
        <Link
          href="/landlord/properties"
          className="rounded-md border border-border bg-card px-3.5 py-2 text-sm font-medium text-foreground hover:bg-muted"
        >
          Manage listings
        </Link>
      </header>

      {/* Filter & Status Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-1 rounded-xl bg-card p-1 ring-1 ring-border shadow-xs" role="tablist">
          {STATUS_TABS.map((tab) => {
            const active = statusTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setStatusTab(tab.key)}
                className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition-all ${
                  active
                    ? "bg-brand-gradient text-white shadow-glow"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {propertyOptions.length > 1 && (
          <div>
            <label className="sr-only" htmlFor="property-filter">
              Filter by property
            </label>
            <select
              id="property-filter"
              value={selectedPropertyId}
              onChange={(e) => setSelectedPropertyId(e.target.value)}
              className="rounded-md border border-input bg-card px-3 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
            >
              <option value="all">All properties ({applications.length})</option>
              {propertyOptions.map(([id, title]) => (
                <option key={id} value={id}>
                  {title}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {actionBanner && (
        <div className="flex items-start gap-2.5 rounded-md border border-transparent bg-[var(--primary-soft)] px-4 py-3 text-sm text-primary">
          <CheckCircle2
            className="h-4 w-4 shrink-0 mt-0.5"
            aria-hidden="true"
          />
          <span>{actionBanner}</span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-border bg-card shadow-xs p-10 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading applicants across your listings...</span>
        </div>
      ) : filteredApplications.length === 0 ? (
        <section className="rounded-xl border border-border bg-card shadow-xs p-10 space-y-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-border bg-background text-primary">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1 max-w-[56ch]">
            <h2 className="font-heading text-base font-semibold text-foreground">
              {applications.length === 0
                ? "No applicants yet"
                : "No applicants match this filter"}
            </h2>
            <p className="text-sm text-muted-foreground">
              {applications.length === 0
                ? "Publish an active property listing so tenants can apply with their 2 witnesses and NADRA CNIC."
                : "Switch status tabs or select All properties to view your remaining applicants."}
            </p>
          </div>
          {applications.length === 0 && (
            <Link
              href="/landlord/properties"
              className="inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
            >
              Review active listings
            </Link>
          )}
        </section>
      ) : (
        <div className="space-y-4">
          {filteredApplications.map((app) => {
            const rent = app.property?.rent_amount ?? 0;
            const rti = describeRentToIncome(rent, app.monthly_income);
            const breakdown = app.score_breakdown || {};
            const { label: cnicLabel, tone: cnicTone } =
              resolveCnicReadiness(app);
            const busy = statusBusyId === app.id;
            const hasLinkedLease = Boolean(app.lease_id);

            return (
              <article
                key={app.id}
                className="rounded-xl border border-border bg-card shadow-xs p-5 sm:p-6 space-y-4"
              >
                {/* Top Row: Applicant Identity + Muted Advisory Tie-Breaker Stamp */}
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-start gap-3.5 min-w-0">
                  <span
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white shadow-sm ${
                      ["bg-gradient-to-br from-blue-500 to-indigo-500", "bg-gradient-to-br from-emerald-500 to-teal-500", "bg-gradient-to-br from-violet-500 to-fuchsia-500", "bg-gradient-to-br from-amber-400 to-orange-500"][
                        (app.applicant?.full_name || "A").charCodeAt(0) % 4
                      ]
                    }`}
                    aria-hidden="true"
                  >
                    {(app.applicant?.full_name || "Applicant")
                      .split(/\s+/)
                      .slice(0, 2)
                      .map((part) => part[0]?.toUpperCase())
                      .join("")}
                  </span>
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-heading text-lg font-semibold text-foreground">
                        {app.applicant?.full_name || "Applicant"}
                      </h2>
                      <ApplicationStatusChip status={app.status} />
                    </div>

                    <p className="text-xs text-muted-foreground">
                      {app.property?.title || "Listing"}
                      {app.property?.area_name
                        ? ` — ${app.property.area_name}, ${app.property.city_name}`
                        : ""}
                    </p>

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground pt-0.5">
                      <span>
                        {getIncomeSourceLabel(app.income_source)}
                        {app.employer_or_institution
                          ? ` at ${app.employer_or_institution}`
                          : ""}
                      </span>
                      <span className="inline-flex items-center gap-1 tabular-nums">
                        <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                        Move-in {app.move_in_date} ({app.intended_months} mo)
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Users className="h-3.5 w-3.5" aria-hidden="true" />
                        {getOccupancyTypeLabel(app.occupancy_type)} ({app.household_size})
                      </span>
                    </div>
                  </div>
                  </div>

                  {/* Deliberately Muted Advisory Fit Stamp (Low-Potency Tie-Breaker) */}
                  <div className="flex flex-wrap items-center gap-2">
                    {app.property?.jurisdiction && (
                      <JurisdictionSeal
                        jurisdiction={
                          app.property.jurisdiction as LegalJurisdiction
                        }
                      />
                    )}
                    {app.match_score != null && (
                      <div
                        className={`rounded-lg px-3 py-1.5 text-right ${
                          breakdown.hard_mismatch
                            ? "border border-[var(--destructive)]/40 bg-[var(--destructive-soft)]"
                            : "bg-muted/60"
                        }`}
                        title="Guide score only — you can approve or decline any applicant"
                      >
                        <p
                          className={`text-[11px] ${
                            breakdown.hard_mismatch
                              ? "font-semibold text-[var(--destructive-ink)]"
                              : "text-muted-foreground"
                          }`}
                        >
                          {breakdown.hard_mismatch
                            ? "Preference mismatch (capped)"
                            : "Tenant readiness score"}
                        </p>
                        <p
                          className={`text-xs font-medium tabular-nums ${
                            breakdown.hard_mismatch
                              ? "font-bold text-[var(--destructive-ink)]"
                              : "text-muted-foreground"
                          }`}
                        >
                          {app.match_score}/100{" "}
                          <span className="font-normal opacity-80">
                            {breakdown.score_cap_applied
                              ? `(cap ${breakdown.score_cap_applied})`
                              : "(guide only)"}
                          </span>
                        </p>
                      </div>
                    )}
                  </div>
                </div>

                {/* Option A: Prominent Red Hard Mismatch Warning */}
                {breakdown.hard_mismatch && (
                  <div
                    role="alert"
                    className="flex items-start gap-2.5 rounded-lg border border-[var(--destructive)]/40 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
                  >
                    <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="space-y-0.5">
                      <p className="font-semibold">
                        Hard occupancy / gender preference mismatch
                      </p>
                      <p className="leading-relaxed">
                        {breakdown.mismatch_reason ||
                          "Applicant profile conflicts with this listing's Female Only restriction. Score is penalized and capped at 45/100. Explicit confirmation is required if you still choose to accept."}
                      </p>
                    </div>
                  </div>
                )}

                {/* Government Hiring Badge & Treasury Ceiling Summary */}
                {app.is_govt_hiring && (
                  <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[var(--jade)]/30 bg-[var(--jade-soft)]/60 px-3.5 py-2 text-xs text-[var(--jade-ink)]">
                    <Landmark className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span className="font-semibold">Govt Hiring Application (AGPR / Treasury Direct Pay)</span>
                    {app.govt_bps_grade != null && (
                      <span className="rounded bg-card/80 px-2 py-0.5 font-medium tabular-nums">
                        BPS-{app.govt_bps_grade}
                      </span>
                    )}
                    {app.govt_department && <span>· {app.govt_department}</span>}
                    {app.govt_entitlement_ceiling != null && (
                      <span className="font-medium tabular-nums">
                        · Ceiling: {formatPKR(app.govt_entitlement_ceiling)}/mo
                      </span>
                    )}
                  </div>
                )}

                {/* Primary Visual Priority: Factual Readiness Chips */}
                <div className="grid gap-2.5 sm:grid-cols-3">
                  {/* Chip 1: CNIC Verification Readiness */}
                  <div
                    className={`flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 ${cnicTone.box}`}
                  >
                    <cnicTone.Icon
                      className={`h-4 w-4 shrink-0 mt-0.5 ${cnicTone.icon}`}
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <p className={`text-xs font-semibold ${cnicTone.title}`}>
                        {cnicLabel}
                      </p>
                      <p className="text-[11px] text-muted-foreground truncate tabular-nums">
                        {app.applicant?.cnic
                          ? `CNIC ${app.applicant.cnic}`
                          : "Profile CNIC not added"}
                      </p>
                    </div>
                  </div>

                  {/* Chip 2: Rent-to-Income % */}
                  <div
                    className={`rounded-lg border px-3.5 py-2.5 space-y-0.5 ${
                      rti.tone === "positive"
                        ? "border-transparent bg-[var(--primary-soft)]/60"
                        : rti.tone === "neutral"
                          ? "border-transparent bg-muted/60"
                          : "border-transparent bg-[var(--brass-soft)]"
                    }`}
                  >
                    <p className="text-xs font-semibold tabular-nums text-foreground">
                      {rti.percent != null
                        ? `${rti.percent}% of income (${rti.context})`
                        : rti.label}
                    </p>
                    <p className="text-[11px] text-muted-foreground tabular-nums">
                      Monthly income: {formatPKR(app.monthly_income)} / month
                    </p>
                  </div>

                  {/* Chip 3: 2 Witnesses & Occupancy Alignment */}
                  <div className="rounded-lg bg-muted/60 px-3.5 py-2.5">
                    <p className="text-xs font-semibold text-foreground">
                      {app.guarantors.length >= 2
                        ? "2 witnesses ready"
                        : `${app.guarantors.length} witness attached`}
                    </p>
                    <p className="text-[11px] text-muted-foreground truncate">
                      {breakdown.occupancy_note
                        ? breakdown.occupancy_note
                        : "Matches listing occupancy preference"}
                    </p>
                  </div>
                </div>

                {app.additional_notes && (
                  <p className="max-w-[74ch] text-xs leading-relaxed text-muted-foreground border-l-2 border-border pl-3">
                    {app.additional_notes}
                  </p>
                )}

                {/* Action Footer — Always-Enabled Accept CTA */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--divider)] pt-4">
                  <button
                    type="button"
                    onClick={() => setInspectAppId(app.id)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3.5 py-2 text-xs font-medium text-foreground hover:bg-muted"
                  >
                    <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
                    Inspect verification ({app.verifications.length})
                  </button>

                  <div className="flex flex-wrap items-center gap-2">
                    {app.status !== "shortlisted" &&
                      app.status !== "accepted" &&
                      app.status !== "withdrawn" && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void handleStatusChange(app, "shortlisted")
                          }
                          className="rounded-md border border-border bg-card px-3 py-2 text-xs font-medium text-foreground hover:bg-muted disabled:opacity-60"
                        >
                          Shortlist
                        </button>
                      )}

                    {app.status !== "rejected" &&
                      app.status !== "withdrawn" &&
                      app.status !== "accepted" &&
                      !hasLinkedLease && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void handleStatusChange(app, "rejected")
                          }
                          className="rounded-md border border-[var(--destructive)]/30 bg-card px-3 py-2 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)] disabled:opacity-60"
                        >
                          Decline
                        </button>
                      )}

                    {hasLinkedLease ? (
                      <Link
                        href={`/landlord/leases/${app.lease_id}`}
                        className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
                      >
                        {app.lease_status === "active"
                          ? "Open active lease"
                          : "Open lease draft"}
                      </Link>
                    ) : (
                      <button
                        type="button"
                        disabled={busy || app.status === "withdrawn"}
                        onClick={() => handleRequestAccept(app)}
                        className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                      >
                        {busy && (
                          <Loader2
                            className="h-3.5 w-3.5 animate-spin"
                            aria-hidden="true"
                          />
                        )}
                        {app.status === "accepted"
                          ? `Draft ${app.intended_months}-month lease`
                          : `Accept & draft ${app.intended_months}-month lease`}
                      </button>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Signature Side-by-Side Verification Drawer */}
      <VerificationDrawer
        application={inspectedApp}
        onClose={() => setInspectAppId(null)}
        onApplicationRefresh={() => void loadApplications()}
        onAcceptApplication={(app) => {
          setInspectAppId(null);
          handleRequestAccept(app);
        }}
        onChangeStatus={(app, st) => void handleStatusChange(app, st)}
        statusBusyId={statusBusyId}
      />

      {/* Explicit Landlord Confirmation Modal for Hard Preference Mismatch (Option A) */}
      {confirmMismatchApp && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-mismatch-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--navy)]/60 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-[var(--destructive)]/40 bg-card p-6 shadow-xl space-y-4">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--destructive-soft)] text-[var(--destructive-ink)]">
                <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="space-y-1">
                <h2
                  id="confirm-mismatch-title"
                  className="font-heading text-base font-semibold text-foreground"
                >
                  Confirm accepting mismatched applicant?
                </h2>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {confirmMismatchApp.score_breakdown?.mismatch_reason ||
                    "This applicant does not match the listing's Female Only occupancy restriction and has a penalized score capped at 45/100."}
                </p>
              </div>
            </div>

            <div className="rounded-lg bg-[var(--destructive-soft)] px-3.5 py-2.5 text-xs text-[var(--destructive-ink)]">
              Applicant:{" "}
              <strong>{confirmMismatchApp.applicant?.full_name || "Applicant"}</strong>{" "}
              · Score:{" "}
              <strong className="tabular-nums">
                {confirmMismatchApp.match_score ?? 0}/100
              </strong>
            </div>

            <div className="flex items-center justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setConfirmMismatchApp(null)}
                className="rounded-md border border-border bg-card px-3.5 py-2 text-xs font-medium text-foreground hover:bg-muted"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={statusBusyId === confirmMismatchApp.id}
                onClick={async () => {
                  const target = confirmMismatchApp;
                  const updated = await handleStatusChange(target, "accepted", true);
                  if (updated) {
                    setConfirmMismatchApp(null);
                    setDraftApp(updated);
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-md bg-[var(--destructive)] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-60"
              >
                {statusBusyId === confirmMismatchApp.id && (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                Confirm &amp; accept applicant
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Dynamic-Term Lease Draft Modal */}
      <DraftLeaseModal
        application={draftApp}
        onClose={() => setDraftApp(null)}
        onCreated={(lease) => {
          setDraftApp(null);
          router.push(`/landlord/leases/${lease.id}`);
        }}
      />
    </div>
  );
}

function resolveCnicReadiness(app: TenancyApplication) {
  const cnicDocs = app.verifications.filter(
    (v) => v.document_type === "cnic_front" || v.document_type === "cnic_back"
  );
  const front = cnicDocs.find((v) => v.document_type === "cnic_front");
  const back = cnicDocs.find((v) => v.document_type === "cnic_back");

  if (
    cnicDocs.some(
      (v) => v.status === "rejected" || (v.is_cnic_expired && v.status !== "verified")
    )
  ) {
    return { label: "CNIC Rejected / Expired", tone: getCnicChipTone(0) };
  }
  if (front?.status === "verified" && back?.status === "verified") {
    return { label: "CNIC Verified", tone: getCnicChipTone(25) };
  }
  if (cnicDocs.some((v) => v.status === "flagged")) {
    return { label: "Needs Visual Check", tone: getCnicChipTone(15) };
  }
  if (front?.status === "verified") {
    return { label: "CNIC Front Verified · Back Pending", tone: getCnicChipTone(12) };
  }
  if (back?.status === "verified") {
    return { label: "CNIC Back Verified · Front Pending", tone: getCnicChipTone(12) };
  }
  return { label: "CNIC Pending Upload", tone: getCnicChipTone(12) };
}

function getCnicChipTone(verificationPts?: number) {
  if (verificationPts === 25) {
    return {
      Icon: CheckCircle2,
      box: "border-transparent bg-[var(--primary-soft)]",
      icon: "text-primary",
      title: "text-primary",
    };
  }
  if (verificationPts === 15) {
    return {
      Icon: AlertTriangle,
      box: "border-transparent bg-[var(--brass-soft)]",
      icon: "text-[var(--brass)]",
      title: "text-[var(--brass-ink)]",
    };
  }
  if (verificationPts === 0) {
    return {
      Icon: ShieldAlert,
      box: "border-transparent bg-[var(--destructive-soft)]",
      icon: "text-[var(--destructive-ink)]",
      title: "text-[var(--destructive-ink)]",
    };
  }
  return {
    Icon: Clock,
    box: "border-transparent bg-muted/60",
    icon: "text-muted-foreground",
    title: "text-foreground",
  };
}

function ApplicationStatusChip({ status }: { status: ApplicationStatus }) {
  const styles: Record<ApplicationStatus, string> = {
    submitted: "border-border bg-background text-muted-foreground",
    verifying_docs: "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
    shortlisted: "border-transparent bg-[var(--primary-soft)] text-primary",
    accepted: "border-primary bg-primary text-white",
    rejected: "border-transparent bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
    withdrawn: "border-border bg-background text-muted-foreground",
  };

  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${styles[status]}`}
    >
      {getApplicationStatusLabel(status)}
    </span>
  );
}
