"use client";

/**
 * Rentillect — Anonymized Lease Clause Inspector & Semantic Highlighter (Phase 5C / Module 6)
 *
 * Sticky right-hand dossier panel displaying PII-scrubbed lease clauses with
 * visible redaction stamps (`[REDACTED_CNIC]`, `[LANDLORD_NAME]`, etc.) and an
 * embedded Semantic Clause Highlighter powered by Modal `/embed` + pgvector.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Code2,
  FileSearch,
  Loader2,
  Lock,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";

import {
  formatClauseHeading,
  formatSimilarityPct,
  SEMANTIC_SEARCH_TOPICS,
  summarizeClauseRedactions,
  tokenizeRedactedText,
} from "@/lib/leaseAiMeta";
import type { LeaseClause } from "@/types";

interface ClauseInspectorPanelProps {
  clauses: LeaseClause[];
  ingested: boolean;
  hasSourcePdf: boolean;
  selectedClauseIndex: number | null;
  highlightNonce?: number;
  onSelectClause: (clauseIndex: number | null) => void;
  searchQuery: string;
  searchMatches: LeaseClause[] | null;
  searching: boolean;
  searchError: string | null;
  onSearch: (query: string) => Promise<void>;
  onClearSearch: () => void;
}

export function ClauseInspectorPanel({
  clauses,
  ingested,
  hasSourcePdf,
  selectedClauseIndex,
  highlightNonce = 0,
  onSelectClause,
  searchQuery,
  searchMatches,
  searching,
  searchError,
  onSearch,
  onClearSearch,
}: ClauseInspectorPanelProps) {
  const [draftQuery, setDraftQuery] = useState(searchQuery);
  const [showRawTokens, setShowRawTokens] = useState(false);
  const [flashingClause, setFlashingClause] = useState<number | null>(null);
  const clauseRefs = useRef<Record<number, HTMLLIElement | null>>({});

  const redactionStats = useMemo(
    () => summarizeClauseRedactions(clauses),
    [clauses]
  );

  useEffect(() => {
    setDraftQuery(searchQuery);
  }, [searchQuery]);

  // Smoothly focus, scroll, and trigger a brief Royal Indigo pulse when jumping from Audit or Q&A
  useEffect(() => {
    if (selectedClauseIndex == null) return;
    const node = clauseRefs.current[selectedClauseIndex];
    if (node) {
      node.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (highlightNonce > 0) {
      setFlashingClause(selectedClauseIndex);
      const timer = window.setTimeout(() => {
        setFlashingClause((prev) => (prev === selectedClauseIndex ? null : prev));
      }, 1400);
      return () => window.clearTimeout(timer);
    }
  }, [selectedClauseIndex, highlightNonce, searchMatches]);

  const isSearchMode = searchMatches !== null;
  const displayedClauses = isSearchMode ? searchMatches : clauses;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = draftQuery.trim();
    if (cleaned.length < 2) return;
    await onSearch(cleaned);
  }

  return (
    <aside className="rounded-2xl border border-border bg-card shadow-[var(--shadow-card)] overflow-hidden lg:sticky lg:top-6">
      <div className="border-b border-[var(--divider)] bg-gradient-to-b from-[var(--ai-soft)] to-card px-4 py-4 space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-0.5">
            <h2 className="font-heading text-sm font-semibold text-foreground">
              Redacted clause inspector
            </h2>
            <p className="text-xs text-muted-foreground">
              CNICs, phone numbers, and bank details are scrubbed before AI
              processing.
            </p>
          </div>
          {ingested && (
            <span className="inline-flex shrink-0 items-center gap-1 rounded border border-transparent bg-[var(--ai-soft)] px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-[var(--ai-ink)]">
              <ShieldCheck className="h-3 w-3 text-[var(--ai)]" aria-hidden="true" />
              {clauses.length} clauses
            </span>
          )}
        </div>

        {/* Live PII Privacy Shield Tally + Raw Token Toggle */}
        {ingested && redactionStats.total > 0 && (
          <div className="rounded-xl bg-card px-3 py-2.5 ring-1 ring-violet-200/70 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
                <Lock className="h-3 w-3 shrink-0 text-emerald-600" aria-hidden="true" />
                <span className="tabular-nums">
                  {redactionStats.total} personal identifiers scrubbed · 0 sent to LLM
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowRawTokens((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded-md bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground hover:text-foreground"
              >
                <Code2 className="h-2.5 w-2.5" aria-hidden="true" />
                {showRawTokens ? "Readable pills" : "Raw tokens"}
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {redactionStats.byCategory.slice(0, 5).map((cat) => (
                <span
                  key={cat.token}
                  className="inline-flex items-center gap-1 rounded-full bg-[var(--ai-soft)] px-2 py-0.5 font-mono text-[11px] tabular-nums text-[var(--ai-ink)]"
                >
                  <span>{cat.label}</span>
                  <span className="text-[var(--ai)] font-semibold">×{cat.count}</span>
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Semantic Clause Highlighter Search Bar */}
        <form onSubmit={handleSubmit} className="flex items-center gap-1.5">
          <div className="relative flex-1 min-w-0">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              type="text"
              value={draftQuery}
              onChange={(e) => setDraftQuery(e.target.value)}
              disabled={!hasSourcePdf || searching}
              placeholder="Search clauses (e.g., bijli, security, notice)"
              aria-label="Search agreement sections"
              className="w-full rounded-lg border border-input bg-card py-2 pl-8 pr-7 text-xs text-foreground placeholder:text-muted-foreground focus:border-[var(--ai)] focus:ring-2 focus:ring-[var(--ai)]/15 focus:outline-none disabled:opacity-60"
            />
            {(draftQuery || isSearchMode) && (
              <button
                type="button"
                onClick={() => {
                  setDraftQuery("");
                  onClearSearch();
                }}
                aria-label="Clear clause search"
                className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          <button
            type="submit"
            disabled={!hasSourcePdf || searching || draftQuery.trim().length < 2}
            className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-ai-gradient px-3.5 py-2 text-xs font-semibold text-white shadow-glow-ai hover:brightness-110 disabled:opacity-50"
          >
            {searching ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              "Find"
            )}
          </button>
        </form>

        {/* Quick Pakistani tenancy topic pills */}
        {hasSourcePdf && (
          <div className="flex flex-wrap gap-1.5">
            {SEMANTIC_SEARCH_TOPICS.map((topic) => (
              <button
                key={topic.label}
                type="button"
                disabled={searching}
                onClick={() => {
                  setDraftQuery(topic.label);
                  void onSearch(topic.query);
                }}
                className="rounded-full border border-violet-200/70 bg-card px-2.5 py-1 text-[11px] font-medium text-violet-700 hover:border-[var(--ai)]/40 hover:bg-[var(--ai-soft)] hover:text-[var(--ai-ink)] disabled:opacity-50"
              >
                {topic.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {searchError && (
        <div
          role="alert"
          className="mx-4 mt-3 rounded-md border border-transparent bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive-ink)]"
        >
          {searchError}
        </div>
      )}

      {isSearchMode && (
        <div className="flex items-center justify-between gap-2 border-b border-[var(--divider)] bg-[var(--ai-soft)]/60 px-4 py-2 text-xs">
          <span className="text-[var(--ai-ink)] font-medium">
            {searchMatches.length} semantic match
            {searchMatches.length === 1 ? "" : "es"} for &ldquo;{searchQuery}
            &rdquo;
          </span>
          <button
            type="button"
            onClick={() => {
              setDraftQuery("");
              onClearSearch();
            }}
            className="font-medium text-[var(--ai)] underline underline-offset-2 hover:text-[var(--ai-ink)]"
          >
            Show all clauses
          </button>
        </div>
      )}

      {!ingested && !isSearchMode ? (
        <div className="p-6 text-center space-y-2">
          <FileSearch
            className="mx-auto h-6 w-6 text-muted-foreground"
            aria-hidden="true"
          />
          <p className="text-sm font-medium text-foreground">
            Clauses not indexed yet
          </p>
          <p className="text-xs text-muted-foreground leading-relaxed">
            {hasSourcePdf
              ? "Index the lease PDF or run an audit to split, redact, and inspect each clause here."
              : "Upload a draft or signed lease PDF in Agreement & Vault before indexing clauses."}
          </p>
        </div>
      ) : displayedClauses.length === 0 ? (
        <div className="p-6 text-center space-y-1.5">
          <p className="text-sm font-medium text-foreground">
            No matching clauses found
          </p>
          <p className="text-xs text-muted-foreground">
            Try broader terms such as rent, deposit, utilities, notice, or
            repairs.
          </p>
        </div>
      ) : (
        <ol className="max-h-[640px] divide-y divide-[var(--divider)] overflow-y-auto">
          {displayedClauses.map((clause) => {
            const isSelected = selectedClauseIndex === clause.clause_index;
            const isFlashing = flashingClause === clause.clause_index;
            const simLabel = formatSimilarityPct(clause.similarity);
            const segments = tokenizeRedactedText(clause.anonymized_text);

            return (
              <li
                key={`${clause.clause_index}-${clause.id ?? "c"}`}
                ref={(el) => {
                  clauseRefs.current[clause.clause_index] = el;
                }}
                onClick={() =>
                  onSelectClause(isSelected ? null : clause.clause_index)
                }
                className={`cursor-pointer border-l-[3px] px-4 py-3.5 transition-colors ${
                  isSelected
                    ? "border-l-[var(--ai)] bg-[var(--ai-soft)]/70"
                    : "border-l-transparent bg-card hover:bg-muted/50"
                } ${isFlashing ? "animate-clause-flash" : ""}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 pb-1.5">
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className={`inline-flex h-6 min-w-6 shrink-0 items-center justify-center rounded-full px-1.5 text-[11px] font-semibold tabular-nums ${
                        isSelected
                          ? "bg-ai-gradient text-white"
                          : "bg-[var(--ai-soft)] text-[var(--ai-ink)]"
                      }`}
                      title={`Clause ${clause.clause_index}`}
                    >
                      <span className="sr-only">Clause </span>
                      {clause.clause_index}
                    </span>
                    {formatClauseHeading(clause.clause_heading) && (
                      <span className="truncate text-[13px] font-semibold text-foreground">
                        {formatClauseHeading(clause.clause_heading)}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    {simLabel && (
                      <span className="rounded border border-transparent bg-[var(--ai-soft)] px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-[var(--ai-ink)]">
                        {simLabel}
                      </span>
                    )}
                    {clause.page_number != null && (
                      <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                        p.{clause.page_number}
                      </span>
                    )}
                  </div>
                </div>

                <p className="text-[13px] leading-relaxed text-muted-foreground">
                  {segments.map((seg, idx) =>
                    seg.isRedacted ? (
                      <span
                        key={idx}
                        title={seg.description || seg.text}
                        className={`mx-0.5 inline-flex items-center gap-1 rounded px-1.5 py-0.25 font-mono text-[11px] font-medium align-baseline ${
                          showRawTokens
                            ? "border border-transparent bg-[var(--ai-soft)] text-[var(--ai-ink)]"
                            : "bg-violet-100 text-violet-800"
                        }`}
                      >
                        {!showRawTokens && (
                          <Lock
                            className="h-2.5 w-2.5 shrink-0 text-violet-500"
                            aria-hidden="true"
                          />
                        )}
                        {showRawTokens ? seg.text : seg.label}
                      </span>
                    ) : (
                      <span key={idx}>{seg.text}</span>
                    )
                  )}
                </p>
              </li>
            );
          })}
        </ol>
      )}
    </aside>
  );
}
