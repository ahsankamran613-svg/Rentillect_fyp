/**
 * Rentillect — Phase 6 Display Metadata & Accounting Helpers (Modules 7 & 8)
 *
 * Pure formatting, badge styling, settlement math, renewal escalation, and
 * maintenance triage taxonomy helpers shared across the Rent & Handover and
 * Maintenance workbenches (and covered by parameterized Vitest specs).
 */

import type {
  MaintenanceCategory,
  OtherDeductionItem,
  PaymentMethod,
  PaymentStatus,
  RepairResponsibility,
  SettlementStatus,
  TicketStatus,
  UrgencyLevel,
} from "@/types";

const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

export function formatRentPeriod(month: number, year: number): string {
  const idx = Math.max(1, Math.min(12, Math.round(month))) - 1;
  return `${MONTH_NAMES[idx]} ${year}`;
}

export const PAYMENT_METHOD_META: Record<
  PaymentMethod,
  { label: string; shortLabel: string; refPlaceholder: string; requiresRef: boolean }
> = {
  ibft: {
    label: "Bank transfer (IBFT)",
    shortLabel: "IBFT",
    refPlaceholder: "e.g. IBFT-MZN-994821",
    requiresRef: true,
  },
  raast: {
    label: "Raast instant payment",
    shortLabel: "Raast",
    refPlaceholder: "e.g. RAAST-20260405-441",
    requiresRef: true,
  },
  easypaisa_jazzcash: {
    label: "EasyPaisa / JazzCash",
    shortLabel: "Mobile wallet",
    refPlaceholder: "e.g. TID-8472910384",
    requiresRef: true,
  },
  crossed_cheque: {
    label: "Crossed cheque",
    shortLabel: "Cheque",
    refPlaceholder: "e.g. CHQ-0048192 (HBL)",
    requiresRef: true,
  },
  cash: {
    label: "Cash (acknowledged)",
    shortLabel: "Cash",
    refPlaceholder: "Optional receipt note",
    requiresRef: false,
  },
  govt_treasury_direct: {
    label: "Govt Treasury Direct (AGPR)",
    shortLabel: "Govt Treasury",
    refPlaceholder: "e.g. AGPR-BILL-2026-0419",
    requiresRef: true,
  },
};

export const PAYMENT_STATUS_META: Record<
  PaymentStatus,
  { label: string; badgeClass: string }
> = {
  paid: {
    label: "Paid & verified",
    badgeClass:
      "border-transparent bg-[var(--jade-soft)] text-[var(--jade-ink)]",
  },
  pending_verification: {
    label: "Pending verification",
    badgeClass:
      "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  unpaid: {
    label: "Unpaid",
    badgeClass: "border-transparent bg-muted text-muted-foreground",
  },
  overdue: {
    label: "Overdue",
    badgeClass:
      "border-transparent bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
  },
  waived: {
    label: "Waived",
    badgeClass: "border-transparent bg-muted text-muted-foreground",
  },
};

export const SETTLEMENT_STATUS_META: Record<
  SettlementStatus,
  { label: string; badgeClass: string }
> = {
  draft: {
    label: "Draft calculation",
    badgeClass: "border-transparent bg-muted text-muted-foreground",
  },
  proposed: {
    label: "Proposed to tenant",
    badgeClass:
      "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  accepted: {
    label: "Accepted by tenant",
    badgeClass:
      "border-transparent bg-[var(--jade-soft)] text-[var(--jade-ink)]",
  },
  settled: {
    label: "Refund settled",
    badgeClass: "border-[var(--jade)] bg-[var(--jade)] text-white",
  },
};

export function calculateSettlementPreview(params: {
  heldDeposit: number;
  unpaidRent: number;
  utilityDues: number;
  maintenanceDeduction: number;
  otherDeductions: OtherDeductionItem[];
}): {
  otherTotal: number;
  totalDeductions: number;
  netRefundable: number;
  shortfall: number;
} {
  const held = Math.max(0, Number(params.heldDeposit) || 0);
  const unpaid = Math.max(0, Number(params.unpaidRent) || 0);
  const utilities = Math.max(0, Number(params.utilityDues) || 0);
  const maintenance = Math.max(0, Number(params.maintenanceDeduction) || 0);
  const otherTotal = params.otherDeductions.reduce(
    (sum, item) => sum + Math.max(0, Number(item.amount) || 0),
    0
  );
  const totalDeductions = Math.round(unpaid + utilities + maintenance + otherTotal);
  const netRefundable = Math.max(0, Math.round(held - totalDeductions));
  const shortfall = Math.max(0, Math.round(totalDeductions - held));
  return { otherTotal, totalDeductions, netRefundable, shortfall };
}

export function calculateRenewedRent(
  currentRent: number,
  incrementPct: number
): number {
  const base = Math.max(0, Number(currentRent) || 0);
  const pct = Math.max(0, Number(incrementPct) || 0);
  return Math.round(base * (1 + pct / 100));
}

/**
 * Compute the non-overlapping start date for a lease renewal.
 * Inclusive calendar terms (e.g. 2026-09-01 to 2027-07-31) start the next day (2027-08-01).
 */
export function getNextRenewalStartDate(
  startIso: string | null | undefined,
  endIso: string | null | undefined
): string {
  if (!endIso) return "";
  const endDate = new Date(`${endIso.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(endDate.getTime())) return endIso;

  if (startIso) {
    const startDate = new Date(`${startIso.slice(0, 10)}T00:00:00Z`);
    if (!Number.isNaN(startDate.getTime())) {
      const nextDay = new Date(endDate.getTime() + 86_400_000);
      // Inclusive term when next day's day-of-month matches start day (or month-end clamp)
      if (
        nextDay.getUTCDate() === startDate.getUTCDate() ||
        nextDay.getUTCDate() === 1
      ) {
        return nextDay.toISOString().slice(0, 10);
      }
    }
  }
  return endIso.slice(0, 10);
}

/**
 * Format an estimated repair cost range consistently across list & detail views.
 */
export function formatEstimatedCostRange(
  min: number | null | undefined,
  max: number | null | undefined
): string {
  if (min == null) return "";
  const minFmt = Math.round(min).toLocaleString("en-PK");
  if (max != null && max > min) {
    return `Est. PKR ${minFmt} – ${Math.round(max).toLocaleString("en-PK")}`;
  }
  return `Est. PKR ${minFmt}`;
}

export const MAINTENANCE_CATEGORY_META: Record<
  MaintenanceCategory,
  { label: string }
> = {
  plumbing: { label: "Plumbing & sanitary" },
  electrical: { label: "Electrical & UPS" },
  hvac_ac: { label: "Inverter AC & HVAC" },
  structural_seepage: { label: "Roof & wall seepage" },
  gas_geyser: { label: "Gas line & geyser" },
  carpentry: { label: "Doors & carpentry" },
  general: { label: "General maintenance" },
};

export const URGENCY_META: Record<
  UrgencyLevel,
  { label: string; badgeClass: string }
> = {
  low: {
    label: "Low priority",
    badgeClass: "border-transparent bg-muted text-muted-foreground",
  },
  medium: {
    label: "Medium priority",
    badgeClass:
      "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  high: {
    label: "High priority",
    badgeClass:
      "border-[var(--brass)]/50 bg-[#FEF3C7] text-[var(--brass-ink)]",
  },
  emergency: {
    label: "Emergency",
    badgeClass:
      "border-transparent bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
  },
};

export const RESPONSIBILITY_META: Record<
  RepairResponsibility,
  { label: string; badgeClass: string; summary: string }
> = {
  landlord: {
    label: "Landlord pays",
    badgeClass: "border-transparent bg-[var(--primary-soft)] text-primary",
    summary: "Major or structural repair covered by the landlord under rent law.",
  },
  tenant: {
    label: "Tenant pays",
    badgeClass:
      "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
    summary: "Minor everyday upkeep or tenant-caused damage; can be adjusted from security deposit if landlord pays.",
  },
  shared: {
    label: "Shared cost",
    badgeClass:
      "border-transparent bg-[var(--ai-soft)] text-[var(--ai-ink)]",
    summary: "Cost split by mutual agreement between landlord and tenant.",
  },
};

export const TICKET_STATUS_META: Record<
  TicketStatus,
  { label: string; badgeClass: string }
> = {
  triaging: {
    label: "Analyzing",
    badgeClass:
      "border-transparent bg-[var(--ai-soft)] text-[var(--ai-ink)]",
  },
  awaiting_approval: {
    label: "Awaiting landlord approval",
    badgeClass:
      "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)]",
  },
  approved: {
    label: "Technician approved",
    badgeClass: "border-transparent bg-[var(--primary-soft)] text-primary",
  },
  in_progress: {
    label: "Repair in progress",
    badgeClass:
      "border-[var(--navy)]/25 bg-[var(--navy)]/10 text-[var(--navy)]",
  },
  completed: {
    label: "Completed",
    badgeClass: "border-[var(--jade)] bg-[var(--jade)] text-white",
  },
  rejected: {
    label: "Rejected",
    badgeClass:
      "border-transparent bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
  },
};

export const MAINTENANCE_COMPLAINT_EXAMPLES: Array<{
  language: "English" | "Roman Urdu";
  label: string;
  text: string;
}> = [
  {
    language: "Roman Urdu",
    label: "Roof seepage",
    text: "Master bedroom ki ceiling se pani tapak raha hai barish ke baad aur wall par seepage aa gayi hai.",
  },
  {
    language: "Roman Urdu",
    label: "Gas geyser fault",
    text: "Kitchen ka instant gas geyser ignite nahi ho raha aur pilot flame band ho jata hai.",
  },
  {
    language: "English",
    label: "Washroom tap broken",
    text: "The sink mixer tap handle in the guest bathroom snapped off and needs replacement.",
  },
  {
    language: "English",
    label: "UPS wiring trip",
    text: "Main distribution board breaker keeps tripping whenever the inverter AC starts.",
  },
];
