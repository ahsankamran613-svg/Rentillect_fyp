"use client";

/**
 * Rentillect — Tenant Workspace Overview (Phase 1 / Module 1)
 *
 * Displays the tenant's identity readiness, activity counters, and quick access
 * to complete CNIC details or unlock dual-role Landlord mode.
 */

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  Building2,
  Calendar,
  CheckCircle2,
  FileText,
  MessageSquare,
  Receipt,
  Wrench,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { fetchLeases, formatPKR } from "@/lib/api";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import { formatLeaseDate, LEASE_STATUS_META } from "@/lib/leaseMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import { useAuthStore } from "@/stores/useAuthStore";

export default function TenantDashboardPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

  const { data: leases = [] } = useQuery({
    queryKey: queryKeys.leases("tenant"),
    queryFn: async () => {
      const token = await getRequiredAccessToken();
      return fetchLeases(token, "tenant");
    },
    staleTime: 45 * 1000,
  });

  const primaryLease =
    leases.find((l) => l.status === "active") ?? leases[0] ?? null;

  const profileReady = Boolean(
    profile?.cnic && profile?.phone && profile?.permanent_address
  );

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Tenant workspace
          </h1>
          <p className="text-sm text-muted-foreground">
            Welcome back, {profile?.full_name || "Tenant"}. Track your rental
            applications, CNIC verification, and current rent agreement.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {summary.active_leases_count > 0 && (
            <Link
              href="/tenant/lease"
              className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
            >
              <FileText className="h-4 w-4" aria-hidden="true" />
              Open my lease
            </Link>
          )}
          <Link
            href="/tenant/applications"
            className="rounded-md border border-input bg-white px-3.5 py-2 text-sm font-medium text-foreground hover:bg-background"
          >
            My applications
          </Link>
          <Link
            href="/properties"
            className={`rounded-md px-4 py-2 text-sm font-medium ${
              summary.active_leases_count > 0
                ? "border border-input bg-white text-foreground hover:bg-background"
                : "bg-primary text-white hover:bg-[var(--primary-hover)]"
            }`}
          >
            Browse listings
          </Link>
        </div>
      </header>

      {!profileReady ? (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[var(--brass)]/35 bg-[var(--brass-soft)] p-5">
          <div className="flex items-start gap-3">
            <AlertTriangle
              className="h-5 w-5 text-[var(--brass)] mt-0.5 shrink-0"
              aria-hidden="true"
            />
            <div className="space-y-0.5">
              <h2 className="font-heading text-sm font-semibold text-[var(--brass-ink)]">
                Complete your CNIC &amp; contact details
              </h2>
              <p className="text-sm text-[var(--brass-ink)]">
                Add your 13-digit CNIC, father or husband’s name, and permanent
                address so your rental forms fill in automatically.
              </p>
            </div>
          </div>
          <Link
            href="/profile"
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
          >
            Complete profile
          </Link>
        </section>
      ) : (
        <section className="flex items-center gap-2.5 rounded-xl border border-[var(--jade)]/30 bg-[var(--jade-soft)] px-4 py-3 text-sm text-[var(--jade-ink)]">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--jade)]" aria-hidden="true" />
          <span>
            Profile details complete (CNIC{" "}
            <span className="font-mono tabular-nums font-medium">{profile?.cnic}</span>).
          </span>
        </section>
      )}

      <section className="grid gap-px bg-border border border-border rounded-xl overflow-hidden shadow-xs sm:grid-cols-3">
        <Link
          href="/tenant/applications"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-primary hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Submitted applications</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.applications_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-primary group-hover:underline">
              View <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </Link>
        <Link
          href="/tenant/lease"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-[var(--jade)] hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Active leases</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.active_leases_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--jade)] group-hover:underline">
              {summary.active_leases_count > 0 ? "Open lease" : "View"}{" "}
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </Link>
        <Link
          href="/tenant/chat"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-[var(--brass)] hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Open mediation / help cases</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.open_disputes_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--brass-ink)] group-hover:underline">
              <MessageSquare className="h-3 w-3" aria-hidden="true" />
              View in chat
            </span>
          </div>
        </Link>
      </section>

      {/* Active Tenancy Command Card */}
      {primaryLease ? (
        <section className="rounded-xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
          <div className="h-1 bg-[var(--navy)]" aria-hidden="true" />
          <div className="p-5 sm:p-6 grid gap-5 lg:grid-cols-12 items-center">
            {/* Property Thumbnail */}
            <div className="lg:col-span-4 relative aspect-[16/10] w-full overflow-hidden rounded-lg border border-border bg-muted">
              {primaryLease.property?.cover_image_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={optimizeCloudinaryUrl(
                    primaryLease.property.cover_image_url,
                    { width: 640, height: 400, crop: "fill" }
                  )}
                  alt={primaryLease.property.title}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                  <Building2 className="h-7 w-7" aria-hidden="true" />
                </div>
              )}
              <span
                className={`absolute left-2.5 top-2.5 rounded-md border px-2 py-0.5 text-[11px] font-medium shadow-xs ${
                  LEASE_STATUS_META[primaryLease.status].badgeClass
                }`}
              >
                {LEASE_STATUS_META[primaryLease.status].label}
              </span>
            </div>

            {/* Tenancy Details + Compliance Progress */}
            <div className="lg:col-span-8 space-y-4 min-w-0">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1 min-w-0">
                  <h2 className="font-heading text-lg font-semibold text-foreground truncate">
                    {primaryLease.property?.title || "Active Residential Lease"}
                  </h2>
                  <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                    <span>
                      {primaryLease.property?.area_name},{" "}
                      {primaryLease.property?.city_name}
                    </span>
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Calendar className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                      {formatLeaseDate(primaryLease.start_date)} –{" "}
                      {formatLeaseDate(primaryLease.end_date)}
                    </span>
                  </p>
                </div>
                <JurisdictionSeal jurisdiction={primaryLease.jurisdiction} />
              </div>

              <div className="grid gap-3 sm:grid-cols-3 rounded-lg border border-border bg-background/80 p-3.5">
                <div>
                  <p className="text-[11px] text-muted-foreground">Monthly rent</p>
                  <p className="font-heading text-base font-semibold tabular-nums text-foreground">
                    {formatPKR(primaryLease.monthly_rent)}
                  </p>
                  <p className="text-[11px] text-muted-foreground tabular-nums">
                    Due Day {primaryLease.payment_due_day} monthly
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-muted-foreground">Security deposit held</p>
                  <p className="font-heading text-base font-semibold tabular-nums text-foreground">
                    {formatPKR(primaryLease.security_deposit)}
                  </p>
                  <p className="text-[11px] text-muted-foreground">
                    Landlord: {primaryLease.landlord?.full_name || "Verified"}
                  </p>
                </div>
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-muted-foreground">Legal checklist</span>
                    <span className="font-semibold tabular-nums text-[var(--jade)]">
                      {primaryLease.compliance_completed}/{primaryLease.compliance_total}
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                    <div
                      className="h-full rounded-full bg-[var(--jade)]"
                      style={{
                        width: `${
                          primaryLease.compliance_total > 0
                            ? Math.round(
                                (primaryLease.compliance_completed /
                                  primaryLease.compliance_total) *
                                  100
                              )
                            : 0
                        }%`,
                      }}
                    />
                  </div>
                  <p className="text-[11px] text-muted-foreground">
                    Statutory filing progress
                  </p>
                </div>
              </div>

              {/* 1-Click Quick-Launch Tiles */}
              <div className="grid gap-2 sm:grid-cols-4">
                <Link
                  href="/tenant/lease?tab=ai"
                  className="group flex items-center justify-between gap-2 rounded-lg border border-[var(--ai)]/30 bg-[var(--ai-soft)]/70 px-3 py-2.5 text-xs font-semibold text-[var(--ai-ink)] hover:border-[var(--ai)] hover:bg-[var(--ai-soft)]"
                >
                  <span className="inline-flex items-center gap-1.5 truncate">
                    <BrainCircuit className="h-3.5 w-3.5 shrink-0 text-[var(--ai)]" aria-hidden="true" />
                    Smart Lease AI
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>
                <Link
                  href="/tenant/lease?tab=payments"
                  className="group flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2.5 text-xs font-medium text-foreground hover:border-primary/40 hover:bg-[var(--primary-soft)]/60 hover:text-primary"
                >
                  <span className="inline-flex items-center gap-1.5 truncate">
                    <Receipt className="h-3.5 w-3.5 shrink-0 text-[var(--jade)]" aria-hidden="true" />
                    Rent &amp; Slips
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>
                <Link
                  href="/tenant/lease?tab=maintenance"
                  className="group flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2.5 text-xs font-medium text-foreground hover:border-primary/40 hover:bg-[var(--primary-soft)]/60 hover:text-primary"
                >
                  <span className="inline-flex items-center gap-1.5 truncate">
                    <Wrench className="h-3.5 w-3.5 shrink-0 text-[var(--brass)]" aria-hidden="true" />
                    Repairs
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>
                <Link
                  href="/tenant/chat"
                  className="group flex items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 py-2.5 text-xs font-medium text-foreground hover:border-primary/40 hover:bg-[var(--primary-soft)]/60 hover:text-primary"
                >
                  <span className="inline-flex items-center gap-1.5 truncate">
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
                    Messages
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </section>
      ) : (
        <section className="rounded-xl border border-border bg-card p-6 shadow-xs flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1 max-w-xl">
            <h2 className="font-heading text-base font-semibold text-foreground">
              Explore verified listings across 6 Pakistani cities
            </h2>
            <p className="text-sm text-muted-foreground">
              Browse 50+ residential listings on the interactive map with automatic
              provincial &amp; Cantonment Board rent-law tagging.
            </p>
          </div>
          <Link
            href="/properties"
            className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-xs hover:bg-[var(--primary-hover)]"
          >
            Browse map listings
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </section>
      )}
    </div>
  );
}
