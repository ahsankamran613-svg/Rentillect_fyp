"use client";

/**
 * Rentillect — Application Pipeline Progress Rail (Phase 3 / Module 3)
 *
 * Four-stage progression rail (`Submitted -> Verifying docs -> Shortlisted -> Accepted`)
 * for the tenant applications dossier, with a clear terminal ribbon when an
 * application is declined or withdrawn.
 */

import { Check, CircleSlash, XCircle } from "lucide-react";
import { PIPELINE_STAGES } from "@/lib/applicationMeta";
import type { ApplicationStatus } from "@/types";

const STAGE_INDEX: Record<string, number> = {
  submitted: 0,
  verifying_docs: 1,
  shortlisted: 2,
  accepted: 3,
};

interface ApplicationPipelineRailProps {
  status: ApplicationStatus;
}

export function ApplicationPipelineRail({
  status,
}: ApplicationPipelineRailProps) {
  if (status === "rejected" || status === "withdrawn") {
    const isRejected = status === "rejected";
    return (
      <div
        className={`flex items-center gap-2.5 rounded-md border px-3.5 py-2.5 text-xs font-medium ${
          isRejected
            ? "border-[var(--destructive)]/25 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]"
            : "border-border bg-background text-muted-foreground"
        }`}
      >
        {isRejected ? (
          <XCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
        ) : (
          <CircleSlash className="h-4 w-4 shrink-0" aria-hidden="true" />
        )}
        <span>
          {isRejected
            ? "Application declined by the landlord. You may apply to other available listings."
            : "Application withdrawn by you."}
        </span>
      </div>
    );
  }

  const activeIdx = STAGE_INDEX[status] ?? 0;

  return (
    <ol
      aria-label="Application progress"
      className="grid gap-3 sm:grid-cols-4"
    >
      {PIPELINE_STAGES.map((stage, idx) => {
        const isAccepted = status === "accepted";
        const isDone = idx < activeIdx || isAccepted;
        const isCurrent = idx === activeIdx && !isAccepted;

        return (
          <li key={stage.key} className="relative flex items-start gap-2.5 sm:flex-col sm:gap-1.5">
            <div className="flex items-center w-full gap-2">
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums border transition-colors ${
                  isAccepted
                    ? "border-[var(--jade)] bg-[var(--jade)] text-white"
                    : isDone
                      ? "border-primary bg-primary text-white"
                      : isCurrent
                        ? "border-primary bg-[var(--primary-soft)] text-primary"
                        : "border-input bg-card text-muted-foreground"
                }`}
              >
                {isDone ? (
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  idx + 1
                )}
              </span>

              {idx < PIPELINE_STAGES.length - 1 && (
                <span
                  aria-hidden="true"
                  className={`hidden sm:block h-[2px] flex-1 ${
                    isAccepted
                      ? "bg-[var(--jade)]"
                      : idx < activeIdx
                        ? "bg-primary"
                        : "bg-border"
                  }`}
                />
              )}
            </div>

            <div className="min-w-0">
              <p
                className={`text-xs font-semibold ${
                  isDone || isCurrent ? "text-foreground" : "text-muted-foreground"
                }`}
              >
                {stage.label}
              </p>
              <p className="text-[11px] leading-snug text-muted-foreground">
                {stage.description}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
