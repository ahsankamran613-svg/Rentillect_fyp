"use client";

/**
 * Rentillect — Jurisdiction Compliance Audit Panel (Phase 5C / Module 6)
 *
 * Displays the Statutory Health Dossier strip, severity filters, and
 * hairline-divided clause findings grounded strictly in 2-stage retrieved
 * Pakistani rent statutes. Clicking any clause reference highlights that exact
 * clause inside the sticky Anonymized Clause Inspector.
 */

import { useEffect, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Eye,
  Loader2,
  RefreshCw,
  Scale,
} from "lucide-react";

import { RAGPipelineProgress } from "./RAGPipelineProgress";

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
  const [gaugeAnimated, setGaugeAnimated] = useState(false);

  const targetScore = auditResponse
    ? Math.max(0, Math.min(100, auditResponse.audit.health_score))
    : 0;

  useEffect(() => {
    if (!auditResponse) {
      setGaugeAnimated(false);
      return;
    }
    const raf = window.requestAnimationFrame(() => setGaugeAnimated(true));
    return () => window.cancelAnimationFrame(raf);
  }, [auditResponse, targetScore]);

  if (!auditResponse) {
    return (
      <section className="rounded-xl border border-border bg-white shadow-[var(--shadow-card)] overflow-hidden">
        <div className="p-6 space-y-5">
          <div className="flex items-start gap-3.5">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--ai)]/25 bg-[var(--ai-soft)] text-[var(--ai)]">
              <Scale className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h3 className="font-heading text-base font-semibold text-foreground">
                Statutory compliance audit
              </h3>
              <p className="text-sm text-muted-foreground max-w-[62ch] leading-relaxed">
                Reviews every clause in this agreement against{" "}
                <strong className="font-medium text-foreground">{statuteName}</strong>{" "}
                to flag unlawful terms before disputes arise.
              </p>
            </div>
          </div>

          <div className="grid gap-px rounded-lg border border-border bg-border sm:grid-cols-3 overflow-hidden">
            <div className="bg-background px-3.5 py-3 space-y-0.5">
              <p className="text-xs font-medium text-foreground">Rent &amp; increments</p>
              <p className="text-[11px] text-muted-foreground leading-snug">
                Checks annual escalation caps and late penalty clauses.
              </p>
            </div>
            <div className="bg-background px-3.5 py-3 space-y-0.5">
              <p className="text-xs font-medium text-foreground">Utilities &amp; eviction</p>
              <p className="text-[11px] text-muted-foreground leading-snug">
                Flags illegal meter cutoffs and summary eviction terms.
              </p>
            </div>
            <div className="bg-background px-3.5 py-3 space-y-0.5">
              <p className="text-xs font-medium text-foreground">Notice &amp; deposit</p>
              <p className="text-[11px] text-muted-foreground leading-snug">
                Verifies vacate notice periods and deposit refund rules.
              </p>
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
            >
              {error}
            </div>
          )}

          {running && (
            <RAGPipelineProgress mode="audit" statuteName={statuteName} />
          )}

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              disabled={!hasSourcePdf || running}
              onClick={() => void onRunAudit(false)}
              className="inline-flex items-center gap-2 rounded-md bg-[var(--ai)] px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-[var(--ai-ink)] disabled:opacity-50"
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
        </div>
      </section>
    );
  }

  const { audit } = auditResponse;
  const overallMeta = AUDIT_OVERALL_META[audit.overall_status];
  const counts = summarizeFindings(audit.findings);
  const clampedScore = Math.max(0, Math.min(100, audit.health_score));
  const ringRadius = 27;
  const ringCircumference = 2 * Math.PI * ringRadius;
  const ringOffset = ringCircumference * (1 - (gaugeAnimated ? clampedScore : 0) / 100);
  const ringStrokeVar =
    audit.overall_status === "compliant"
      ? "var(--jade)"
      : audit.overall_status === "needs_review"
        ? "var(--brass)"
        : "var(--destructive)";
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

      {running && (
        <RAGPipelineProgress mode="audit" statuteName={statuteName} />
      )}

      {/* Statutory Health Dossier Strip with Precision SVG Radial Gauge */}
      <section className="rounded-xl border border-border bg-white shadow-[var(--shadow-card)] overflow-hidden">
        <div className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-4 min-w-0 flex-1">
              <div
                className="relative flex h-[68px] w-[68px] shrink-0 items-center justify-center"
                aria-label={`Compliance health score ${clampedScore} out of 100`}
              >
                <svg className="h-[68px] w-[68px] -rotate-90" viewBox="0 0 68 68">
                  <circle
                    cx="34"
                    cy="34"
                    r={ringRadius}
                    fill="none"
                    stroke="var(--divider)"
                    strokeWidth="5"
                  />
                  <circle
                    cx="34"
                    cy="34"
                    r={ringRadius}
                    fill="none"
                    stroke={ringStrokeVar}
                    strokeWidth="5"
                    strokeLinecap="round"
                    strokeDasharray={ringCircumference}
                    strokeDashoffset={ringOffset}
                    className="transition-[stroke-dashoffset] duration-700 ease-out"
                  />
                </svg>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span
                    className={`font-heading text-lg font-bold tabular-nums leading-none ${overallMeta.scoreClass}`}
                  >
                    {clampedScore}
                  </span>
                  <span className="text-[10px] tabular-nums text-muted-foreground mt-0.5">
                    / 100
                  </span>
                </div>
              </div>

              <div className="space-y-1.5 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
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

                <p className="text-sm text-muted-foreground max-w-[62ch] leading-relaxed">
                  {audit.executive_summary}
                </p>
              </div>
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
        </div>

        {/* Hairline Severity Tally Strip */}
        <div className="grid grid-cols-3 gap-px border-t border-border bg-border">
          <div className="bg-background px-4 py-3 flex items-center justify-between border-t-2 border-t-[var(--destructive)]/70">
            <span className="text-xs text-muted-foreground">Violations</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--destructive-ink)]">
              {counts.violations}
            </span>
          </div>
          <div className="bg-background px-4 py-3 flex items-center justify-between border-t-2 border-t-[var(--brass)]/70">
            <span className="text-xs text-muted-foreground">Warnings</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--brass-ink)]">
              {counts.warnings}
            </span>
          </div>
          <div className="bg-background px-4 py-3 flex items-center justify-between border-t-2 border-t-[var(--jade)]/70">
            <span className="text-xs text-muted-foreground">Compliant</span>
            <span className="font-heading text-sm font-semibold tabular-nums text-[var(--jade)]">
              {counts.compliant}
            </span>
          </div>
        </div>
      </section>

      {/* Hairline-Divided Clause Findings Ledger */}
      <section className="rounded-xl border border-border bg-white shadow-[var(--shadow-card)] overflow-hidden">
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
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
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

                      <span className="font-mono text-xs font-semibold text-foreground">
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
                        className="inline-flex items-center gap-1 rounded-md border border-[var(--ai)]/30 bg-[var(--ai-soft)]/70 px-2.5 py-1 text-[11px] font-medium text-[var(--ai-ink)] hover:bg-[var(--ai-soft)]"
                      >
                        <Eye className="h-3 w-3" aria-hidden="true" />
                        Inspect Clause {clauseNum}
                      </button>
                    )}
                  </div>

                  {finding.clause_excerpt && (
                    <blockquote className="rounded-md border border-[var(--divider)] bg-background px-3.5 py-2.5 text-xs italic leading-relaxed text-muted-foreground">
                      &ldquo;{finding.clause_excerpt}&rdquo;
                    </blockquote>
                  )}

                  <div className="space-y-2 text-xs leading-relaxed max-w-[68ch]">
                    <p className="text-foreground">{finding.explanation}</p>
                    <div className="rounded-md border border-[var(--ai)]/20 bg-[var(--ai-soft)]/50 px-3 py-2 text-[var(--ai-ink)]">
                      <span className="font-semibold">Recommended action:</span>{" "}
                      {finding.recommendation}
                    </div>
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
