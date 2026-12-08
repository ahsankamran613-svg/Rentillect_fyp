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
  Sparkles,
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
      <section className="rounded-xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
        <div className="p-6 space-y-5">
          <div className="flex items-start gap-3.5">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-transparent bg-[var(--ai-soft)] text-[var(--ai)]">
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
              className="rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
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
          className="rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {running && (
        <RAGPipelineProgress mode="audit" statuteName={statuteName} />
      )}

      {/* Statutory Health Dossier Strip with Precision SVG Radial Gauge */}
      <section className="relative rounded-2xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
        <div
          className={`pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full blur-3xl opacity-60 ${
            clampedScore >= 80
              ? "bg-emerald-200"
              : clampedScore >= 60
                ? "bg-amber-200"
                : "bg-rose-200"
          }`}
          aria-hidden="true"
        />
        <div className="relative p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-4 min-w-0 flex-1">
              <div
                className="relative flex h-[88px] w-[88px] shrink-0 items-center justify-center rounded-full bg-card shadow-sm"
                aria-label={`Compliance health score ${clampedScore} out of 100`}
              >
                <svg className="h-[88px] w-[88px] -rotate-90" viewBox="0 0 68 68">
                  <circle
                    cx="34"
                    cy="34"
                    r={ringRadius}
                    fill="none"
                    stroke="var(--divider)"
                    strokeWidth="6"
                  />
                  <circle
                    cx="34"
                    cy="34"
                    r={ringRadius}
                    fill="none"
                    stroke={ringStrokeVar}
                    strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray={ringCircumference}
                    strokeDashoffset={ringOffset}
                    className="transition-[stroke-dashoffset] duration-700 ease-out"
                  />
                </svg>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span
                    className={`font-heading text-2xl font-bold tabular-nums leading-none ${overallMeta.scoreClass}`}
                  >
                    {clampedScore}
                  </span>
                  <span className="text-[11px] tabular-nums text-muted-foreground mt-0.5">
                    / 100
                  </span>
                </div>
              </div>

              <div className="space-y-1.5 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2 py-0.5 text-xs font-medium ${overallMeta.badgeClass}`}
                  >
                    {overallMeta.label}
                  </span>
                  {auditResponse.cached && (
                    <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                      Saved check
                    </span>
                  )}
                </div>

                <p className="text-[15px] text-foreground/80 max-w-[62ch] leading-relaxed">
                  {audit.executive_summary}
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={running}
              onClick={() => void onRunAudit(true)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-ai-gradient px-3.5 py-2 text-xs font-semibold text-white shadow-glow-ai hover:brightness-110 disabled:opacity-50"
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

        {/* Severity tally tiles */}
        <div className="relative grid grid-cols-3 gap-3 px-6 pb-6">
          {[
            { label: "Violations", value: counts.violations, tile: "bg-rose-50 ring-rose-100", num: "text-rose-600", icon: AlertOctagon },
            { label: "Warnings", value: counts.warnings, tile: "bg-amber-50 ring-amber-100", num: "text-amber-600", icon: AlertTriangle },
            { label: "Compliant", value: counts.compliant, tile: "bg-emerald-50 ring-emerald-100", num: "text-emerald-600", icon: CheckCircle2 },
          ].map((t) => {
            const TallyIcon = t.icon;
            return (
              <div key={t.label} className={`rounded-xl px-4 py-3 ring-1 ${t.tile}`}>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-muted-foreground">{t.label}</span>
                  <TallyIcon className={`h-4 w-4 ${t.num}`} aria-hidden="true" />
                </div>
                <p className={`mt-1 font-heading text-2xl font-semibold tabular-nums ${t.num}`}>
                  {t.value}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Hairline-Divided Clause Findings Ledger */}
      <section className="rounded-2xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--divider)] px-5 py-4">
          <h3 className="font-heading text-sm font-semibold text-foreground">
            Section-by-section legal check
          </h3>

          <div className="flex flex-wrap gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Filter by issue type">
            {filterOptions.map((opt) => {
              const active = filter === opt.key;
              return (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setFilter(opt.key)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "bg-card text-[var(--ai-ink)] shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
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
                  className="flex gap-4 px-5 py-5"
                >
                  <span
                    className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
                      finding.status === "violation"
                        ? "bg-rose-100 text-rose-600"
                        : finding.status === "warning"
                          ? "bg-amber-100 text-amber-600"
                          : "bg-emerald-100 text-emerald-600"
                    }`}
                    aria-hidden="true"
                  >
                    {finding.status === "violation" ? (
                      <AlertOctagon className="h-4 w-4" />
                    ) : finding.status === "warning" ? (
                      <AlertTriangle className="h-4 w-4" />
                    ) : (
                      <CheckCircle2 className="h-4 w-4" />
                    )}
                  </span>
                  <div className="min-w-0 flex-1 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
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

                      <span className="font-heading text-sm font-semibold text-foreground">
                        {finding.clause_ref}
                      </span>

                      <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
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
                        className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-semibold text-[var(--ai)] hover:bg-[var(--ai-soft)]"
                      >
                        <Eye className="h-3 w-3" aria-hidden="true" />
                        Inspect Clause {clauseNum}
                      </button>
                    )}
                  </div>

                  {finding.clause_excerpt && (
                    <blockquote className="border-l-2 border-[var(--divider)] pl-3 text-[13px] italic leading-relaxed text-muted-foreground">
                      &ldquo;{finding.clause_excerpt}&rdquo;
                    </blockquote>
                  )}

                  <div className="space-y-2 text-[13px] leading-relaxed max-w-[68ch]">
                    <p className="text-foreground">{finding.explanation}</p>
                    <div className="flex items-start gap-2 rounded-lg bg-gradient-to-r from-[var(--ai-soft)] to-transparent px-3 py-2 text-[var(--ai-ink)]">
                      <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--ai)]" aria-hidden="true" />
                      <span>
                      <span className="font-semibold">Recommended action:</span>{" "}
                      {finding.recommendation}
                      </span>
                    </div>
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
