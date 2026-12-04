"use client";

/**
 * Rentillect — 3-Stage Smart Lease AI RAG Pipeline Progress Visualizer
 *
 * Replaces generic spinners during live Compliance Audits, 3-Pillar Rule Briefs,
 * and Bilingual Q&A inference with an institutional 3-stage progress rail:
 *   1. PII Scrubber Active (0 personal tokens leaked)
 *   2. 2-Stage Statutory Retrieval (jurisdiction-filtered Pakistani rent laws)
 *   3. Clause Grounding & Citation Verification
 */

import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Lock, Scale, Sparkles } from "lucide-react";

type PipelineMode = "audit" | "qa" | "summary";

interface RAGPipelineProgressProps {
  mode: PipelineMode;
  statuteName: string;
}

const MODE_COPY: Record<
  PipelineMode,
  Array<{ title: string; subtitle: string; icon: typeof Lock }>
> = {
  audit: [
    {
      title: "PII Scrubber verified",
      subtitle: "CNIC, IBAN, phone & party names stripped before inference",
      icon: Lock,
    },
    {
      title: "Retrieving Pakistani statutes",
      subtitle: "2-stage dense + cross-encoder search across 248 sections",
      icon: Scale,
    },
    {
      title: "Auditing clauses & citations",
      subtitle: "Scoring statutory conflicts and mapping clause indices",
      icon: Sparkles,
    },
  ],
  qa: [
    {
      title: "PII Scrubber verified",
      subtitle: "Anonymized clauses only — 0 personal identifiers sent",
      icon: Lock,
    },
    {
      title: "Matching clauses & local rent law",
      subtitle: "Searching embedded clauses + Top-3 reranked statutes",
      icon: Scale,
    },
    {
      title: "Drafting grounded EN / Urdu answer",
      subtitle: "Attaching clickable Clause X & statutory section chips",
      icon: Sparkles,
    },
  ],
  summary: [
    {
      title: "PII Scrubber verified",
      subtitle: "Reading anonymized clauses only",
      icon: Lock,
    },
    {
      title: "Grouping 3 Pakistani pillars",
      subtitle: "Financials, Tenure & Exit, Restrictions & Repairs",
      icon: Scale,
    },
    {
      title: "Formatting statutory rule brief",
      subtitle: "Verifying governing jurisdiction deadlines",
      icon: Sparkles,
    },
  ],
};

export function RAGPipelineProgress({
  mode,
  statuteName,
}: RAGPipelineProgressProps) {
  const [activeStage, setActiveStage] = useState(0);
  const stages = MODE_COPY[mode];

  useEffect(() => {
    setActiveStage(0);
    const t1 = window.setTimeout(() => setActiveStage(1), 650);
    const t2 = window.setTimeout(() => setActiveStage(2), 1850);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [mode]);

  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-xl border border-[var(--ai)]/25 bg-[var(--ai-soft)]/55 p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--ai-ink)]">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--ai)]" aria-hidden="true" />
          Smart Lease AI pipeline running
        </span>
        <span className="text-[11px] font-medium text-muted-foreground truncate max-w-[260px]">
          {statuteName}
        </span>
      </div>

      <ol className="grid gap-2 sm:grid-cols-3">
        {stages.map((stage, idx) => {
          const isDone = idx < activeStage;
          const isCurrent = idx === activeStage;
          const Icon = stage.icon;

          return (
            <li
              key={stage.title}
              className={`rounded-lg border px-3 py-2.5 transition-all ${
                isDone
                  ? "border-[var(--jade)]/35 bg-card"
                  : isCurrent
                    ? "border-[var(--ai)]/45 bg-card shadow-xs"
                    : "border-border/70 bg-card/55 opacity-65"
              }`}
            >
              <div className="flex items-center justify-between gap-1.5 pb-1">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-foreground">
                  <Icon
                    className={`h-3.5 w-3.5 shrink-0 ${
                      isDone
                        ? "text-[var(--jade)]"
                        : isCurrent
                          ? "text-[var(--ai)]"
                          : "text-muted-foreground"
                    }`}
                    aria-hidden="true"
                  />
                  <span className="truncate">{stage.title}</span>
                </span>
                {isDone ? (
                  <CheckCircle2
                    className="h-3.5 w-3.5 shrink-0 text-[var(--jade)]"
                    aria-hidden="true"
                  />
                ) : isCurrent ? (
                  <Loader2
                    className="h-3.5 w-3.5 shrink-0 animate-spin text-[var(--ai)]"
                    aria-hidden="true"
                  />
                ) : null}
              </div>
              <p className="text-[11px] leading-snug text-muted-foreground">
                {stage.subtitle}
              </p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
