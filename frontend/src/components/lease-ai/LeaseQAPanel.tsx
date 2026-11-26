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
          className="inline-flex items-center gap-1 rounded border border-[#0F3D2E]/30 bg-[#EDF4F0] px-2 py-0.5 text-[11px] font-medium text-[#0F3D2E] hover:bg-[#dcebe2]"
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
          className="inline-flex items-center gap-1 rounded border border-[#B45309]/35 bg-[#FFFBEB] px-2 py-0.5 text-[11px] font-medium text-[#92400E]"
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
    <section className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden flex flex-col">
      <div className="border-b border-[#D5DED8] bg-[#F7F8F6] px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-heading text-sm font-semibold text-[#13201B]">
            Ask your lease (English or Roman Urdu)
          </h3>
          <p className="text-xs text-[#4C5E56]">
            Answers cite exact clauses from this agreement and {statuteName}.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded border border-[#D5DED8] bg-white px-2.5 py-1 text-[11px] font-medium text-[#2c5244]">
          <Languages className="h-3.5 w-3.5 text-[#0F3D2E]" aria-hidden="true" />
          EN / Roman Urdu
        </span>
      </div>

      {/* Transcript Ledger */}
      <div className="min-h-[320px] max-h-[480px] overflow-y-auto divide-y divide-[#E6ECE8]">
        {messages.length === 0 ? (
          <div className="p-5 space-y-4">
            <p className="text-xs text-[#4C5E56] max-w-[64ch] leading-relaxed">
              Ask any question about rent hikes, utility disconnections, notice
              periods, repairs, or security deposit refunds. Try a starter
              question below:
            </p>

            <div className="grid gap-2 sm:grid-cols-2">
              {BILINGUAL_QA_STARTERS.map((starter) => (
                <button
                  key={starter.label}
                  type="button"
                  disabled={!hasSourcePdf || sending}
                  onClick={() => void onAsk(starter.question)}
                  className="rounded-md border border-[#D5DED8] bg-[#F7F8F6] p-3 text-left transition-colors hover:border-[#0F3D2E]/40 hover:bg-[#EDF4F0]/60 disabled:opacity-50"
                >
                  <div className="flex items-center justify-between gap-2 pb-1">
                    <span className="text-xs font-semibold text-[#13201B]">
                      {starter.label}
                    </span>
                    <span className="rounded border border-[#D5DED8] bg-white px-1.5 py-0.5 text-[10px] text-[#4C5E56]">
                      {starter.language}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-[#4C5E56]">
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
                  isUser ? "bg-[#F7F8F6]/70" : "bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`text-xs font-semibold ${
                      isUser ? "text-[#4C5E56]" : "text-[#0F3D2E]"
                    }`}
                  >
                    {isUser ? "Your question" : "Legal assistant"}
                  </span>

                  {isOffTopic && (
                    <span className="inline-flex items-center gap-1 rounded border border-[#B45309]/35 bg-[#FFFBEB] px-2 py-0.5 text-[10px] font-medium text-[#92400E]">
                      <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                      Scope guard active
                    </span>
                  )}
                </div>

                {isUser ? (
                  <p className="text-sm text-[#13201B] leading-relaxed max-w-[66ch]">
                    {msg.content}
                  </p>
                ) : (
                  <div className="prose prose-sm max-w-[66ch] text-xs leading-relaxed text-[#13201B] prose-p:my-1.5 prose-ul:my-1.5 prose-li:my-0.5 prose-strong:text-[#13201B]">
                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                  </div>
                )}

                {!isUser && msg.citations && msg.citations.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    {msg.citations.map((c, idx) => renderCitationChip(c, idx))}
                  </div>
                )}
              </div>
            );
          })
        )}

        {sending && (
          <div className="px-5 py-4 flex items-center gap-2 text-xs text-[#4C5E56]">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#0F3D2E]" />
            <span>Retrieving lease clauses and Pakistani statutes...</span>
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="mx-5 my-3 rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-3.5 py-2.5 text-xs text-[#991B1B]"
        >
          {error}
        </div>
      )}

      {/* Question Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="border-t border-[#D5DED8] bg-[#F7F8F6] p-3.5 flex items-center gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={!hasSourcePdf || sending}
          placeholder="Ask in English or Roman Urdu (e.g., Kiraya kitna barh sakta hai?)"
          aria-label="Ask a question about this lease"
          className="flex-1 rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-xs text-[#13201B] placeholder:text-[#6b7d75] focus:border-[#0F3D2E] focus:outline-none disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={!hasSourcePdf || sending || question.trim().length < 3}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-[#0F3D2E] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-50"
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
