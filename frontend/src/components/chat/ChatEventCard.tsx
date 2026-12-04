"use client";

/**
 * Rentillect — Structured Lifecycle Event Slip (Phase 7 / Module 9)
 *
 * Signature visual element of the Tenancy Correspondence stream: renders
 * `payment_card`, `maintenance_card`, `notice_card`, and `system_event` records
 * as crisp hairline-bordered docket slips with a domain-coded Jade / Brass /
 * Cobalt vertical spine and direct click-through links to the Lease Workspace tab.
 */

import Link from "next/link";
import { FileCheck2, Info, Receipt, Wrench } from "lucide-react";

import { formatPKR } from "@/lib/api";
import { formatChatTimestamp, resolveChatCardHref } from "@/lib/phase7Meta";
import type { ChatMessage } from "@/types";

interface ChatEventCardProps {
  message: ChatMessage;
  viewerRole: "landlord" | "tenant";
  fallbackLeaseId?: string | null;
}

export function ChatEventCard({
  message,
  viewerRole,
  fallbackLeaseId,
}: ChatEventCardProps) {
  const payload = message.action_payload ?? {};
  const targetHref = resolveChatCardHref(message, viewerRole, fallbackLeaseId);

  const isPayment = message.message_type === "payment_card";
  const isMaintenance = message.message_type === "maintenance_card";
  const isNotice = message.message_type === "notice_card";

  const spineColor = isPayment
    ? "border-l-[var(--jade)]"
    : isMaintenance
      ? "border-l-[var(--brass)]"
      : isNotice
        ? "border-l-primary"
        : "border-l-muted-foreground";

  const iconColor = isPayment
    ? "text-[var(--jade)]"
    : isMaintenance
      ? "text-[var(--brass)]"
      : isNotice
        ? "text-primary"
        : "text-muted-foreground";

  const kindLabel = isPayment
    ? "Rent & deposit"
    : isMaintenance
      ? "Repair request"
      : isNotice
        ? "Official notice"
        : "Tenancy update";

  const actionLabel = isPayment
    ? "Open rent payments"
    : isMaintenance
      ? "View repair request"
      : isNotice
        ? "Open in vault"
        : "Open agreement";

  const Icon = isPayment
    ? Receipt
    : isMaintenance
      ? Wrench
      : isNotice
        ? FileCheck2
        : Info;

  const amountVal =
    typeof payload.amount === "number"
      ? payload.amount
      : typeof payload.net_refundable === "number"
        ? payload.net_refundable
        : null;

  const statusText =
    typeof payload.status === "string"
      ? payload.status.replace(/_/g, " ")
      : null;

  return (
    <div className="my-2.5 flex justify-center min-w-0">
      <article
        className={`w-full max-w-xl min-w-0 overflow-hidden rounded-lg border border-border border-l-[3px] ${spineColor} bg-card shadow-xs px-4 py-3`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 pb-1.5 border-b border-[var(--divider)]">
          <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-foreground">
            <Icon
              className={`h-3.5 w-3.5 shrink-0 ${iconColor}`}
              aria-hidden="true"
            />
            <span>{kindLabel}</span>
            {statusText && (
              <span className="rounded border border-border bg-background px-2 py-0.5 text-[11px] font-medium capitalize text-muted-foreground">
                {statusText}
              </span>
            )}
          </div>
          <time className="text-[11px] tabular-nums text-muted-foreground">
            {formatChatTimestamp(message.created_at)}
          </time>
        </div>

        <p className="mt-2 text-sm text-foreground leading-relaxed break-words">
          {message.content || "Tenancy update recorded."}
        </p>

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
            {message.sender_name && <span>Logged by {message.sender_name}</span>}
            {amountVal !== null && (
              <span className="font-semibold tabular-nums text-primary">
                {formatPKR(amountVal)}
              </span>
            )}
            {typeof payload.transaction_ref === "string" &&
              payload.transaction_ref && (
                <span className="tabular-nums text-muted-foreground">
                  Ref {payload.transaction_ref}
                </span>
              )}
          </div>

          {targetHref && (
            <Link
              href={targetHref}
              className="font-medium text-primary underline underline-offset-4 hover:text-[var(--primary-hover)]"
            >
              {actionLabel}
            </Link>
          )}
        </div>
      </article>
    </div>
  );
}
