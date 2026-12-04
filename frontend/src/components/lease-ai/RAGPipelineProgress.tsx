"use client";

/**
 * Rentillect — Compact Smart Lease AI Pipeline Progress Indicator
 *
 * Sleek, proportion-safe 3-step loading indicator for Compliance Audits,
 * 3-Pillar Rule Briefs, and Bilingual Lease Q&A.
 */

import { useEffect, useState } from "react";
import { Check, Loader2 } from "lucide-react";

type PipelineMode = "audit" | "qa" | "summary";

interface RAGPipelineProgressProps {
  mode: PipelineMode;
  statuteName: string;
}

interface StageCopy {
  stepLabel: string;
  activeLabel: string;
}

const MODE_COPY: Record<PipelineMode, StageCopy[]> = {
  audit: [
    {
      stepLabel: "Privacy",
      activeLabel: "Protecting personal details…",
    },
    {
      stepLabel: "Statutes",
      activeLabel: "Checking Pakistani rent statutes…",
    },
    {
      stepLabel: "Compliance",
      activeLabel: "Auditing lease clauses…",
    },
  ],
  qa: [
    {
      stepLabel: "Privacy",
      activeLabel: "Anonymizing lease context…",
    },
    {
      stepLabel: "Clauses & law",
      activeLabel: "Matching clauses & local rent law…",
    },
    {
      stepLabel: "Answer",
      activeLabel: "Drafting grounded answer…",
    },
  ],
  summary: [
    {
      stepLabel: "Privacy",
      activeLabel: "Reading anonymized clauses…",
    },
    {
      stepLabel: "Key terms",
      activeLabel: "Organizing lease obligations…",
    },
    {
      stepLabel: "Summary",
      activeLabel: "Preparing statutory brief…",
    },
  ],
};

export function RAGPipelineProgress({
  mode,
  statuteName,
}: RAGPipelineProgressProps) {
  const [activeStage, setActiveStage] = useState(0);
  const [slowWarmup, setSlowWarmup] = useState(false);
  const stages = MODE_COPY[mode];

  useEffect(() => {
    setActiveStage(0);
    setSlowWarmup(false);
    const t1 = window.setTimeout(() => setActiveStage(1), 700);
    const t2 = window.setTimeout(() => setActiveStage(2), 2000);
    const tSlow = window.setTimeout(() => setSlowWarmup(true), 7000);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      window.clearTimeout(tSlow);
    };
  }, [mode]);

  const current = stages[activeStage] ?? stages[stages.length - 1];

  return (
    <div
      role="status"
      aria-live="polite"
      className="w-full max-w-xl rounded-lg border border-[var(--ai)]/20 bg-[var(--ai-soft)]/40 px-3.5 py-3"
    >
      <div className="flex items-center justify-between gap-3 min-w-0">
        <span className="inline-flex items-center gap-2 min-w-0 text-xs font-medium text-foreground">
          <Loader2
            className="h-3.5 w-3.5 shrink-0 animate-spin text-[var(--ai)]"
            aria-hidden="true"
          />
          <span className="truncate">{current.activeLabel}</span>
        </span>
        {statuteName ? (
          <span className="hidden sm:inline shrink-0 max-w-[180px] truncate text-[11px] text-muted-foreground">
            {statuteName}
          </span>
        ) : null}
      </div>

      {/* Slim 3-segment progress bar */}
      <div className="mt-2.5 grid grid-cols-3 gap-1.5" aria-hidden="true">
        {stages.map((stage, idx) => {
          const isDone = idx < activeStage;
          const isCurrent = idx === activeStage;
          return (
            <div
              key={stage.stepLabel}
              className={`h-1 rounded-full transition-colors duration-300 ${
                isDone
                  ? "bg-[var(--jade)]"
                  : isCurrent
                    ? "bg-[var(--ai)] animate-pulse"
                    : "bg-border"
              }`}
            />
          );
        })}
      </div>

      {/* Compact inline step labels */}
      <ol className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
        {stages.map((stage, idx) => {
          const isDone = idx < activeStage;
          const isCurrent = idx === activeStage;
          return (
            <li
              key={stage.stepLabel}
              className={`inline-flex items-center gap-1 text-[11px] transition-colors ${
                isDone
                  ? "font-medium text-[var(--jade-ink)]"
                  : isCurrent
                    ? "font-medium text-[var(--ai-ink)]"
                    : "text-muted-foreground/70"
              }`}
            >
              {isDone ? (
                <Check className="h-3 w-3 shrink-0 text-[var(--jade)]" aria-hidden="true" />
              ) : (
                <span
                  className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                    isCurrent ? "bg-[var(--ai)]" : "bg-border"
                  }`}
                  aria-hidden="true"
                />
              )}
              <span>{stage.stepLabel}</span>
            </li>
          );
        })}
      </ol>

      {slowWarmup && (
        <p className="mt-2 text-[11px] text-muted-foreground">
          Warming up legal AI models — the first question after idle can take ~15–25s.
        </p>
      )}
    </div>
  );
}
