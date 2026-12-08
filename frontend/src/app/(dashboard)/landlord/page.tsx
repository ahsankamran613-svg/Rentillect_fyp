"use client";

/**
 * Rentillect — Landlord Workspace Overview (Phase 1 / Module 1)
 *
 * Displays the landlord's account readiness, summary counters, and quick links
 * to complete Pakistani identity/banking details before listing properties.
 */

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  Building2,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquare,
  Receipt,
  UserCheck,
  Wrench,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { fetchLandlordPendingActions, fetchLeases, formatPKR } from "@/lib/api";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import { LEASE_STATUS_META } from "@/lib/leaseMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import { useAuthStore } from "@/stores/useAuthStore";

export default function LandlordDashboardPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

  const { data: pendingData, isLoading: loadingActions } = useQuery({
    queryKey: queryKeys.landlordPendingActions,
    queryFn: async () => {
      const token = await getRequiredAccessToken();
      return fetchLandlordPendingActions(token);
    },
    staleTime: 45 * 1000,
  });

  const { data: landlordLeases = [] } = useQuery({
    queryKey: queryKeys.leases("landlord"),
    queryFn: async () => {
      const token = await getRequiredAccessToken();
      return fetchLeases(token, "landlord");
    },
    staleTime: 45 * 1000,
  });

  const actionItems = pendingData?.items ?? [];
  const activeRentRoll = landlordLeases
    .filter((l) => l.status === "active")
    .reduce((sum, l) => sum + Number(l.monthly_rent || 0), 0);

  const profileReady = Boolean(
    profile?.cnic && profile?.phone && profile?.permanent_address
  );

  return (
    <div className="space-y-8">
      <header className="relative overflow-hidden rounded-2xl kashi-navy-surface px-6 py-7 sm:px-8 sm:py-8 text-white shadow-[0_20px_40px_-24px_rgba(49,46,129,0.6)]">
        <div className="pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-fuchsia-400/20 blur-3xl" aria-hidden="true" />
        <div className="relative flex flex-wrap items-end justify-between gap-5">
        <div className="space-y-1.5">
          <p className="text-sm font-medium text-indigo-200">
            Welcome back, {profile?.full_name || "Landlord"}
          </p>
          <h1 className="font-heading text-2xl sm:text-3xl font-semibold text-white">
            Landlord workspace
          </h1>
          <p className="text-sm text-indigo-100/85 max-w-xl">
            Manage your properties, review tenant applications, and keep rent
            agreements compliant.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/landlord/applications"
            className="rounded-lg px-3.5 py-2 text-sm font-medium text-indigo-100 hover:bg-white/10 hover:text-white"
          >
            Review applicants
          </Link>
          <Link
            href="/landlord/properties"
            className="rounded-lg border border-white/20 bg-white/10 px-3.5 py-2 text-sm font-medium text-white backdrop-blur hover:bg-white/20"
          >
            View properties
          </Link>
          <Link
            href="/landlord/properties/new"
            className="rounded-lg bg-white px-4 py-2 text-sm font-medium text-[var(--navy)] shadow-sm hover:bg-indigo-50"
          >
            Add property
          </Link>
        </div>
        </div>
      </header>

      {!profileReady ? (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl bg-[var(--brass-soft)] p-5">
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
            className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            Complete profile
          </Link>
        </section>
      ) : (
        <p className="inline-flex items-center gap-2 rounded-full bg-[var(--jade-soft)] px-3 py-1 text-xs text-[var(--jade-ink)]">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[var(--jade)]" aria-hidden="true" />
          <span>
            Profile details complete (CNIC{" "}
            <span className="font-mono tabular-nums font-medium">{profile?.cnic}</span>).
          </span>
        </p>
      )}

      <section className="grid gap-4 sm:grid-cols-3">
        {[
          {
            href: "/landlord/properties",
            label: "Listed properties",
            value: summary.properties_count,
            cta: "Manage",
            icon: Building2,
            tone: "text-primary",
            tile: "bg-[var(--primary-soft)]",
            bar: "from-blue-500 to-indigo-500",
          },
          {
            href: "/landlord/leases",
            label: "Active leases",
            value: summary.active_leases_count,
            cta: "Open",
            icon: FileText,
            tone: "text-[var(--jade)]",
            tile: "bg-[var(--jade-soft)]",
            bar: "from-emerald-500 to-teal-500",
          },
          {
            href: "/landlord/chat",
            label: "Open mediation / help cases",
            value: summary.open_disputes_count,
            cta: "View in chat",
            icon: MessageSquare,
            tone: "text-[var(--brass)]",
            tile: "bg-[var(--brass-soft)]",
            bar: "from-amber-400 to-orange-500",
          },
        ].map((stat) => {
          const StatIcon = stat.icon;
          return (
            <Link
              key={stat.href}
              href={stat.href}
              className="group relative overflow-hidden rounded-xl border border-border bg-card p-5 shadow-xs transition-all hover:-translate-y-0.5 hover:shadow-[var(--shadow-card-hover)]"
            >
              <span
                className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${stat.bar}`}
                aria-hidden="true"
              />
              <div className="flex items-center justify-between">
                <p className="text-sm text-muted-foreground">{stat.label}</p>
                <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${stat.tile}`}>
                  <StatIcon className={`h-4 w-4 ${stat.tone}`} aria-hidden="true" />
                </span>
              </div>
              <p className="mt-2 font-heading text-3xl font-semibold tabular-nums text-foreground">
                {stat.value}
              </p>
              <span className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-muted-foreground group-hover:text-foreground">
                {stat.cta} <ArrowRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </span>
            </Link>
          );
        })}
      </section>

      {/* Portfolio Lease Snapshot Strip */}
      {landlordLeases.length > 0 && (
        <section className="rounded-xl border border-border bg-card shadow-xs overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--divider)] px-5 py-3.5">
            <div>
              <h2 className="font-heading text-sm font-semibold text-foreground">
                Active &amp; draft rental agreements
              </h2>
              <p className="text-xs text-muted-foreground">
                Jump straight into Smart Lease AI audits, compliance checklists, or rent ledgers.
              </p>
            </div>
            {activeRentRoll > 0 && (
              <div className="text-right">
                <p className="text-[11px] text-muted-foreground">Active monthly rent roll</p>
                <p className="font-heading text-sm font-semibold tabular-nums text-[var(--jade)]">
                  {formatPKR(activeRentRoll)} / month
                </p>
              </div>
            )}
          </div>

          <div className="divide-y divide-[var(--divider)]">
            {landlordLeases.slice(0, 3).map((lease) => {
              const statusMeta = LEASE_STATUS_META[lease.status];
              return (
                <div
                  key={lease.id}
                  className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-background/60 transition-colors"
                >
                  <div className="flex items-center gap-3.5 min-w-0 flex-1">
                    <div className="h-12 w-16 shrink-0 overflow-hidden rounded-md border border-transparent bg-muted">
                      {lease.property?.cover_image_url ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={optimizeCloudinaryUrl(
                            lease.property.cover_image_url,
                            { width: 200, height: 150, crop: "fill" }
                          )}
                          alt={lease.property.title}
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                          <Building2 className="h-4 w-4" aria-hidden="true" />
                        </div>
                      )}
                    </div>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          href={`/landlord/leases/${lease.id}`}
                          className="font-heading text-sm font-semibold text-foreground hover:text-primary truncate"
                        >
                          {lease.property?.title || "Residential Lease"}
                        </Link>
                        <span
                          className={`rounded-full border px-1.5 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
                        >
                          {statusMeta.label}
                        </span>
                        <JurisdictionSeal jurisdiction={lease.jurisdiction} />
                      </div>
                      <p className="text-xs text-muted-foreground tabular-nums">
                        Tenant: <strong className="font-medium text-foreground">{lease.tenant?.full_name || "Tenant"}</strong>{" "}
                        · {formatPKR(lease.monthly_rent)}/mo · Legal checklist{" "}
                        {lease.compliance_completed}/{lease.compliance_total}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <Link
                      href={`/landlord/leases/${lease.id}?tab=ai`}
                      className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-[var(--ai-ink)] hover:bg-[var(--ai-soft)]"
                    >
                      <BrainCircuit className="h-3.5 w-3.5 text-[var(--ai)]" aria-hidden="true" />
                      Smart Lease AI
                    </Link>
                    <Link
                      href={`/landlord/leases/${lease.id}`}
                      className="inline-flex items-center gap-1 rounded-md border border-input bg-card px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
                    >
                      Open
                      <ArrowRight className="h-3 w-3" aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Actionable Pending Queue */}
      <section className="rounded-xl border border-border bg-card shadow-xs overflow-hidden">
        <div className="flex items-center justify-between gap-3 border-b border-[var(--divider)] px-5 py-3.5">
          <div>
            <h2 className="font-heading text-sm font-semibold text-foreground">
              Pending items needing your attention
            </h2>
            <p className="text-xs text-muted-foreground">
              Pending tenant applications, rent slips to confirm, and repair requests.
            </p>
          </div>
          {!loadingActions && (
            <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium tabular-nums text-muted-foreground">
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
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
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
