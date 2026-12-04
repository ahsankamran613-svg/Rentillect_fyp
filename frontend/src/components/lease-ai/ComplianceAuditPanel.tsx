"use client";

/**
 * Rentillect — Jurisdiction Compliance Audit Panel (Phase 5C / Module 6)
 *
 * Displays the Statutory Health Dossier strip, severity filters, and
 * hairline-divided clause findings grounded strictly in 2-stage retrieved
 * Pakistani rent statutes. Clicking any clause reference highlights that exact
 * clause inside the sticky Anonymized Clause Inspector.
 */

import { useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Eye,
  Loader2,
  RefreshCw,
  Scale,
} from "lucide-react";

import {
  AUDIT_OVERALL_META,
  extractClauseIndex,
  FINDING_STATUS_META,
  formatStatuteSection,
  summarizeFindings,
} from "@/lib/leaseAiMeta";
import type { AuditFindingStatus, LeaseAuditResponse } from "@/types";

interface ComplianceAuditPanelProps {
  auditResponse: LeaseAuditResponse | null;
  statuteName: string;
  hasSourcePdf: boolean;
  running: boolean;
  error: string | null;
  onRunAudit: (forceRefresh: boolean) => Promise<void>;
  onInspectClause: (clauseIndex: number) => void;
}

type SeverityFilter = "all" | AuditFindingStatus;

export function ComplianceAuditPanel({
  auditResponse,
  statuteName,
  hasSourcePdf,
  running,
  error,
  onRunAudit,
  onInspectClause,
}: ComplianceAuditPanelProps) {
  const [filter, setFilter] = useState<SeverityFilter>("all");

  if (!auditResponse) {
    return (
      <section className="rounded-lg border border-border bg-white p-6 space-y-4">
        <div className="space-y-1.5">
          <h3 className="font-heading text-base font-semibold text-foreground">
            Run legal check on this agreement
          </h3>
          <p className="text-sm text-muted-foreground max-w-[66ch] leading-relaxed">
            Checks every rent, notice, utility, and eviction section in this
            agreement against{" "}
            <strong className="font-medium text-foreground">{statuteName}</strong>{" "}
            and Pakistani rental rules.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
          >
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={!hasSourcePdf || running}
            onClick={() => void onRunAudit(false)}
            className="inline-flex items-center gap-2 rounded-md bg-[var(--ai)] px-4 py-2 text-xs font-medium text-white hover:bg-[var(--ai-ink)] disabled:opacity-50"
          >
            {running ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {running ? "Auditing clauses against statutes..." : "Run compliance audit"}
          </button>

          {!hasSourcePdf && (
            <span className="text-xs text-muted-foreground">
              Attach a draft or signed lease PDF first in Agreement &amp; Vault.
            </span>
          )}
        </div>
      </section>
    );
  }

  const { audit } = auditResponse;
  const overallMeta = AUDIT_OVERALL_META[audit.overall_status];
  const counts = summarizeFindings(audit.findings);
  const filteredFindings =
    filter === "all"
      ? audit.findings
      : audit.findings.filter((item) => item.status === filter);

  const filterOptions: Array<{
    key: SeverityFilter;
    label: string;
    count: number;
  }> = [
    { key: "all", label: "All findings", count: audit.findings.length },
    { key: "violation", label: "Violations", count: counts.violations },
    { key: "warning", label: "Warnings", count: counts.warnings },
    { key: "compliant", label: "Compliant", count: counts.compliant },
  ];

  return (
    <div className="space-y-4">
      {error && (
        <div
          role="alert"
          className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {/* Statutory Health Dossier Strip */}
      <section className="rounded-lg border border-border bg-white overflow-hidden">
        <div className="p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <span
                  className={`font-heading text-3xl font-bold tabular-nums leading-none ${overallMeta.scoreClass}`}
                >
                  {audit.health_score}
                  <span className="text-base font-medium text-muted-foreground">
                    /100
                  </span>
                </span>
                <span
                  className={`rounded border px-2 py-0.5 text-xs font-medium ${overallMeta.badgeClass}`}
                >
                  {overallMeta.label}
                </span>
                {auditResponse.cached && (
                  <span className="rounded border border-border bg-background px-2 py-0.5 text-[11px] text-muted-foreground">
                    Saved check
                  </span>
                )}
              </div>

              <p className="text-sm text-muted-foreground max-w-[66ch] leading-relaxed pt-1">
                {audit.executive_summary}
              </p>
            </div>

            <button
              type="button"
              disabled={running}
              onClick={() => void onRunAudit(true)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-input bg-white px-3 py-1.5 text-xs font-medium text-foreground hover:bg-background disabled:opacity-50"
            >
              {running ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {running ? "Auditing..." : "Re-run audit"}
            </button>
          </div>

          <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${overallMeta.barClass}`}
              style={{ width: `${Math.max(4, Math.min(100, audit.health_score))}%` }}
            />
          </div>
        </div>

        {/* Hairline Severity Tally Strip */}
        <div className="grid grid-cols-3 gap-px border-t border-border bg-border">
          <div className="bg-background px-4 py-2.5 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">Violations</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--destructive-ink)]">
              {counts.violations}
            </span>
          </div>
          <div className="bg-background px-4 py-2.5 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">Warnings</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--brass-ink)]">
              {counts.warnings}
            </span>
          </div>
          <div className="bg-background px-4 py-2.5 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">Compliant</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--jade)]">
              {counts.compliant}
            </span>
          </div>
        </div>
      </section>

      {/* Hairline-Divided Clause Findings Ledger */}
      <section className="rounded-lg border border-border bg-white overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-background px-5 py-3">
          <h3 className="font-heading text-sm font-semibold text-foreground">
            Section-by-section legal check
          </h3>

          <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by issue type">
            {filterOptions.map((opt) => {
              const active = filter === opt.key;
              return (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setFilter(opt.key)}
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "bg-[var(--ai)] text-white"
                      : "text-muted-foreground hover:bg-white hover:text-foreground"
                  }`}
                >
                  {opt.label}{" "}
                  <span className="tabular-nums opacity-80">({opt.count})</span>
                </button>
              );
            })}
          </div>
        </div>

        {filteredFindings.length === 0 ? (
          <div className="p-6 text-center text-xs text-muted-foreground">
            No findings in this category. Switch to &ldquo;All findings&rdquo; to
            review the full legal audit.
          </div>
        ) : (
          <ul className="divide-y divide-[var(--divider)]">
            {filteredFindings.map((finding, idx) => {
              const statusMeta = FINDING_STATUS_META[finding.status];
              const clauseNum = extractClauseIndex(finding.clause_ref);

              return (
                <li
                  key={`${finding.clause_ref}-${finding.section_number}-${idx}`}
                  className={`border-l-[3px] px-5 py-4 space-y-3 ${statusMeta.borderAccentClass}`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
                      >
                        {finding.status === "violation" ? (
                          <AlertOctagon className="h-3 w-3" aria-hidden="true" />
                        ) : finding.status === "warning" ? (
                          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        )}
                        {statusMeta.label}
                      </span>

                      <span className="text-xs font-semibold text-foreground">
                        {finding.clause_ref}
                      </span>

                      <span className="rounded border border-border bg-background px-2 py-0.5 text-[11px] text-muted-foreground">
                        {finding.statute_name}
                        {formatStatuteSection(finding.section_number)
                          ? ` (${formatStatuteSection(finding.section_number)})`
                          : ""}
                      </span>
                    </div>

                    {clauseNum != null && (
                      <button
                        type="button"
                        onClick={() => onInspectClause(clauseNum)}
                        className="inline-flex items-center gap-1 rounded border border-input bg-white px-2.5 py-1 text-[11px] font-medium text-primary hover:bg-[var(--primary-soft)]"
                      >
                        <Eye className="h-3 w-3" aria-hidden="true" />
                        Inspect Clause {clauseNum}
                      </button>
                    )}
                  </div>

                  {finding.clause_excerpt && (
                    <blockquote className="rounded border border-[var(--divider)] bg-background px-3.5 py-2.5 text-xs italic leading-relaxed text-muted-foreground">
                      &ldquo;{finding.clause_excerpt}&rdquo;
                    </blockquote>
                  )}

                  <div className="space-y-1.5 text-xs leading-relaxed max-w-[68ch]">
                    <p className="text-foreground">{finding.explanation}</p>
                    <p className="text-primary">
                      <span className="font-semibold">Recommended action:</span>{" "}
                      {finding.recommendation}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
