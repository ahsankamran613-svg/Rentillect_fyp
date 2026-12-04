"use client";

/**
 * Rentillect — Tenant Workspace Overview (Phase 1 / Module 1)
 *
 * Displays the tenant's identity readiness, activity counters, and quick access
 * to complete CNIC details or unlock dual-role Landlord mode.
 */

import Link from "next/link";
import { AlertTriangle, ArrowRight, CheckCircle2, FileText, MessageSquare } from "lucide-react";
import { useAuthStore } from "@/stores/useAuthStore";

export default function TenantDashboardPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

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
    </div>
  );
}
