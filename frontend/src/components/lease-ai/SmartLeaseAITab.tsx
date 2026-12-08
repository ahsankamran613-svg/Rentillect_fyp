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
  BrainCircuit,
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
  const [highlightNonce, setHighlightNonce] = useState(0);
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
    setHighlightNonce((n) => n + 1);
  }

  if (loadingState) {
    return (
      <section className="rounded-xl border border-border bg-card p-10 shadow-[var(--shadow-card)] flex items-center justify-center gap-2.5 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-[var(--ai)]" />
        <span>Loading Smart Lease AI workbench...</span>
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

  const docKindLabel =
    aiState?.source_pdf_kind === "signed"
      ? "Signed agreement"
      : "Draft agreement";

  return (
    <div className="space-y-5">
      {/* Studio Command Header — Deep Civic Navy Kashi anchor with crisp Royal Indigo top rule */}
      <section className="rounded-2xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden">
        <div className="relative overflow-hidden bg-ai-gradient px-6 py-6 text-white">
          <div className="pointer-events-none absolute -right-10 -top-16 h-48 w-48 rounded-full bg-fuchsia-300/30 blur-3xl" aria-hidden="true" />
          <div className="pointer-events-none absolute -bottom-20 left-1/3 h-48 w-48 rounded-full bg-sky-300/25 blur-3xl" aria-hidden="true" />
          <div className="relative">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-start gap-3.5 min-w-0">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white/15 text-white ring-1 ring-white/25 backdrop-blur">
                <BrainCircuit className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0 space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-heading text-xl font-semibold tracking-tight text-white">
                    Smart Lease AI
                  </h2>
                  {ingested && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-400/20 px-2 py-0.5 text-[11px] font-medium text-emerald-50 ring-1 ring-emerald-300/40">
                      <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
                      PII redacted
                    </span>
                  )}
                </div>
                <p className="text-sm text-violet-100 leading-relaxed">
                  {ingested
                    ? `${docKindLabel} indexed (${clauses.length} clauses). Personal identifiers are scrubbed before analysis.`
                    : hasSourcePdf
                      ? `${docKindLabel} is ready to index for statutory compliance review and bilingual Q&A.`
                      : "Upload a draft or signed lease PDF in Agreement & Vault to activate Smart Lease AI."}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                disabled={!hasSourcePdf || ingesting}
                onClick={() => void handleIngest()}
                className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-xs font-medium transition-colors disabled:opacity-50 ${
                  ingested
                    ? "border border-white/25 bg-white/10 text-white backdrop-blur hover:bg-white/20"
                    : "bg-white text-[var(--ai-ink)] shadow-sm hover:bg-violet-50"
                }`}
              >
                {ingesting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {ingesting
                  ? "Indexing PDF..."
                  : ingested
                    ? "Re-index PDF"
                    : "Prepare for AI"}
              </button>
            </div>
          </div>
          </div>
        </div>

        {/* Studio Tool Navigation + Governing Statute Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 bg-card px-4 py-3">
          <div
            className="flex flex-wrap items-center gap-1 rounded-xl bg-muted p-1"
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
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-all ${
                    active
                      ? "bg-card text-[var(--ai-ink)] shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Icon
                    className={`h-3.5 w-3.5 ${active ? "text-[var(--ai)]" : ""}`}
                    aria-hidden="true"
                  />
                  <span>{tab.label}</span>
                  {tab.badge && (
                    <span
                      className={`rounded px-1.5 py-0.5 text-[11px] font-semibold tabular-nums ${
                        active
                          ? "bg-ai-gradient text-white"
                          : "bg-card text-muted-foreground"
                      }`}
                    >
                      {tab.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <JurisdictionSeal jurisdiction={lease.jurisdiction} />
          </div>
        </div>
      </section>

      {stateError && (
        <div
          role="alert"
          className="rounded-lg border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]"
        >
          {stateError}
        </div>
      )}

      {/* Asymmetric 7/5 Redacted Legal Dossier Workbench */}
      <div className="grid gap-6 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-4">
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
            highlightNonce={highlightNonce}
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
