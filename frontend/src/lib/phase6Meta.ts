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
};

export const PAYMENT_STATUS_META: Record<
  PaymentStatus,
  { label: string; badgeClass: string }
> = {
  paid: {
    label: "Paid & verified",
    badgeClass: "border-[#0F3D2E]/30 bg-[#EDF4F0] text-[#0F3D2E]",
  },
  pending_verification: {
    label: "Pending verification",
    badgeClass: "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]",
  },
  unpaid: {
    label: "Unpaid",
    badgeClass: "border-[#D5DED8] bg-[#F7F8F6] text-[#4C5E56]",
  },
  overdue: {
    label: "Overdue",
    badgeClass: "border-[#B91C1C]/35 bg-[#FEF2F2] text-[#991B1B]",
  },
  waived: {
    label: "Waived",
    badgeClass: "border-[#CBD6CF] bg-[#EEF2EF] text-[#4C5E56]",
  },
};

export const SETTLEMENT_STATUS_META: Record<
  SettlementStatus,
  { label: string; badgeClass: string }
> = {
  draft: {
    label: "Draft calculation",
    badgeClass: "border-[#D5DED8] bg-[#F7F8F6] text-[#4C5E56]",
  },
  proposed: {
    label: "Proposed to tenant",
    badgeClass: "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]",
  },
  accepted: {
    label: "Accepted by tenant",
    badgeClass: "border-[#1F5C48]/35 bg-[#EDF4F0] text-[#0F3D2E]",
  },
  settled: {
    label: "Refund settled",
    badgeClass: "border-[#0F3D2E]/40 bg-[#0F3D2E] text-white",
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
    badgeClass: "border-[#D5DED8] bg-[#F7F8F6] text-[#4C5E56]",
  },
  medium: {
    label: "Medium priority",
    badgeClass: "border-[#B45309]/25 bg-[#FFFBEB] text-[#92400E]",
  },
  high: {
    label: "High priority",
    badgeClass: "border-[#B45309]/45 bg-[#FEF3C7] text-[#92400E]",
  },
  emergency: {
    label: "Emergency",
    badgeClass: "border-[#B91C1C]/40 bg-[#FEF2F2] text-[#991B1B]",
  },
};

export const RESPONSIBILITY_META: Record<
  RepairResponsibility,
  { label: string; badgeClass: string; summary: string }
> = {
  landlord: {
    label: "Landlord liable",
    badgeClass: "border-[#0F3D2E]/30 bg-[#EDF4F0] text-[#0F3D2E]",
    summary: "Structural or major utility repair covered by Landlord.",
  },
  tenant: {
    label: "Tenant liable",
    badgeClass: "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]",
    summary: "Minor consumable or tenant-caused repair; eligible for security deduction if Landlord pays.",
  },
  shared: {
    label: "Shared liability",
    badgeClass: "border-[#1F5C48]/30 bg-[#EEF2EF] text-[#13201B]",
    summary: "Cost split by mutual agreement between both parties.",
  },
};

export const TICKET_STATUS_META: Record<
  TicketStatus,
  { label: string; badgeClass: string }
> = {
  triaging: {
    label: "Analyzing",
    badgeClass: "border-[#D5DED8] bg-[#F7F8F6] text-[#4C5E56]",
  },
  awaiting_approval: {
    label: "Awaiting landlord approval",
    badgeClass: "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]",
  },
  approved: {
    label: "Technician approved",
    badgeClass: "border-[#1F5C48]/30 bg-[#EDF4F0] text-[#0F3D2E]",
  },
  in_progress: {
    label: "Repair in progress",
    badgeClass: "border-[#0F3D2E]/35 bg-[#E5EDE8] text-[#0F3D2E]",
  },
  completed: {
    label: "Completed",
    badgeClass: "border-[#0F3D2E]/40 bg-[#0F3D2E] text-white",
  },
  rejected: {
    label: "Rejected",
    badgeClass: "border-[#B91C1C]/35 bg-[#FEF2F2] text-[#991B1B]",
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
