"use client";

/**
 * Rentillect — Smart Lease AI Workbench (Phase 5C / Module 6)
 *
 * Replaces the Phase 5 placeholder inside `LeaseWorkspace`. Hydrates zero-cost
 * cached state via `GET /leases/{id}/ai/state`, then orchestrates:
 *   1. Compliance Audit (jurisdiction-filtered 2-stage RAG + structured findings)
 *   2. 3-Pillar Rule Brief (Financials, Tenure & exit, Restrictions & repairs)
 *   3. Bilingual English / Roman Urdu grounded Q&A
 *   4. Sticky Anonymized Clause Inspector + Semantic Clause Highlighter
 */

import { useCallback, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  FileText,
  Loader2,
  MessageSquareText,
  RefreshCw,
  Scale,
  ShieldCheck,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import {
  ApiError,
  askLeaseAIQuestion,
  fetchLeaseAIState,
  fetchLeaseAISummary,
  ingestLeaseAI,
  runLeaseAIAudit,
  searchLeaseAIClauses,
} from "@/lib/api";
import { JURISDICTION_META } from "@/lib/propertyMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import type {
  LeaseAIStateResponse,
  LeaseClause,
  LeaseDetail,
} from "@/types";
import { ClauseInspectorPanel } from "./ClauseInspectorPanel";
import { ComplianceAuditPanel } from "./ComplianceAuditPanel";
import { LeaseQAPanel } from "./LeaseQAPanel";
import { RuleBriefPanel } from "./RuleBriefPanel";

type AISubView = "audit" | "summary" | "qa";

interface SmartLeaseAITabProps {
  lease: LeaseDetail;
  onBanner: (message: string) => void;
}

export function SmartLeaseAITab({ lease, onBanner }: SmartLeaseAITabProps) {
  const queryClient = useQueryClient();
  const [subView, setSubView] = useState<AISubView>("audit");
  const [manualStateError, setManualStateError] = useState<string | null>(null);

  // Action-scoped busy & error states
  const [ingesting, setIngesting] = useState(false);
  const [auditBusy, setAuditBusy] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [summaryBusy, setSummaryBusy] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [qaBusy, setQaBusy] = useState(false);
  const [qaError, setQaError] = useState<string | null>(null);
  const [lastOffTopicId, setLastOffTopicId] = useState<string | null>(null);

  // Semantic Clause Highlighter & Inspector focus state
  const [selectedClauseIndex, setSelectedClauseIndex] = useState<number | null>(
    null
  );
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMatches, setSearchMatches] = useState<LeaseClause[] | null>(
    null
  );
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const lawMeta = JURISDICTION_META[lease.jurisdiction];

  const getToken = useCallback(
    () =>
      getRequiredAccessToken(
        "Session expired. Sign in again to use Smart Lease AI."
      ),
    []
  );

  const {
    data: aiState = null,
    isLoading: loadingState,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.leaseAiState(lease.id),
    queryFn: async () => {
      const token = await getToken();
      return fetchLeaseAIState(token, lease.id);
    },
  });

  const stateError =
    manualStateError ??
    (queryError instanceof ApiError || queryError instanceof Error
      ? queryError.message
      : null);

  const setStateError = setManualStateError;

  const setAiState = useCallback(
    (next: LeaseAIStateResponse) => {
      queryClient.setQueryData(queryKeys.leaseAiState(lease.id), next);
    },
    [lease.id, queryClient]
  );

  const loadState = useCallback(async () => {
    setManualStateError(null);
    await refetch();
  }, [refetch]);

  function formatUpstreamError(err: unknown, fallback: string): string {
    if (err instanceof ApiError && err.status === 503) {
      return `${err.message} No placeholder score or summary was generated — retry once the AI service responds.`;
    }
    if (err instanceof ApiError || err instanceof Error) {
      return err.message;
    }
    return fallback;
  }

  async function handleIngest() {
    setIngesting(true);
    setStateError(null);
    try {
      const token = await getToken();
      const res = await ingestLeaseAI(token, lease.id);
      setSearchMatches(null);
      setSearchQuery("");
      await loadState();
      const ocrNote =
        res.ocr_pages_count > 0
          ? ` (${res.ocr_pages_count} scanned page${res.ocr_pages_count === 1 ? "" : "s"} transcribed via Vision OCR)`
          : "";
      onBanner(
        `Indexed ${res.clauses_stored} lease clauses with ${res.total_pii_redactions} personal identifiers scrubbed${ocrNote}.`
      );
    } catch (err) {
      setStateError(
        formatUpstreamError(err, "Could not index lease PDF clauses.")
      );
    } finally {
      setIngesting(false);
    }
  }

  async function handleRunAudit(forceRefresh: boolean) {
    setAuditBusy(true);
    setAuditError(null);
    try {
      const token = await getToken();
      const result = await runLeaseAIAudit(token, lease.id, forceRefresh);
      // Reload full state so newly auto-ingested clauses appear in the Inspector
      const snapshot = await fetchLeaseAIState(token, lease.id);
      setAiState({ ...snapshot, cached_audit: result });
      onBanner(
        `Compliance audit completed against ${lawMeta.shortStatute} (health score: ${result.audit.health_score}/100).`
      );
    } catch (err) {
      setAuditError(
        formatUpstreamError(err, "Compliance audit could not complete.")
      );
    } finally {
      setAuditBusy(false);
    }
  }

  async function handleGenerateSummary(forceRefresh: boolean) {
    setSummaryBusy(true);
    setSummaryError(null);
    try {
      const token = await getToken();
      const result = await fetchLeaseAISummary(token, lease.id, forceRefresh);
      const snapshot = await fetchLeaseAIState(token, lease.id);
      setAiState({ ...snapshot, cached_summary: result });
      onBanner("3-pillar lease rule brief updated.");
    } catch (err) {
      setSummaryError(
        formatUpstreamError(err, "Could not generate 3-pillar rule brief.")
      );
    } finally {
      setSummaryBusy(false);
    }
  }

  async function handleAskQuestion(questionText: string) {
    setQaBusy(true);
    setQaError(null);
    try {
      const token = await getToken();
      const answer = await askLeaseAIQuestion(token, lease.id, questionText);
      setLastOffTopicId(
        answer.is_off_topic ? answer.assistant_message_id : null
      );
      const snapshot = await fetchLeaseAIState(token, lease.id);
      setAiState(snapshot);
    } catch (err) {
      setQaError(
        formatUpstreamError(err, "Could not answer question right now.")
      );
    } finally {
      setQaBusy(false);
    }
  }

  async function handleSearchClauses(query: string) {
    setSearching(true);
    setSearchError(null);
    setSearchQuery(query);
    try {
      const token = await getToken();
      const res = await searchLeaseAIClauses(token, lease.id, query, 5);
      setSearchMatches(res.matches);
      if (res.matches.length > 0) {
        setSelectedClauseIndex(res.matches[0].clause_index);
      }
      if (!aiState?.ingested) {
        const snapshot = await fetchLeaseAIState(token, lease.id);
        setAiState(snapshot);
      }
    } catch (err) {
      setSearchError(
        formatUpstreamError(err, "Semantic clause search failed.")
      );
    } finally {
      setSearching(false);
    }
  }

  function handleInspectClause(clauseIndex: number) {
    // Exit search filter if the cited clause isn't in the current search slice
    if (
      searchMatches &&
      !searchMatches.some((c) => c.clause_index === clauseIndex)
    ) {
      setSearchMatches(null);
      setSearchQuery("");
    }
    setSelectedClauseIndex(clauseIndex);
  }

  if (loadingState) {
    return (
      <section className="rounded-lg border border-border bg-white p-8 flex items-center justify-center gap-2.5 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-[var(--ai)]" />
        <span>Loading Smart Lease AI workspace...</span>
      </section>
    );
  }

  const hasSourcePdf =
    aiState?.has_source_pdf ??
    Boolean(lease.signed_pdf_path || lease.draft_pdf_path);
  const ingested = aiState?.ingested ?? false;
  const clauses = aiState?.clauses ?? [];

  const subTabs: Array<{
    key: AISubView;
    label: string;
    icon: typeof Scale;
    badge?: string;
  }> = [
    {
      key: "audit",
      label: "Legal check",
      icon: Scale,
      badge: aiState?.cached_audit
        ? `${aiState.cached_audit.audit.health_score}/100`
        : undefined,
    },
    {
      key: "summary",
      label: "Quick summary",
      icon: FileText,
    },
    {
      key: "qa",
      label: "Ask questions (EN / Urdu)",
      icon: MessageSquareText,
      badge:
        aiState && aiState.qa_history.length > 0
          ? String(Math.ceil(aiState.qa_history.length / 2))
          : undefined,
    },
  ];

  return (
    <div className="space-y-5">
      {/* Command Bar: Governing Statute, PII Scrubbing Status & Index Action */}
      <section className="rounded-lg border border-border bg-white px-5 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <JurisdictionSeal jurisdiction={lease.jurisdiction} />
          <div className="text-xs text-muted-foreground">
            {ingested ? (
              <span className="inline-flex items-center gap-1.5 text-foreground">
                <ShieldCheck
                  className="h-3.5 w-3.5 text-[var(--ai)] shrink-0"
                  aria-hidden="true"
                />
                <span>
                  {aiState?.source_pdf_kind === "signed"
                    ? "Signed agreement"
                    : "Draft agreement"}{" "}
                  ready for AI ({clauses.length} sections · personal details
                  hidden)
                </span>
              </span>
            ) : hasSourcePdf ? (
              <span>
                {aiState?.source_pdf_kind === "signed"
                  ? "Signed agreement"
                  : "Draft agreement"}{" "}
                is ready to prepare for AI review (personal details are hidden
                automatically).
              </span>
            ) : (
              <span>
                Upload a lease PDF in Agreement &amp; Vault to use Smart Lease
                AI.
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={!hasSourcePdf || ingesting}
            onClick={() => void handleIngest()}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-50 ${
              ingested
                ? "border border-input bg-white text-foreground hover:bg-background"
                : "bg-[var(--ai)] text-white hover:bg-[var(--ai-ink)]"
            }`}
          >
            {ingesting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {ingesting
              ? "Updating AI..."
              : ingested
                ? "Refresh AI"
                : "Prepare for AI"}
          </button>
        </div>
      </section>

      {stateError && (
        <div
          role="alert"
          className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
        >
          {stateError}
        </div>
      )}

      {/* Asymmetric 7/5 Redacted Legal Dossier Workbench */}
      <div className="grid gap-6 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-4">
          <div
            className="flex flex-wrap gap-1.5 rounded-lg border border-border bg-background p-1"
            role="tablist"
            aria-label="Smart Lease AI tools"
          >
            {subTabs.map((tab) => {
              const Icon = tab.icon;
              const active = subView === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setSubView(tab.key)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-2 text-xs font-medium transition-colors ${
                    active
                      ? "bg-white text-[var(--ai)] border border-[var(--ai)]/30 shadow-xs"
                      : "border border-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{tab.label}</span>
                  {tab.badge && (
                    <span className="rounded bg-[var(--ai-soft)] px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-[var(--ai-ink)]">
                      {tab.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {subView === "audit" && (
            <ComplianceAuditPanel
              auditResponse={aiState?.cached_audit ?? null}
              statuteName={lawMeta.statute}
              hasSourcePdf={hasSourcePdf}
              running={auditBusy}
              error={auditError}
              onRunAudit={handleRunAudit}
              onInspectClause={handleInspectClause}
            />
          )}

          {subView === "summary" && (
            <RuleBriefPanel
              summaryResponse={aiState?.cached_summary ?? null}
              statuteName={lawMeta.statute}
              hasSourcePdf={hasSourcePdf}
              loading={summaryBusy}
              error={summaryError}
              onGenerate={handleGenerateSummary}
            />
          )}

          {subView === "qa" && (
            <LeaseQAPanel
              messages={aiState?.qa_history ?? []}
              statuteName={lawMeta.statute}
              hasSourcePdf={hasSourcePdf}
              sending={qaBusy}
              error={qaError}
              lastOffTopicId={lastOffTopicId}
              onAsk={handleAskQuestion}
              onInspectClause={handleInspectClause}
            />
          )}
        </div>

        <div className="lg:col-span-5">
          <ClauseInspectorPanel
            clauses={clauses}
            ingested={ingested}
            hasSourcePdf={hasSourcePdf}
            selectedClauseIndex={selectedClauseIndex}
            onSelectClause={setSelectedClauseIndex}
            searchQuery={searchQuery}
            searchMatches={searchMatches}
            searching={searching}
            searchError={searchError}
            onSearch={handleSearchClauses}
            onClearSearch={() => {
              setSearchMatches(null);
              setSearchQuery("");
              setSearchError(null);
            }}
          />
        </div>
      </div>
    </div>
  );
}
