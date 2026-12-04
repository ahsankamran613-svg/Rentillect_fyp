"use client";

/**
 * Rentillect — Tenant Applications & CNIC Verification Tracker (Phase 3 / Modules 3 & 4)
 *
 * Displays every tenancy application submitted by the tenant with the 4-stage
 * Pipeline Rail (`Submitted -> Verifying docs -> Shortlisted -> Accepted`),
 * inline CNIC/income VerificationUploader, witness summary, and withdraw control.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  Calendar,
  ChevronDown,
  ChevronUp,
  Loader2,
  MapPin,
  ShieldCheck,
  Users,
} from "lucide-react";

import { ApplicationPipelineRail } from "@/components/applications/ApplicationPipelineRail";
import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { VerificationUploader } from "@/components/verification/VerificationUploader";
import {
  ApiError,
  fetchMyApplications,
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
import type { LegalJurisdiction, TenancyApplication } from "@/types";

export default function TenantApplicationsPage() {
  const queryClient = useQueryClient();
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);

  const {
    data: applications = [],
    isLoading: loading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.myApplications,
    queryFn: async () => {
      const token = await getRequiredAccessToken(
        "Session expired. Sign in again to view your applications."
      );
      return fetchMyApplications(token);
    },
  });

  const error =
    mutationError ??
    (queryError instanceof Error ? queryError.message : null);

  // Auto-expand uploader for active applications still needing CNIC verification
  useEffect(() => {
    if (applications.length === 0) return;
    setExpandedIds((prev) => {
      const next = { ...prev };
      let changed = false;
      for (const app of applications) {
        if (next[app.id] === undefined) {
          const cnicDone =
            app.verifications.filter(
              (v) =>
                (v.document_type === "cnic_front" ||
                  v.document_type === "cnic_back") &&
                v.status === "verified"
            ).length === 2;
          const isOpen =
            app.status === "submitted" || app.status === "verifying_docs";
          next[app.id] = isOpen && !cnicDone;
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [applications]);

  const loadApplications = useCallback(async () => {
    setMutationError(null);
    await refetch();
  }, [refetch]);

  async function handleWithdraw(app: TenancyApplication) {
    setWithdrawingId(app.id);
    setMutationError(null);
    try {
      const token = await getRequiredAccessToken("Session expired. Sign in again.");
      const updated = await updateApplicationStatus(
        token,
        app.id,
        { status: "withdrawn" }
      );
      queryClient.setQueryData<TenancyApplication[]>(
        queryKeys.myApplications,
        (prev) => (prev ?? []).map((item) => (item.id === updated.id ? updated : item))
      );
    } catch (err) {
      setMutationError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not withdraw this application."
      );
    } finally {
      setWithdrawingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            My tenancy applications
          </h1>
          <p className="text-sm text-muted-foreground">
            Track application stages, upload NADRA Smart CNIC photos, and keep
            your witness details ready for lease drafting.
          </p>
        </div>
        <Link
          href="/properties"
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
        >
          Browse listings
        </Link>
      </header>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2.5 rounded-lg border border-border bg-white p-10 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading your applications...</span>
        </div>
      ) : applications.length === 0 ? (
        <section className="rounded-lg border border-border bg-white p-10 text-left space-y-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-border bg-background text-primary">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1 max-w-[56ch]">
            <h2 className="font-heading text-base font-semibold text-foreground">
              No tenancy applications yet
            </h2>
            <p className="text-sm text-muted-foreground">
              Explore verified Pakistani rental properties, submit your
              household and two witness details, and verify your NADRA CNIC in
              minutes.
            </p>
          </div>
          <Link
            href="/properties"
            className="inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
          >
            Browse available properties
          </Link>
        </section>
      ) : (
        <div className="space-y-5">
          {applications.map((app) => {
            const expanded = Boolean(expandedIds[app.id]);
            const canWithdraw =
              app.status === "submitted" ||
              app.status === "verifying_docs" ||
              app.status === "shortlisted";
            const canUpload =
              app.status !== "withdrawn" && app.status !== "rejected";
            const rti = describeRentToIncome(
              app.property?.rent_amount ?? 0,
              app.monthly_income
            );
            const verifiedCount = app.verifications.filter(
              (v) =>
                (v.document_type === "cnic_front" ||
                  v.document_type === "cnic_back") &&
                v.status === "verified"
            ).length;

            return (
              <article
                key={app.id}
                className="rounded-lg border border-border bg-white overflow-hidden"
              >
                {/* Top Summary Header */}
                <div className="p-5 sm:p-6 space-y-5">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded border border-border bg-background px-2 py-0.5 text-xs font-medium text-foreground">
                          {getApplicationStatusLabel(app.status)}
                        </span>
                        {app.property?.jurisdiction && (
                          <JurisdictionSeal
                            jurisdiction={
                              app.property.jurisdiction as LegalJurisdiction
                            }
                          />
                        )}
                      </div>

                      <h2 className="font-heading text-lg font-semibold text-foreground">
                        {app.property ? (
                          <Link
                            href={`/properties/${app.property.id}`}
                            className="hover:text-primary hover:underline"
                          >
                            {app.property.title}
                          </Link>
                        ) : (
                          "Property application"
                        )}
                      </h2>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                        {app.property && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                            {[app.property.area_name, app.property.city_name]
                              .filter(Boolean)
                              .join(", ")}
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 tabular-nums">
                          <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                          Move-in {app.move_in_date} ({app.intended_months} months)
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Users className="h-3.5 w-3.5" aria-hidden="true" />
                          {getOccupancyTypeLabel(app.occupancy_type)} ({app.household_size})
                        </span>
                      </div>
                    </div>

                    {app.property && (
                      <div className="text-left sm:text-right">
                        <p className="font-heading text-lg font-semibold tabular-nums text-primary">
                          {formatPKR(app.property.rent_amount)}
                          <span className="text-xs font-normal text-muted-foreground"> / month</span>
                        </p>
                        <p className="text-xs text-muted-foreground tabular-nums">
                          {rti.label} ({getIncomeSourceLabel(app.income_source)})
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Signature 4-Stage Pipeline Rail */}
                  <div className="rounded-md border border-[var(--divider)] bg-background p-4">
                    <ApplicationPipelineRail status={app.status} />
                  </div>

                  {/* Readiness Facts & Action Strip */}
                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 font-medium ${
                          verifiedCount === 2
                            ? "border-primary/25 bg-[var(--primary-soft)] text-primary"
                            : "border-border bg-background text-muted-foreground"
                        }`}
                      >
                        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                        {verifiedCount === 2
                          ? "CNIC Verified (2/2 sides)"
                          : verifiedCount === 1
                            ? "CNIC 1/2 sides verified"
                            : app.score_breakdown?.verification_label &&
                                app.score_breakdown.verification_label !== "CNIC Verified"
                              ? app.score_breakdown.verification_label
                              : "CNIC photos pending upload"}
                      </span>
                      <span className="rounded border border-border bg-background px-2.5 py-1 text-muted-foreground">
                        {app.guarantors.length} witnesses attached
                      </span>
                      {app.status === "accepted" && (
                        <Link
                          href="/tenant/lease"
                          className="rounded border border-primary bg-primary px-2.5 py-1 font-medium text-white hover:bg-[var(--primary-hover)]"
                        >
                          Accepted — open lease
                        </Link>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5">
                      {canWithdraw && (
                        <button
                          type="button"
                          disabled={withdrawingId === app.id}
                          onClick={() => void handleWithdraw(app)}
                          className="rounded-md border border-input bg-white px-3 py-1.5 text-xs font-medium text-muted-foreground hover:border-[var(--destructive)]/40 hover:text-[var(--destructive-ink)] disabled:opacity-60"
                        >
                          {withdrawingId === app.id
                            ? "Withdrawing..."
                            : "Withdraw application"}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedIds((prev) => ({
                            ...prev,
                            [app.id]: !expanded,
                          }))
                        }
                        className="inline-flex items-center gap-1.5 rounded-md border border-primary bg-white px-3 py-1.5 text-xs font-medium text-primary hover:bg-[var(--primary-soft)]"
                      >
                        {expanded ? (
                          <>
                            Hide documents
                            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                          </>
                        ) : (
                          <>
                            {canUpload ? "Upload & view documents" : "View documents"}
                            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </div>

                {/* Expandable Verification Uploader + Witnesses Drawer */}
                {expanded && (
                  <div className="border-t border-border bg-background p-5 sm:p-6 space-y-5">
                    <div className="space-y-1">
                      <h3 className="font-heading text-sm font-semibold text-foreground">
                        NADRA CNIC &amp; income verification
                      </h3>
                      <p className="text-xs text-muted-foreground">
                        Upload clear photos of both sides of your Smart CNIC.
                        Blurry or flash-glared photos are caught immediately
                        before verification.
                      </p>
                    </div>

                    <VerificationUploader
                      applicationId={app.id}
                      initialVerifications={app.verifications}
                      disabled={!canUpload}
                      onVerificationComplete={() => {
                        void loadApplications();
                      }}
                    />

                    {app.review_notes && (
                      <div className="rounded-md border border-border bg-white px-4 py-3 text-xs text-muted-foreground">
                        <span className="font-semibold text-foreground">
                          Landlord note:{" "}
                        </span>
                        {app.review_notes}
                      </div>
                    )}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
