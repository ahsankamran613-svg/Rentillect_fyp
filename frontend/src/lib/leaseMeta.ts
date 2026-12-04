/**
 * Rentillect — Lease & Compliance Vault Metadata Helpers (Phase 4 / Module 5)
 *
 * Centralizes human-readable Lease status labels, Vault document category
 * labels (mapping database `kiraya_nama_draft` to "Lease draft"), statutory
 * deadline formatting, and Registration Act Sec. 17 helpers.
 */

import type {
  LegalJurisdiction,
  LeaseStatus,
  NoticeType,
  VaultDocCategory,
} from "@/types";

export const LEASE_STATUS_META: Record<
  LeaseStatus,
  { label: string; badgeClass: string }
> = {
  draft: {
    label: "Draft lease",
    badgeClass:
      "border-[var(--brass)]/35 bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  pending_signatures: {
    label: "Pending signatures",
    badgeClass:
      "border-[var(--brass)]/35 bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  active: {
    label: "Active lease",
    badgeClass: "border-[var(--jade)] bg-[var(--jade)] text-white",
  },
  renewed: {
    label: "Renewed",
    badgeClass:
      "border-[var(--jade)]/30 bg-[var(--jade-soft)] text-[var(--jade-ink)]",
  },
  expired: {
    label: "Expired",
    badgeClass: "border-border bg-muted text-muted-foreground",
  },
  terminated: {
    label: "Terminated",
    badgeClass:
      "border-[var(--destructive)]/30 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
  },
};

export const VAULT_CATEGORY_OPTIONS: Array<{
  value: VaultDocCategory;
  label: string;
}> = [
  { value: "kiraya_nama_draft", label: "Lease draft" },
  { value: "signed_estamp_lease", label: "Signed E-Stamp lease" },
  { value: "police_verification_receipt", label: "Police verification" },
  { value: "notice_to_vacate", label: "Notice to vacate" },
  { value: "renewal_notice", label: "Renewal offer" },
  { value: "rent_receipt", label: "Rent receipt" },
  { value: "utility_handover_photo", label: "Utility handover" },
  { value: "security_settlement_statement", label: "Security settlement" },
  { value: "cnic_copy", label: "CNIC copy" },
  { value: "other", label: "Other record" },
];

export const NOTICE_TYPE_OPTIONS: Array<{
  value: NoticeType;
  label: string;
  description: string;
}> = [
  {
    value: "police_registration_sheet",
    label: "Police registration data sheet",
    description:
      "Printable tenant, landlord, and two-witness packet formatted for your local police station or tenant registration office.",
  },
  {
    value: "notice_to_vacate",
    label: "Formal notice to vacate",
    description:
      "Written notice citing lease dates, agreed notice period, utility meter handover, and security deposit refund.",
  },
  {
    value: "renewal_offer",
    label: "Lease renewal offer",
    description:
      "Formal renewal letter calculating revised PKR monthly rent for the next tenancy term.",
  },
];

const POLICE_FILING_BY_JURISDICTION: Partial<Record<LegalJurisdiction, string>> = {
  punjab: "Punjab Police Khidmat Markaz or local police station",
  sindh: "Sindh Police TRUST portal or local police station",
  islamabad: "ICT Police Khidmat Markaz (Islamabad) or local police station",
  kpk: "KP Police Citizen Portal or local police station",
  balochistan: "local Police Station in Balochistan",
  cantonment: "Cantonment Police Station and Cantonment Board office",
};

export function getNoticeTypeDescription(
  noticeType: NoticeType,
  jurisdiction?: LegalJurisdiction | null
): string {
  if (noticeType === "police_registration_sheet" && jurisdiction) {
    const authority = POLICE_FILING_BY_JURISDICTION[jurisdiction];
    if (authority) {
      return `Printable tenant, landlord, and two-witness packet formatted for ${authority}.`;
    }
  }
  return (
    NOTICE_TYPE_OPTIONS.find((opt) => opt.value === noticeType)?.description ?? ""
  );
}

export function getLeaseStatusLabel(status: LeaseStatus): string {
  return LEASE_STATUS_META[status]?.label ?? status;
}

export function getVaultCategoryLabel(category: VaultDocCategory | string): string {
  return (
    VAULT_CATEGORY_OPTIONS.find((item) => item.value === category)?.label ??
    category.replace(/_/g, " ")
  );
}

/**
 * Determine whether a lease term triggers compulsory Sub-Registrar registration
 * under Section 17 of the Registration Act, 1908.
 */
export function requiresSubRegistrarRegistration(durationMonths: number): boolean {
  return Number.isFinite(durationMonths) && durationMonths >= 12;
}

/**
 * Suggest a balanced default notice period (15 days for 1-2 month stays, 30 days otherwise).
 */
export function defaultNoticePeriodDays(durationMonths: number): number {
  return durationMonths <= 2 ? 15 : 30;
}

/**
 * Format statutory deadline days in clear user-facing wording (e.g., "24 hours", "48 hours", "15 days").
 */
export function formatStatutoryDeadline(days: number | null): string | null {
  if (days == null || days <= 0) return null;
  if (days === 1) return "24-hour window";
  if (days === 2) return "48-hour window";
  return `${days}-day window`;
}

/**
 * Format an ISO date string cleanly for legal folio display (e.g., "15 Jan 2026").
 */
export function formatLeaseDate(iso: string | null | undefined): string {
  if (!iso) return "TBD";
  const parsed = new Date(`${iso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
