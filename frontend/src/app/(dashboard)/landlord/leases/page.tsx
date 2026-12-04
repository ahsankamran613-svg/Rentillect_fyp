"use client";

/**
 * Rentillect — Landlord Leases & Compliance Vault Registry (Phase 4 / Module 5)
 *
 * Lists all dynamic-term draft, active, and past leases owned by the landlord
 * in an institutional hairline ledger with governing statute seals and live
 * statutory compliance progress.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Calendar,
  FileText,
  Loader2,
  Users,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { ApiError, fetchLeases, formatPKR } from "@/lib/api";
import { formatLeaseDate, LEASE_STATUS_META } from "@/lib/leaseMeta";
import { createClient } from "@/lib/supabase/client";
import type { LeaseSummary } from "@/types";

type LeaseTab = "all" | "draft" | "active" | "closed";

const LEASE_TABS: Array<{ key: LeaseTab; label: string }> = [
  { key: "all", label: "All leases" },
  { key: "draft", label: "Drafts" },
  { key: "active", label: "Active" },
  { key: "closed", label: "Renewed / closed" },
];

export default function LandlordLeasesPage() {
  const [leases, setLeases] = useState<LeaseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<LeaseTab>("all");

  const loadLeases = useCallback(async () => {
    setError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to view your leases.");
        return;
      }
      const rows = await fetchLeases(session.access_token, "landlord");
      setLeases(rows);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not load lease agreements."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadLeases();
  }, [loadLeases]);

  const filtered = useMemo(() => {
    return leases.filter((lease) => {
      if (tab === "draft") {
        return lease.status === "draft" || lease.status === "pending_signatures";
      }
      if (tab === "active") return lease.status === "active";
      if (tab === "closed") {
        return (
          lease.status === "renewed" ||
          lease.status === "expired" ||
          lease.status === "terminated"
        );
      }
      return true;
    });
  }, [leases, tab]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Agreements &amp; Docs
          </h1>
          <p className="text-sm text-muted-foreground">
            Draft rental agreements, track police &amp; local legal steps, and
            upload signed E-Stamp copies.
          </p>
        </div>
        <Link
          href="/landlord/applications"
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
        >
          Draft from applicants
        </Link>
      </header>

      <div className="flex flex-wrap gap-1 border-b border-border" role="tablist">
        {LEASE_TABS.map((item) => {
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.key)}
              className={`-mb-px border-b-2 px-3.5 py-2.5 text-xs font-medium transition-colors ${
                active
                  ? "border-primary text-primary"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              {item.label}
            </button>
          );
        })}
      </div>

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
          <span>Loading your lease agreements...</span>
        </div>
      ) : filtered.length === 0 ? (
        <section className="rounded-lg border border-border bg-white p-10 space-y-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-border bg-background text-primary">
            <FileText className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1 max-w-[58ch]">
            <h2 className="font-heading text-base font-semibold text-foreground">
              {leases.length === 0
                ? "No leases drafted yet"
                : "No leases match this status filter"}
            </h2>
            <p className="text-sm text-muted-foreground">
              {leases.length === 0
                ? "Accept an applicant from your screening queue to generate a pre-filled dynamic-term Lease PDF and statutory compliance checklist."
                : "Switch tabs above to inspect your other draft or active leases."}
            </p>
          </div>
          {leases.length === 0 && (
            <Link
              href="/landlord/applications"
              className="inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
            >
              Review tenancy applicants
            </Link>
          )}
        </section>
      ) : (
        <section className="rounded-lg border border-border bg-white overflow-hidden divide-y divide-[var(--divider)]">
          {filtered.map((lease) => {
            const statusMeta = LEASE_STATUS_META[lease.status];
            const pct =
              lease.compliance_total > 0
                ? Math.round(
                    (lease.compliance_completed / lease.compliance_total) * 100
                  )
                : 0;

            return (
              <article
                key={lease.id}
                className="p-5 sm:p-6 flex flex-wrap items-center justify-between gap-5 hover:bg-background/60 transition-colors"
              >
                <div className="space-y-2 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded border px-2 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
                    >
                      {statusMeta.label}
                    </span>
                    <JurisdictionSeal jurisdiction={lease.jurisdiction} />
                    {lease.requires_sub_registrar && (
                      <span className="inline-flex items-center gap-1 rounded border border-[var(--brass)]/35 bg-[var(--brass-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--brass-ink)]">
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        12+ mo Sub-Registrar
                      </span>
                    )}
                  </div>

                  <div>
                    <h2 className="font-heading text-base font-semibold text-foreground">
                      {lease.property?.title || "Residential Lease"}
                    </h2>
                    <p className="text-xs text-muted-foreground">
                      {[lease.property?.area_name, lease.property?.city_name]
                        .filter(Boolean)
                        .join(", ")}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1.5">
                      <Users className="h-3.5 w-3.5 text-muted-foreground" />
                      Tenant: {lease.tenant?.full_name || "Tenant"}
                    </span>
                    <span className="inline-flex items-center gap-1.5 tabular-nums">
                      <Calendar className="h-3.5 w-3.5 text-muted-foreground" />
                      {lease.duration_months} months (
                      {formatLeaseDate(lease.start_date)} to{" "}
                      {formatLeaseDate(lease.end_date)})
                    </span>
                    <span className="font-medium tabular-nums text-foreground">
                      {formatPKR(lease.monthly_rent)} / month
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-5 shrink-0">
                  <div className="w-32 space-y-1">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-muted-foreground">Compliance</span>
                      <span className="font-semibold tabular-nums text-primary">
                        {lease.compliance_completed}/{lease.compliance_total}
                      </span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                      <div
                        className="h-full rounded-full bg-primary"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>

                  <Link
                    href={`/landlord/leases/${lease.id}`}
                    className="rounded-md bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)]"
                  >
                    Open workspace
                  </Link>
                </div>
              </article>
            );
          })}
        </section>
      )}
    </div>
  );
}
