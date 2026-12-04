"use client";

/**
 * Rentillect — Bilingual English & Roman Urdu Lease Q&A Panel (Phase 5C / Module 6)
 *
 * Grounded legal Q&A ledger backed by anonymized `lease_clauses` + Top-3
 * reranked Pakistani statutes. Renders clickable clause and statutory citation
 * badges so users jump directly to the exact clause in the Clause Inspector.
 */

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  BookOpen,
  Languages,
  Loader2,
  Scale,
  Send,
  ShieldAlert,
} from "lucide-react";

import {
  BILINGUAL_QA_STARTERS,
  formatStatuteSection,
} from "@/lib/leaseAiMeta";
import type { LeaseQAMessage, QACitation } from "@/types";
import { RAGPipelineProgress } from "./RAGPipelineProgress";

interface LeaseQAPanelProps {
  messages: LeaseQAMessage[];
  statuteName: string;
  hasSourcePdf: boolean;
  sending: boolean;
  error: string | null;
  lastOffTopicId: string | null;
  onAsk: (question: string) => Promise<void>;
  onInspectClause: (clauseIndex: number) => void;
}

export function LeaseQAPanel({
  messages,
  statuteName,
  hasSourcePdf,
  sending,
  error,
  lastOffTopicId,
  onAsk,
  onInspectClause,
}: LeaseQAPanelProps) {
  const [question, setQuestion] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = question.trim();
    if (trimmed.length < 3 || sending) return;
    setQuestion("");
    await onAsk(trimmed);
  }

  function renderCitationChip(citation: QACitation, idx: number) {
    if (
      citation.source_type === "lease_clause" &&
      citation.clause_index != null
    ) {
      return (
        <button
          key={`cl-${citation.clause_index}-${idx}`}
          type="button"
          onClick={() => onInspectClause(citation.clause_index!)}
          className="inline-flex items-center gap-1 rounded border border-[var(--ai)]/30 bg-[var(--ai-soft)] px-2 py-0.5 font-mono text-[11px] font-medium text-[var(--ai-ink)] hover:bg-[var(--ai)]/15"
        >
          <BookOpen className="h-3 w-3" aria-hidden="true" />
          Clause {citation.clause_index}
        </button>
      );
    }

    if (citation.statute_name || citation.section_number) {
      const normalizedSection = formatStatuteSection(citation.section_number);
      return (
        <span
          key={`law-${idx}`}
          className="inline-flex items-center gap-1 rounded border border-[var(--brass)]/35 bg-[var(--brass-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--brass-ink)]"
        >
          <Scale className="h-3 w-3" aria-hidden="true" />
          {[citation.statute_name, normalizedSection]
            .filter(Boolean)
            .join(" · ")}
        </span>
      );
    }
    return null;
  }

  return (
    <section className="rounded-xl border border-border bg-white shadow-[var(--shadow-card)] overflow-hidden flex flex-col">
      <div className="border-b border-border bg-background px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-heading text-sm font-semibold text-foreground">
            Ask your lease (English or Roman Urdu)
          </h3>
          <p className="text-xs text-muted-foreground">
            Answers cite exact clauses from this agreement and {statuteName}.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--ai)]/25 bg-[var(--ai-soft)] px-2.5 py-1 text-[11px] font-medium text-[var(--ai-ink)]">
          <Languages className="h-3.5 w-3.5 text-[var(--ai)]" aria-hidden="true" />
          EN / Roman Urdu
        </span>
      </div>

      {/* Transcript Ledger */}
      <div className="min-h-[320px] max-h-[480px] overflow-y-auto divide-y divide-[var(--divider)]">
        {messages.length === 0 ? (
          <div className="p-5 space-y-4">
            <p className="text-xs text-muted-foreground max-w-[64ch] leading-relaxed">
              Ask any question about rent hikes, utility disconnections, notice
              periods, repairs, or security deposit refunds. Try a starter
              question below:
            </p>

            <div className="grid gap-2.5 sm:grid-cols-2">
              {BILINGUAL_QA_STARTERS.map((starter) => (
                <button
                  key={starter.label}
                  type="button"
                  disabled={!hasSourcePdf || sending}
                  onClick={() => void onAsk(starter.question)}
                  className="rounded-lg border border-border bg-background/70 p-3.5 text-left transition-colors hover:border-[var(--ai)]/50 hover:bg-[var(--ai-soft)]/50 disabled:opacity-50"
                >
                  <div className="flex items-center justify-between gap-2 pb-1.5">
                    <span className="text-xs font-semibold text-foreground">
                      {starter.label}
                    </span>
                    <span className="rounded border border-[var(--ai)]/25 bg-white px-1.5 py-0.5 text-[10px] font-medium text-[var(--ai-ink)]">
                      {starter.language}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {starter.question}
                  </p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => {
            const isUser = msg.role === "user";
            const isOffTopic =
              !isUser && lastOffTopicId != null && msg.id === lastOffTopicId;

            return (
              <div
                key={msg.id}
                className={`px-5 py-4 space-y-2 ${
                  isUser
                    ? "bg-background/70"
                    : "border-l-[3px] border-l-[var(--ai)] bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`text-xs font-semibold ${
                      isUser ? "text-muted-foreground" : "text-[var(--ai-ink)]"
                    }`}
                  >
                    {isUser ? "Your question" : "Smart Lease AI"}
                  </span>

                  {isOffTopic && (
                    <span className="inline-flex items-center gap-1 rounded border border-[var(--brass)]/35 bg-[var(--brass-soft)] px-2 py-0.5 text-[10px] font-medium text-[var(--brass-ink)]">
                      <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                      Scope guard active
                    </span>
                  )}
                </div>

                {isUser ? (
                  <p className="text-sm font-medium text-foreground leading-relaxed max-w-[66ch]">
                    {msg.content}
                  </p>
                ) : (
                  <div className="prose prose-sm max-w-[66ch] text-xs leading-relaxed text-foreground prose-p:my-1.5 prose-ul:my-1.5 prose-li:my-0.5 prose-strong:text-foreground">
                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                  </div>
                )}

                {!isUser && msg.citations && msg.citations.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1.5">
                    {msg.citations.map((c, idx) => renderCitationChip(c, idx))}
                  </div>
                )}
              </div>
            );
          })
        )}

        {sending && (
          <div className="border-l-[3px] border-l-[var(--ai)] bg-white px-5 py-4 space-y-2">
            <span className="block text-xs font-semibold text-[var(--ai-ink)]">
              Smart Lease AI
            </span>
            <RAGPipelineProgress mode="qa" statuteName={statuteName} />
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="mx-5 my-3 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-3.5 py-2.5 text-xs text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {/* Question Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="border-t border-border bg-background p-3.5 flex items-center gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={!hasSourcePdf || sending}
          placeholder="Ask in English or Roman Urdu (e.g., Kiraya kitna barh sakta hai?)"
          aria-label="Ask a question about this lease"
          className="flex-1 rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-[var(--ai)] focus:ring-2 focus:ring-[var(--ai)]/15 focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={!hasSourcePdf || sending || question.trim().length < 3}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[var(--ai)] px-3.5 py-2 text-xs font-medium text-white shadow-xs hover:bg-[var(--ai-ink)] disabled:opacity-50"
        >
          {sending ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          Ask
        </button>
      </form>
    </section>
  );
}
