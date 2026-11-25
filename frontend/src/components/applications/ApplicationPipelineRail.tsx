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
            ? "border-[#991B1B]/25 bg-[#FEF2F2] text-[#991B1B]"
            : "border-[#D5DED8] bg-[#F7F8F6] text-[#4C5E56]"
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
        const isDone = idx < activeIdx || status === "accepted";
        const isCurrent = idx === activeIdx && status !== "accepted";

        return (
          <li key={stage.key} className="relative flex items-start gap-2.5 sm:flex-col sm:gap-1.5">
            <div className="flex items-center w-full gap-2">
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums border transition-colors ${
                  isDone
                    ? "border-[#0F3D2E] bg-[#0F3D2E] text-white"
                    : isCurrent
                      ? "border-[#0F3D2E] bg-[#EDF4F0] text-[#0F3D2E]"
                      : "border-[#CBD6CF] bg-white text-[#4C5E56]"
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
                    idx < activeIdx ? "bg-[#0F3D2E]" : "bg-[#D5DED8]"
                  }`}
                />
              )}
            </div>

            <div className="min-w-0">
              <p
                className={`text-xs font-semibold ${
                  isDone || isCurrent ? "text-[#13201B]" : "text-[#4C5E56]"
                }`}
              >
                {stage.label}
              </p>
              <p className="text-[11px] leading-snug text-[#4C5E56]">
                {stage.description}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
