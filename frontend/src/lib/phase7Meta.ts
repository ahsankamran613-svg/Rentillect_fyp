/**
 * Rentillect — Phase 7 Display Metadata & Pure Helpers (Module 9 + Admin Console)
 *
 * Centralizes labels, badge treatments, structured chat event card routing,
 * timestamp formatting, and dispute/law taxonomy helpers for both UI components
 * and parameterized Vitest specs.
 */

import type {
  AttachmentTag,
  ChatMessage,
  DisputeCategory,
  DisputeStatus,
  LawCategory,
  LegalJurisdiction,
} from "@/types";

export const ATTACHMENT_TAG_META: Record<
  AttachmentTag,
  { label: string; shortLabel: string; badgeClass: string }
> = {
  payment_proof: {
    label: "Payment slip / proof",
    shortLabel: "Payment proof",
    badgeClass: "border-[#0F3D2E]/30 bg-[#EDF4F0] text-[#0F3D2E]",
  },
  utility_bill: {
    label: "Electricity or gas bill",
    shortLabel: "Utility bill",
    badgeClass: "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]",
  },
  repair_photo: {
    label: "Maintenance / repair photo",
    shortLabel: "Repair photo",
    badgeClass: "border-[#1F5C48]/30 bg-[#EEF2EF] text-[#13201B]",
  },
  document: {
    label: "General tenancy document",
    shortLabel: "Document",
    badgeClass: "border-[#CBD6CF] bg-[#F7F8F6] text-[#4C5E56]",
  },
};

export const DISPUTE_CATEGORY_META: Record<
  DisputeCategory,
  { label: string; summary: string }
> = {
  security_deposit: {
    label: "Security deposit deduction",
    summary: "Disagreement over move-out refund or itemized repair deductions",
  },
  rent_payment: {
    label: "Rent payment or receipt",
    summary: "Unverified transfer slip, missing statutory receipt, or rent amount dispute",
  },
  maintenance_liability: {
    label: "Maintenance responsibility",
    summary: "Dispute over whether structural or routine repairs fall on landlord or tenant",
  },
  illegal_eviction_or_utility_cut: {
    label: "Unlawful eviction or utility cut",
    summary: "Premature vacate threat, lock change, or disconnection of electricity/gas/water",
  },
  fraudulent_listing_or_id: {
    label: "Fraudulent listing or identity",
    summary: "Misrepresented property ownership, forged CNIC, or deceptive listing terms",
  },
  other: {
    label: "Other tenancy dispute",
    summary: "Any other contractual or statutory breach requiring platform mediation",
  },
};

export const DISPUTE_STATUS_META: Record<
  DisputeStatus,
  { label: string; badgeClass: string }
> = {
  open: {
    label: "Open queue",
    badgeClass: "border-[#B45309]/40 bg-[#FFFBEB] text-[#92400E]",
  },
  under_mediation: {
    label: "Under mediation",
    badgeClass: "border-[#1F5C48]/35 bg-[#EDF4F0] text-[#0F3D2E]",
  },
  resolved: {
    label: "Resolved",
    badgeClass: "border-[#0F3D2E]/40 bg-[#0F3D2E] text-white",
  },
  dismissed: {
    label: "Dismissed",
    badgeClass: "border-[#CBD6CF] bg-[#EEF2EF] text-[#4C5E56]",
  },
};

export const LAW_CATEGORY_META: Record<LawCategory, { label: string }> = {
  rent_increase: { label: "Rent increase & fair rent" },
  eviction: { label: "Eviction & grounds" },
  security_deposit: { label: "Security deposit" },
  maintenance: { label: "Maintenance & repairs" },
  utilities: { label: "Utilities & meters" },
  registration_stamp: { label: "Registration & stamp duty" },
  police_verification: { label: "Police verification" },
  rent_receipts: { label: "Statutory rent receipts" },
  subletting: { label: "Subletting & assignment" },
  dispute_resolution: { label: "Tribunal & dispute resolution" },
};

export const JURISDICTION_FILTER_OPTIONS: Array<{
  value: LegalJurisdiction;
  label: string;
}> = [
  { value: "punjab", label: "Punjab (PRPA 2009)" },
  { value: "sindh", label: "Sindh (SRPO 1979)" },
  { value: "islamabad", label: "Islamabad ICT (IRRO 2001)" },
  { value: "kpk", label: "Khyber Pakhtunkhwa" },
  { value: "balochistan", label: "Balochistan" },
  { value: "cantonment", label: "Cantonments Act 1963" },
  { value: "federal", label: "Federal baseline statutes" },
];

/**
 * Resolve the target Lease Workspace URL for a clickable inline chat event card.
 */
export function resolveChatCardHref(
  message: Pick<ChatMessage, "message_type" | "action_payload">,
  viewerRole: "landlord" | "tenant",
  fallbackLeaseId?: string | null
): string | null {
  const payload = message.action_payload ?? {};
  const leaseId =
    (typeof payload.lease_id === "string" && payload.lease_id) ||
    fallbackLeaseId ||
    null;

  if (!leaseId) return null;

  const basePath =
    viewerRole === "landlord" ? `/landlord/leases/${leaseId}` : "/tenant/lease";

  if (message.message_type === "payment_card") {
    return `${basePath}?tab=payments`;
  }
  if (message.message_type === "maintenance_card") {
    return `${basePath}?tab=maintenance`;
  }
  if (message.message_type === "notice_card") {
    return `${basePath}?tab=agreement`;
  }
  return basePath;
}

/**
 * Format an ISO timestamp into a compact, readable Pakistani date-time stamp.
 */
export function formatChatTimestamp(iso: string | null | undefined): string {
  if (!iso) return "";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso.slice(0, 16).replace("T", " ");
  return dt.toLocaleString("en-PK", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

/**
 * Parse a comma-separated Pakistani sector/area list into clean unique entries.
 */
export function parseServiceAreasInput(raw: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(",")) {
    const clean = part.trim();
    if (clean && !seen.has(clean.toLowerCase())) {
      seen.add(clean.toLowerCase());
      out.push(clean);
    }
  }
  return out;
}

/**
 * Validate whether an Admin dispute closure requires non-empty resolution notes.
 */
export function canSubmitDisputeResolution(
  status: "under_mediation" | "resolved" | "dismissed",
  resolutionNotes: string
): boolean {
  if (status === "under_mediation") return true;
  return resolutionNotes.trim().length >= 5;
}
