"use client";

/**
 * Rentillect — Unified Lease Workspace (Phase 4 / Module 5)
 *
 * Shared by `/landlord/leases/[id]` and `/tenant/lease`. Opens with the
 * signature Deed Folio Header (asymmetric property/party dossier + statutory
 * seal + compliance progress rail) followed by the 5-tab lifecycle workspace:
 *   1. Agreement & Vault (M4)
 *   2. Jurisdiction Compliance Checklist (M4)
 *   3. Smart Lease AI (M5 slot)
 *   4. Rent & Handover (M6 slot)
 *   5. Maintenance (M6 slot)
 */

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  ArrowLeft,
  BrainCircuit,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Loader2,
  MessageSquare,
  Receipt,
  Wrench,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { formatPKR } from "@/lib/api";
import {
  formatLeaseDate,
  LEASE_STATUS_META,
} from "@/lib/leaseMeta";
import { formatPropertyLocation } from "@/lib/propertyMeta";
import type { LeaseDetail } from "@/types";
import { LeaseAgreementVaultTab } from "./LeaseAgreementVaultTab";

function LeaseTabSkeleton({ label }: { label: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 rounded-xl border border-border bg-card shadow-xs p-10 text-sm text-muted-foreground">
      <Loader2 className="h-4 w-4 animate-spin text-primary" />
      <span>{label}</span>
    </div>
  );
}

const ComplianceChecklistTab = dynamic(
  () => import("./ComplianceChecklistTab").then((m) => m.ComplianceChecklistTab),
  { loading: () => <LeaseTabSkeleton label="Loading compliance checklist..." /> }
);

const SmartLeaseAITab = dynamic(
  () =>
    import("@/components/lease-ai/SmartLeaseAITab").then(
      (m) => m.SmartLeaseAITab
    ),
  { loading: () => <LeaseTabSkeleton label="Loading Smart Lease AI..." /> }
);

const RentHandoverTab = dynamic(
  () =>
    import("@/components/payments/RentHandoverTab").then(
      (m) => m.RentHandoverTab
    ),
  { loading: () => <LeaseTabSkeleton label="Loading rent & handover ledger..." /> }
);

const MaintenanceTab = dynamic(
  () =>
    import("@/components/maintenance/MaintenanceTab").then(
      (m) => m.MaintenanceTab
    ),
  { loading: () => <LeaseTabSkeleton label="Loading maintenance dispatch..." /> }
);

type WorkspaceTab =
  | "agreement"
  | "compliance"
  | "ai"
  | "payments"
  | "maintenance";

interface LeaseWorkspaceProps {
  lease: LeaseDetail;
  currentUserId: string;
  backHref?: string;
  backLabel?: string;
  onRefresh: () => Promise<void>;
}

export function LeaseWorkspace({
  lease,
  currentUserId,
  backHref,
  backLabel,
  onRefresh,
}: LeaseWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("agreement");
  const [banner, setBanner] = useState<string | null>(null);

  // Sync deep-link tab query param (used by clickable Chat event cards)
  useEffect(() => {
    if (typeof window === "undefined") return;
    const raw = new URLSearchParams(window.location.search).get("tab");
    if (
      raw === "agreement" ||
      raw === "compliance" ||
      raw === "ai" ||
      raw === "payments" ||
      raw === "maintenance"
    ) {
      setActiveTab(raw);
    }
  }, []);

  const isLandlord = lease.landlord_id === currentUserId;
  const statusMeta = LEASE_STATUS_META[lease.status];
  const compliancePct =
    lease.compliance_total > 0
      ? Math.round((lease.compliance_completed / lease.compliance_total) * 100)
      : 0;
  const deedRef = `DEED-${lease.jurisdiction.slice(0, 3).toUpperCase()}-${lease.id.slice(0, 6).toUpperCase()}`;

  const journeySteps: Array<{
    label: string;
    detail: string;
    state: "done" | "current" | "upcoming";
    tab: WorkspaceTab;
  }> = [
    {
      label: "CNIC Verified",
      detail: "Parties matched",
      state: "done",
      tab: "agreement",
    },
    {
      label: "Kiraya Nama",
      detail: lease.signed_pdf_path ? "Signed copy" : "Draft review",
      state: lease.signed_pdf_path ? "done" : "current",
      tab: "agreement",
    },
    {
      label: "Legal Filing",
      detail: `${lease.compliance_completed}/${lease.compliance_total} steps`,
      state:
        lease.compliance_total > 0 &&
        lease.compliance_completed >= lease.compliance_total
          ? "done"
          : lease.signed_pdf_path
            ? "current"
            : "upcoming",
      tab: "compliance",
    },
    {
      label: "Rent Ledger",
      detail:
        lease.payments_count > 0
          ? `${lease.payments_count} months`
          : "Awaiting activation",
      state:
        lease.status === "active"
          ? "current"
          : lease.status === "renewed" || lease.status === "expired"
            ? "done"
            : "upcoming",
      tab: "payments",
    },
    {
      label: "Settlement",
      detail:
        lease.status === "renewed" || lease.status === "expired"
          ? "Ready / closed"
          : "End of term",
      state:
        lease.status === "renewed" || lease.status === "expired"
          ? "done"
          : "upcoming",
      tab: "payments",
    },
  ];

  const tabs: Array<{
    key: WorkspaceTab;
    label: string;
    icon: typeof FileText;
    badge?: string;
  }> = [
    {
      key: "agreement",
      label: "Agreement & Vault",
      icon: FileText,
      badge: String(lease.vault_documents.length),
    },
    {
      key: "compliance",
      label: "Compliance Checklist",
      icon: ClipboardCheck,
      badge: `${lease.compliance_completed}/${lease.compliance_total}`,
    },
    {
      key: "ai",
      label: "Smart Lease AI",
      icon: BrainCircuit,
      badge: "AI",
    },
    {
      key: "payments",
      label: "Rent & Handover",
      icon: Receipt,
      badge: lease.payments_count > 0 ? String(lease.payments_count) : undefined,
    },
    {
      key: "maintenance",
      label: "Maintenance",
      icon: Wrench,
    },
  ];

  return (
    <div className="space-y-6">
      {backHref && (
        <div>
          <Link
            href={backHref}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            {backLabel || "Back to leases"}
          </Link>
        </div>
      )}

      {/* Signature Anchor: Notarized Deed Folio Header */}
      <section className="rounded-xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
        {/* Double Hairline Civic Navy + Burnished Brass Deed Rule */}
        <div className="h-1 bg-[var(--navy)]" aria-hidden="true" />
        <div className="h-[2px] bg-[var(--brass)]/75" aria-hidden="true" />

        <div className="p-6 grid gap-6 lg:grid-cols-12 items-start">
          {/* Left 8 Columns: Lease Identity & Parties */}
          <div className="lg:col-span-8 space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-[var(--navy)]/20 bg-[var(--navy)]/5 px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums text-[var(--navy)]">
                {deedRef}
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
              >
                {statusMeta.label}
              </span>
              <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-medium tabular-nums text-foreground">
                {lease.duration_months}-month term
              </span>
              {lease.requires_sub_registrar && (
                <span className="rounded border border-transparent bg-[var(--brass-soft)] px-2 py-0.5 text-xs font-medium text-[var(--brass-ink)]">
                  Sub-Registrar required
                </span>
              )}
            </div>

            <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
              {lease.property?.title || "Residential Lease"}
            </h1>

            <p className="text-sm text-muted-foreground">
              {formatPropertyLocation(
                lease.property?.street_address,
                lease.property?.area_name,
                lease.property?.city_name
              )}
            </p>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 pt-1 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5 tabular-nums">
                <Calendar className="h-3.5 w-3.5 text-primary" />
                {formatLeaseDate(lease.start_date)} to{" "}
                {formatLeaseDate(lease.end_date)}
              </span>
              <span>
                Landlord:{" "}
                <strong className="font-medium text-foreground">
                  {lease.landlord?.full_name || "Landlord"}
                </strong>
              </span>
              <span>
                Tenant:{" "}
                <strong className="font-medium text-foreground">
                  {lease.tenant?.full_name || "Tenant"}
                </strong>
              </span>
            </div>
          </div>

          {/* Right 4 Columns: Statutory Seal & Compliance Progress Meter */}
          <div className="lg:col-span-4 space-y-3 lg:border-l lg:border-[var(--divider)] lg:pl-6">
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Applicable rent law</p>
              <JurisdictionSeal jurisdiction={lease.jurisdiction} />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Legal checklist</span>
                <span className="font-semibold tabular-nums text-[var(--jade)]">
                  {lease.compliance_completed} of {lease.compliance_total} done
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                <div
                  className="h-full rounded-full bg-[var(--jade)] transition-all"
                  style={{ width: `${compliancePct}%` }}
                />
              </div>
            </div>

            <Link
              href={`/${isLandlord ? "landlord" : "tenant"}/chat${lease.chat_room_id ? `?room=${encodeURIComponent(lease.chat_room_id)}` : ""}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-input bg-card px-3 py-1.5 text-xs font-medium text-foreground shadow-xs hover:border-primary hover:text-primary"
            >
              <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
              Open messages
            </Link>
          </div>
        </div>

        {/* 5-Stage Horizontal Tenancy Journey Ribbon */}
        <div className="border-t border-[var(--divider)] bg-card px-5 py-3">
          <ol
            aria-label="Tenancy lifecycle progress"
            className="grid grid-cols-2 gap-2 sm:grid-cols-5"
          >
            {journeySteps.map((step, idx) => (
              <li key={step.label}>
                <button
                  type="button"
                  onClick={() => setActiveTab(step.tab)}
                  className="group flex w-full items-center gap-2 rounded-lg border border-transparent px-2 py-1.5 text-left transition-colors hover:border-border hover:bg-background"
                >
                  <span
                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full font-mono text-[11px] font-semibold tabular-nums ${
                      step.state === "done"
                        ? "bg-[var(--jade)] text-white"
                        : step.state === "current"
                          ? "bg-primary text-white ring-2 ring-primary/20"
                          : "border border-transparent bg-muted text-muted-foreground"
                    }`}
                  >
                    {step.state === "done" ? "✓" : idx + 1}
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-[11px] font-semibold text-foreground group-hover:text-primary">
                      {step.label}
                    </span>
                    <span className="block truncate text-[11px] tabular-nums text-muted-foreground">
                      {step.detail}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </div>

        {/* Hairline Financial Ledger Strip */}
        <div className="grid gap-px bg-border border-t border-border sm:grid-cols-4">
          <div className="bg-background px-5 py-3">
            <p className="text-xs text-muted-foreground">Monthly rent</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              {formatPKR(lease.monthly_rent)}{" "}
              <span className="text-xs font-normal text-muted-foreground">/ month</span>
            </p>
          </div>
          <div className="bg-background px-5 py-3">
            <p className="text-xs text-muted-foreground">Security deposit</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              {formatPKR(lease.security_deposit)}
            </p>
          </div>
          <div className="bg-background px-5 py-3">
            <p className="text-xs text-muted-foreground">Rent due date</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              Day {lease.payment_due_day} monthly
            </p>
          </div>
          <div className="bg-background px-5 py-3">
            <p className="text-xs text-muted-foreground">Notice &amp; yearly increase</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              {lease.notice_period_days}-day notice · +{lease.annual_increment_pct}%
            </p>
          </div>
        </div>
      </section>

      {banner && (
        <div className="flex items-start gap-2.5 rounded-lg border border-transparent bg-[var(--jade-soft)] px-4 py-3 text-sm text-[var(--jade-ink)]">
          <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-[var(--jade)]" aria-hidden="true" />
          <span>{banner}</span>
        </div>
      )}

      {/* Architectural 5-Tab Navigation Bar */}
      <div
        className="flex flex-wrap sm:flex-nowrap gap-1 overflow-x-auto no-scrollbar border-b border-border"
        role="tablist"
        aria-label="Lease workspace sections"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          const isAiTab = tab.key === "ai";
          return (
            <button
              key={tab.key}
              id={`lease-tab-${tab.key}`}
              type="button"
              role="tab"
              aria-selected={active}
              aria-controls={`lease-panel-${tab.key}`}
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2.5 text-xs font-medium transition-colors ${
                active
                  ? isAiTab
                    ? "border-transparent bg-[var(--ai-soft)]/50 text-[var(--ai-ink)] rounded-t-md"
                    : "border-primary text-primary"
                  : isAiTab
                    ? "border-transparent text-foreground hover:bg-[var(--ai-soft)]/35 hover:text-[var(--ai-ink)] rounded-t-md"
                    : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              <Icon
                className={`h-3.5 w-3.5 ${isAiTab ? "text-[var(--ai)]" : ""}`}
                aria-hidden="true"
              />
              <span>{tab.label}</span>
              {tab.badge && (
                <span
                  className={`rounded px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${
                    isAiTab
                      ? active
                        ? "bg-[var(--ai)] text-white"
                        : "bg-[var(--ai-soft)] text-[var(--ai-ink)] border border-[var(--ai)]/25"
                      : active
                        ? "bg-[var(--primary-soft)] text-primary"
                        : "bg-muted text-muted-foreground"
                  }`}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Active Tab Surface */}
      <div
        role="tabpanel"
        id={`lease-panel-${activeTab}`}
        aria-labelledby={`lease-tab-${activeTab}`}
      >
        {activeTab === "agreement" && (
          <LeaseAgreementVaultTab
            lease={lease}
            currentUserId={currentUserId}
            isLandlord={isLandlord}
            onRefresh={onRefresh}
            onBanner={setBanner}
            onOpenAiTab={() => setActiveTab("ai")}
          />
        )}

        {activeTab === "compliance" && (
          <ComplianceChecklistTab
            lease={lease}
            onRefresh={onRefresh}
            onBanner={setBanner}
          />
        )}

        {activeTab === "ai" && (
          <SmartLeaseAITab lease={lease} onBanner={setBanner} />
        )}

        {activeTab === "payments" && (
          <RentHandoverTab
            lease={lease}
            currentUserId={currentUserId}
            isLandlord={isLandlord}
            onRefreshLease={onRefresh}
            onBanner={setBanner}
          />
        )}

        {activeTab === "maintenance" && (
          <MaintenanceTab
            lease={lease}
            isLandlord={isLandlord}
            onBanner={setBanner}
          />
        )}
      </div>
    </div>
  );
}
