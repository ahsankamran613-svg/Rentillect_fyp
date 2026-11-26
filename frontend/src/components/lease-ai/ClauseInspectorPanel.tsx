"use client";

/**
 * Rentillect — Anonymized Lease Clause Inspector & Semantic Highlighter (Phase 5C / Module 6)
 *
 * Sticky right-hand dossier panel displaying PII-scrubbed lease clauses with
 * visible redaction stamps (`[REDACTED_CNIC]`, `[LANDLORD_NAME]`, etc.) and an
 * embedded Semantic Clause Highlighter powered by Modal `/embed` + pgvector.
 */

import { useEffect, useRef, useState } from "react";
import {
  FileSearch,
  Loader2,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";

import {
  formatSimilarityPct,
  SEMANTIC_SEARCH_TOPICS,
  tokenizeRedactedText,
} from "@/lib/leaseAiMeta";
import type { LeaseClause } from "@/types";

interface ClauseInspectorPanelProps {
  clauses: LeaseClause[];
  ingested: boolean;
  hasSourcePdf: boolean;
  selectedClauseIndex: number | null;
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
  onSelectClause,
  searchQuery,
  searchMatches,
  searching,
  searchError,
  onSearch,
  onClearSearch,
}: ClauseInspectorPanelProps) {
  const [draftQuery, setDraftQuery] = useState(searchQuery);
  const clauseRefs = useRef<Record<number, HTMLLIElement | null>>({});

  useEffect(() => {
    setDraftQuery(searchQuery);
  }, [searchQuery]);

  // Smoothly focus and scroll to any clause clicked from Audit or Q&A citations
  useEffect(() => {
    if (selectedClauseIndex == null) return;
    const node = clauseRefs.current[selectedClauseIndex];
    if (node) {
      node.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [selectedClauseIndex, searchMatches]);

  const isSearchMode = searchMatches !== null;
  const displayedClauses = isSearchMode ? searchMatches : clauses;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = draftQuery.trim();
    if (cleaned.length < 2) return;
    await onSearch(cleaned);
  }

  return (
    <aside className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden lg:sticky lg:top-6">
      <div className="border-b border-[#D5DED8] bg-[#F7F8F6] px-4 py-3.5 space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-0.5">
            <h2 className="font-heading text-sm font-semibold text-[#13201B]">
              Anonymized clause inspector
            </h2>
            <p className="text-xs text-[#4C5E56]">
              Personal CNICs, phones, and IBANs are scrubbed before AI reads this
              agreement.
            </p>
          </div>
          {ingested && (
            <span className="inline-flex shrink-0 items-center gap-1 rounded border border-[#0F3D2E]/25 bg-[#EDF4F0] px-2 py-0.5 text-[11px] font-medium tabular-nums text-[#0F3D2E]">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              {clauses.length} clauses
            </span>
          )}
        </div>

        {/* Semantic Clause Highlighter Search Bar */}
        <form onSubmit={handleSubmit} className="flex items-center gap-1.5">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#4C5E56]"
              aria-hidden="true"
            />
            <input
              type="text"
              value={draftQuery}
              onChange={(e) => setDraftQuery(e.target.value)}
              disabled={!hasSourcePdf || searching}
              placeholder="Search clauses by meaning (e.g., bijli, security, notice)"
              aria-label="Search lease clauses semantically"
              className="w-full rounded-md border border-[#CBD6CF] bg-white py-1.5 pl-8 pr-7 text-xs text-[#13201B] placeholder:text-[#6b7d75] focus:border-[#0F3D2E] focus:outline-none disabled:opacity-60"
            />
            {(draftQuery || isSearchMode) && (
              <button
                type="button"
                onClick={() => {
                  setDraftQuery("");
                  onClearSearch();
                }}
                aria-label="Clear clause search"
                className="absolute right-2 top-1/2 -translate-y-1/2 text-[#4C5E56] hover:text-[#13201B]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          <button
            type="submit"
            disabled={!hasSourcePdf || searching || draftQuery.trim().length < 2}
            className="inline-flex shrink-0 items-center gap-1 rounded-md bg-[#0F3D2E] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-50"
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
                className="rounded border border-[#D5DED8] bg-white px-2 py-0.5 text-[11px] text-[#3e5048] hover:border-[#0F3D2E]/40 hover:bg-[#EDF4F0] hover:text-[#0F3D2E] disabled:opacity-50"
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
          className="mx-4 mt-3 rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-3 py-2 text-xs text-[#991B1B]"
        >
          {searchError}
        </div>
      )}

      {isSearchMode && (
        <div className="flex items-center justify-between gap-2 border-b border-[#E6ECE8] bg-[#EDF4F0]/60 px-4 py-2 text-xs">
          <span className="text-[#0F3D2E] font-medium">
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
            className="font-medium text-[#0F3D2E] underline underline-offset-2 hover:text-[#1F5C48]"
          >
            Show all clauses
          </button>
        </div>
      )}

      {!ingested && !isSearchMode ? (
        <div className="p-6 text-center space-y-2">
          <FileSearch
            className="mx-auto h-6 w-6 text-[#4C5E56]"
            aria-hidden="true"
          />
          <p className="text-sm font-medium text-[#13201B]">
            Clauses not indexed yet
          </p>
          <p className="text-xs text-[#4C5E56] leading-relaxed">
            {hasSourcePdf
              ? "Index the lease PDF or run an audit to split, redact, and inspect each clause here."
              : "Upload a draft or signed lease PDF in Agreement & Vault before indexing clauses."}
          </p>
        </div>
      ) : displayedClauses.length === 0 ? (
        <div className="p-6 text-center space-y-1.5">
          <p className="text-sm font-medium text-[#13201B]">
            No matching clauses found
          </p>
          <p className="text-xs text-[#4C5E56]">
            Try broader terms such as rent, deposit, utilities, notice, or
            repairs.
          </p>
        </div>
      ) : (
        <ol className="max-h-[640px] divide-y divide-[#E6ECE8] overflow-y-auto">
          {displayedClauses.map((clause) => {
            const isSelected = selectedClauseIndex === clause.clause_index;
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
                    ? "border-l-[#0F3D2E] bg-[#EDF4F0]/70"
                    : "border-l-transparent bg-white hover:bg-[#F7F8F6]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 pb-1.5">
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className={`inline-flex shrink-0 items-center rounded border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums ${
                        isSelected
                          ? "border-[#0F3D2E] bg-[#0F3D2E] text-white"
                          : "border-[#D5DED8] bg-[#F7F8F6] text-[#13201B]"
                      }`}
                    >
                      Clause {clause.clause_index}
                    </span>
                    {clause.clause_heading && (
                      <span className="truncate text-xs font-medium text-[#13201B]">
                        {clause.clause_heading.replace(
                          /^Clause\s+\d+\s*[:.\-–—]\s*/i,
                          ""
                        )}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    {simLabel && (
                      <span className="rounded border border-[#0F3D2E]/30 bg-[#EDF4F0] px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-[#0F3D2E]">
                        {simLabel}
                      </span>
                    )}
                    {clause.page_number != null && (
                      <span className="text-[11px] tabular-nums text-[#4C5E56]">
                        p.{clause.page_number}
                      </span>
                    )}
                  </div>
                </div>

                <p className="text-xs leading-relaxed text-[#2c3b34]">
                  {segments.map((seg, idx) =>
                    seg.isRedacted ? (
                      <span
                        key={idx}
                        title={seg.text}
                        className="mx-0.5 inline-flex items-center rounded border border-[#B45309]/35 bg-[#FFFBEB] px-1.5 py-0 text-[10px] font-medium text-[#92400E]"
                      >
                        {seg.label}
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
