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

import { useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  BrainCircuit,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Receipt,
  Wrench,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { formatPKR } from "@/lib/api";
import {
  formatLeaseDate,
  LEASE_STATUS_META,
} from "@/lib/leaseMeta";
import { JURISDICTION_META } from "@/lib/propertyMeta";
import type { LeaseDetail } from "@/types";
import { ComplianceChecklistTab } from "./ComplianceChecklistTab";
import { LeaseAgreementVaultTab } from "./LeaseAgreementVaultTab";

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

  const isLandlord = lease.landlord_id === currentUserId;
  const statusMeta = LEASE_STATUS_META[lease.status];
  const lawMeta = JURISDICTION_META[lease.jurisdiction];
  const compliancePct =
    lease.compliance_total > 0
      ? Math.round((lease.compliance_completed / lease.compliance_total) * 100)
      : 0;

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
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4C5E56] hover:text-[#0F3D2E]"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            {backLabel || "Back to leases"}
          </Link>
        </div>
      )}

      {/* Signature Anchor: Deed Folio Header */}
      <section className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
        <div className="p-6 grid gap-6 lg:grid-cols-12 items-start">
          {/* Left 8 Columns: Lease Identity & Parties */}
          <div className="lg:col-span-8 space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`rounded border px-2 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
              >
                {statusMeta.label}
              </span>
              <span className="rounded border border-[#D5DED8] bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium tabular-nums text-[#13201B]">
                {lease.duration_months}-month term
              </span>
              {lease.requires_sub_registrar && (
                <span className="rounded border border-[#B45309]/35 bg-[#FFFBEB] px-2 py-0.5 text-xs font-medium text-[#92400E]">
                  Sub-Registrar required
                </span>
              )}
            </div>

            <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
              {lease.property?.title || "Residential Lease"}
            </h1>

            <p className="text-sm text-[#4C5E56]">
              {[
                lease.property?.street_address,
                lease.property?.area_name,
                lease.property?.city_name,
              ]
                .filter(Boolean)
                .join(", ") || "Pakistan"}
            </p>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 pt-1 text-xs text-[#3e5048]">
              <span className="inline-flex items-center gap-1.5 tabular-nums">
                <Calendar className="h-3.5 w-3.5 text-[#0F3D2E]" />
                {formatLeaseDate(lease.start_date)} to{" "}
                {formatLeaseDate(lease.end_date)}
              </span>
              <span>
                Landlord:{" "}
                <strong className="font-medium text-[#13201B]">
                  {lease.landlord?.full_name || "Landlord"}
                </strong>
              </span>
              <span>
                Tenant:{" "}
                <strong className="font-medium text-[#13201B]">
                  {lease.tenant?.full_name || "Tenant"}
                </strong>
              </span>
            </div>
          </div>

          {/* Right 4 Columns: Statutory Seal & Compliance Progress Meter */}
          <div className="lg:col-span-4 space-y-3 lg:border-l lg:border-[#E6ECE8] lg:pl-6">
            <div className="space-y-1">
              <p className="text-xs text-[#4C5E56]">Governing statute</p>
              <JurisdictionSeal jurisdiction={lease.jurisdiction} />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="text-[#4C5E56]">Statutory compliance</span>
                <span className="font-semibold tabular-nums text-[#0F3D2E]">
                  {lease.compliance_completed}/{lease.compliance_total} steps
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-[#E6ECE8] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[#0F3D2E] transition-all"
                  style={{ width: `${compliancePct}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Hairline Financial Ledger Strip */}
        <div className="grid gap-px bg-[#D5DED8] border-t border-[#D5DED8] sm:grid-cols-4">
          <div className="bg-[#F7F8F6] px-5 py-3">
            <p className="text-xs text-[#4C5E56]">Monthly rent</p>
            <p className="font-heading text-base font-semibold tabular-nums text-[#13201B]">
              {formatPKR(lease.monthly_rent)}
            </p>
          </div>
          <div className="bg-[#F7F8F6] px-5 py-3">
            <p className="text-xs text-[#4C5E56]">Security deposit</p>
            <p className="font-heading text-base font-semibold tabular-nums text-[#13201B]">
              {formatPKR(lease.security_deposit)}
            </p>
          </div>
          <div className="bg-[#F7F8F6] px-5 py-3">
            <p className="text-xs text-[#4C5E56]">Rent due date</p>
            <p className="font-heading text-base font-semibold tabular-nums text-[#13201B]">
              Day {lease.payment_due_day} monthly
            </p>
          </div>
          <div className="bg-[#F7F8F6] px-5 py-3">
            <p className="text-xs text-[#4C5E56]">Notice &amp; renewal</p>
            <p className="font-heading text-base font-semibold tabular-nums text-[#13201B]">
              {lease.notice_period_days}d / +{lease.annual_increment_pct}%
            </p>
          </div>
        </div>
      </section>

      {banner && (
        <div className="flex items-start gap-2.5 rounded-md border border-[#0F3D2E]/25 bg-[#EDF4F0] px-4 py-3 text-sm text-[#0F3D2E]">
          <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{banner}</span>
        </div>
      )}

      {/* Architectural 5-Tab Navigation Bar */}
      <div
        className="flex flex-wrap gap-1 border-b border-[#D5DED8]"
        role="tablist"
        aria-label="Lease workspace sections"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.key)}
              className={`-mb-px inline-flex items-center gap-2 border-b-2 px-3.5 py-2.5 text-xs font-medium transition-colors ${
                active
                  ? "border-[#0F3D2E] text-[#0F3D2E]"
                  : "border-transparent text-[#4C5E56] hover:text-[#13201B]"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
              {tab.badge && (
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] tabular-nums ${
                    active
                      ? "bg-[#EDF4F0] text-[#0F3D2E]"
                      : "bg-[#EEF2EF] text-[#4C5E56]"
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
      {activeTab === "agreement" && (
        <LeaseAgreementVaultTab
          lease={lease}
          currentUserId={currentUserId}
          isLandlord={isLandlord}
          onRefresh={onRefresh}
          onBanner={setBanner}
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
        <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#0F3D2E]">
            <BrainCircuit className="h-5 w-5" aria-hidden="true" />
            <h2 className="font-heading text-base font-semibold text-[#13201B]">
              Smart Lease AI (Milestone M5)
            </h2>
          </div>
          <p className="text-sm text-[#4C5E56] max-w-[68ch] leading-relaxed">
            Once connected in Phase 5, this workspace audits your signed lease
            against{" "}
            <strong className="font-medium text-[#13201B]">
              {lawMeta.statute}
            </strong>
            , highlights clauses semantically, and answers bilingual English and
            Roman Urdu tenancy questions grounded in your exact agreement.
          </p>
          <p className="text-xs text-[#4C5E56]">
            {lease.signed_pdf_path
              ? "Signed lease PDF is archived and queued for Phase 5 clause ingestion."
              : "Upload the signed E-Stamp lease PDF in Agreement & Vault to prepare this lease for AI clause ingestion."}
          </p>
        </section>
      )}

      {activeTab === "payments" && (
        <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#0F3D2E]">
            <Receipt className="h-5 w-5" aria-hidden="true" />
            <h2 className="font-heading text-base font-semibold text-[#13201B]">
              Rent ledger, utility handover &amp; security settlement (Milestone M6)
            </h2>
          </div>
          <p className="text-sm text-[#4C5E56] max-w-[68ch] leading-relaxed">
            {lease.payments_count > 0
              ? `${lease.payments_count} monthly rent schedule rows (${formatPKR(lease.monthly_rent)}/mo, due Day ${lease.payment_due_day}) are already generated in the database for this ${lease.duration_months}-month lease. Proof slip uploads, official rent receipts, utility meter handovers, and security deposit settlement activate in Phase 6.`
              : `Upload the signed E-Stamp lease PDF to automatically generate all ${lease.duration_months} monthly rent rows for Phase 6 rent tracking.`}
          </p>
        </section>
      )}

      {activeTab === "maintenance" && (
        <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#0F3D2E]">
            <Wrench className="h-5 w-5" aria-hidden="true" />
            <h2 className="font-heading text-base font-semibold text-[#13201B]">
              Autonomous maintenance &amp; repair triage (Milestone M6)
            </h2>
          </div>
          <p className="text-sm text-[#4C5E56] max-w-[68ch] leading-relaxed">
            In Phase 6, repair tickets filed here will cross-check your lease
            clauses and {lawMeta.shortStatute} to determine landlord or tenant
            liability and recommend verified technicians in{" "}
            {lease.property?.area_name || lease.property?.city_name || "your area"}.
          </p>
        </section>
      )}
    </div>
  );
}
