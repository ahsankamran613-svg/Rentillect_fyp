"use client";

/**
 * Rentillect — Landlord Workspace Overview (Phase 1 / Module 1)
 *
 * Displays the landlord's account readiness, summary counters, and quick links
 * to complete Pakistani identity/banking details before listing properties.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Receipt,
  UserCheck,
  Wrench,
} from "lucide-react";

import {
  fetchLandlordApplications,
  fetchLeasePayments,
  fetchLeaseTickets,
  fetchLeases,
  formatPKR,
} from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";

interface ActionItem {
  id: string;
  kind: "application" | "payment" | "repair";
  title: string;
  subtitle: string;
  href: string;
  cta: string;
}

export default function LandlordDashboardPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

  const [actionItems, setActionItems] = useState<ActionItem[]>([]);
  const [loadingActions, setLoadingActions] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadPendingActions() {
      try {
        const {
          data: { session },
        } = await createClient().auth.getSession();
        if (!session?.access_token) return;
        const token = session.access_token;

        const [apps, leases] = await Promise.all([
          fetchLandlordApplications(token).catch(() => []),
          fetchLeases(token, "landlord").catch(() => []),
        ]);

        const items: ActionItem[] = [];

        const pendingApps = apps.filter(
          (a) =>
            a.status === "submitted" ||
            a.status === "verifying_docs" ||
            a.status === "shortlisted"
        );
        for (const app of pendingApps.slice(0, 4)) {
          items.push({
            id: `app-${app.id}`,
            kind: "application",
            title: `${app.applicant?.full_name || "Tenant applicant"} applied for ${app.property?.title || "your property"}`,
            subtitle: `Status: ${app.status.replace("_", " ")} · ${app.verifications.length} document${app.verifications.length === 1 ? "" : "s"} uploaded`,
            href: "/landlord/applications",
            cta: "Review applicant",
          });
        }

        const activeLeases = leases.filter((l) => l.status === "active").slice(0, 3);
        const leaseChecks = await Promise.all(
          activeLeases.map(async (lease) => {
            const [ledger, tickets] = await Promise.all([
              fetchLeasePayments(token, lease.id).catch(() => null),
              fetchLeaseTickets(token, lease.id).catch(() => []),
            ]);
            return { lease, ledger, tickets };
          })
        );

        for (const { lease, ledger, tickets } of leaseChecks) {
          const propName = lease.property?.title || "Active lease";
          if (ledger) {
            const pendingSlips = ledger.payments.filter(
              (p) => p.status === "pending_verification"
            );
            for (const slip of pendingSlips) {
              items.push({
                id: `pay-${slip.id}`,
                kind: "payment",
                title: `Rent slip awaiting verification (${formatPKR(slip.amount)})`,
                subtitle: `${propName} · ${lease.tenant?.full_name || "Tenant"}`,
                href: `/landlord/leases/${lease.id}?tab=payments`,
                cta: "Verify rent slip",
              });
            }
          }
          const pendingRepairs = tickets.filter(
            (t) => t.status === "awaiting_approval"
          );
          for (const ticket of pendingRepairs) {
            items.push({
              id: `rep-${ticket.id}`,
              kind: "repair",
              title: `Repair request awaiting approval`,
              subtitle: `${propName} — ${ticket.description.slice(0, 90)}${ticket.description.length > 90 ? "…" : ""}`,
              href: `/landlord/leases/${lease.id}?tab=maintenance`,
              cta: "Review repair",
            });
          }
        }

        if (active) setActionItems(items);
      } finally {
        if (active) setLoadingActions(false);
      }
    }
    void loadPendingActions();
    return () => {
      active = false;
    };
  }, []);

  const profileReady = Boolean(
    profile?.cnic && profile?.phone && profile?.permanent_address
  );

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Landlord workspace
          </h1>
          <p className="text-sm text-muted-foreground">
            Welcome back, {profile?.full_name || "Landlord"}. Manage your
            properties, review tenant applications, and keep rent agreements
            compliant.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/landlord/applications"
            className="rounded-md border border-input bg-white px-3.5 py-2 text-sm font-medium text-foreground hover:bg-background"
          >
            Review applicants
          </Link>
          <Link
            href="/landlord/properties"
            className="rounded-md border border-input bg-white px-3.5 py-2 text-sm font-medium text-foreground hover:bg-background"
          >
            View properties
          </Link>
          <Link
            href="/landlord/properties/new"
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)]"
          >
            Add property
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
                Complete your CNIC &amp; bank details
              </h2>
              <p className="text-sm text-[var(--brass-ink)]">
                Add your NADRA CNIC, permanent address, and bank IBAN so your
                rental agreements fill in automatically.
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
          href="/landlord/properties"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-primary hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Listed properties</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.properties_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-primary group-hover:underline">
              Manage <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </Link>
        <Link
          href="/landlord/leases"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-[var(--jade)] hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Active leases</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.active_leases_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--jade)] group-hover:underline">
              Open <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </Link>
        <Link
          href="/landlord/chat"
          className="group bg-card p-5 space-y-1.5 border-t-2 border-t-[var(--brass)] hover:bg-background transition-colors"
        >
          <p className="text-xs text-muted-foreground">Open mediation / help cases</p>
          <div className="flex items-baseline justify-between">
            <p className="font-heading text-2xl font-semibold tabular-nums text-foreground">
              {summary.open_disputes_count}
            </p>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--brass-ink)] group-hover:underline">
              View in chat <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </Link>
      </section>

      {/* Actionable Pending Queue */}
      <section className="rounded-xl border border-border bg-card shadow-xs overflow-hidden">
        <div className="flex items-center justify-between gap-3 border-b border-border bg-muted/60 px-5 py-3.5">
          <div>
            <h2 className="font-heading text-sm font-semibold text-foreground">
              Pending items needing your attention
            </h2>
            <p className="text-xs text-muted-foreground">
              Pending tenant applications, rent slips to confirm, and repair requests.
            </p>
          </div>
          {!loadingActions && (
            <span className="rounded-full border border-border bg-card px-2.5 py-0.5 text-xs font-medium tabular-nums text-primary">
              {actionItems.length} pending
            </span>
          )}
        </div>

        {loadingActions ? (
          <div className="flex items-center gap-2.5 px-5 py-6 text-xs text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            <span>Checking pending applications, rent slips, and repairs...</span>
          </div>
        ) : actionItems.length === 0 ? (
          <div className="px-5 py-6 text-sm text-muted-foreground">
            All caught up — no pending applications, rent slips, or repair approvals right now.
          </div>
        ) : (
          <ul className="divide-y divide-[var(--divider)]">
            {actionItems.map((item) => {
              const Icon =
                item.kind === "application"
                  ? UserCheck
                  : item.kind === "payment"
                    ? Receipt
                    : Wrench;
              const iconTone =
                item.kind === "application"
                  ? "bg-[var(--primary-soft)] text-primary"
                  : item.kind === "payment"
                    ? "bg-[var(--jade-soft)] text-[var(--jade)]"
                    : "bg-[var(--brass-soft)] text-[var(--brass)]";
              return (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-background/70"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <span
                      className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${iconTone}`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0 space-y-0.5">
                      <p className="text-sm font-medium text-foreground">
                        {item.title}
                      </p>
                      <p className="text-xs text-muted-foreground line-clamp-1">
                        {item.subtitle}
                      </p>
                    </div>
                  </div>
                  <Link
                    href={item.href}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-primary bg-white px-3 py-1.5 text-xs font-medium text-primary hover:bg-[var(--primary-soft)]"
                  >
                    {item.cta}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
