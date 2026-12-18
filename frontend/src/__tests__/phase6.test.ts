/**
 * Rentillect — Parameterized Phase 6 Frontend Tests (Modules 7 & 8 / M6)
 *
 * Verifies rent period formatting, live Security Deposit Settlement math
 * (including zero-floor clamping & shortfall calculation), renewal rent
 * escalation, and bilingual maintenance complaint starters.
 */

import { describe, expect, it } from "vitest";
import {
  calculateRenewedRent,
  calculateSettlementPreview,
  formatEstimatedCostRange,
  formatRentPeriod,
  getNextRenewalStartDate,
  MAINTENANCE_CATEGORY_META,
  MAINTENANCE_COMPLAINT_EXAMPLES,
  PAYMENT_METHOD_META,
  PAYMENT_STATUS_META,
  RESPONSIBILITY_META,
  SETTLEMENT_STATUS_META,
  TICKET_STATUS_META,
  URGENCY_META,
} from "@/lib/phase6Meta";

describe("Phase 6 Rent Ledger, Settlement & Maintenance helpers", () => {
  it.each([
    [1, 2026, "January 2026"],
    [4, 2026, "April 2026"],
    [12, 2026, "December 2026"],
    [0, 2026, "January 2026"],
    [15, 2027, "December 2027"],
  ])("formatRentPeriod(%i, %i) === %s", (month, year, expected) => {
    expect(formatRentPeriod(month, year)).toBe(expected);
  });

  it.each([
    {
      label: "zero deductions",
      held: 230_000,
      unpaid: 0,
      utilities: 0,
      maintenance: 0,
      other: [],
      expectedTotal: 0,
      expectedRefund: 230_000,
      expectedShortfall: 0,
    },
    {
      label: "partial deductions across all buckets",
      held: 230_000,
      unpaid: 115_000,
      utilities: 6_500,
      maintenance: 3_500,
      other: [{ reason: "Missing remote", amount: 2_000 }],
      expectedTotal: 127_000,
      expectedRefund: 103_000,
      expectedShortfall: 0,
    },
    {
      label: "deductions exceeding deposit clamped to PKR 0 with shortfall",
      held: 150_000,
      unpaid: 115_000,
      utilities: 25_000,
      maintenance: 15_000,
      other: [{ reason: "Broken glass door", amount: 10_000 }],
      expectedTotal: 165_000,
      expectedRefund: 0,
      expectedShortfall: 15_000,
    },
  ])(
    "calculateSettlementPreview handles $label",
    ({
      held,
      unpaid,
      utilities,
      maintenance,
      other,
      expectedTotal,
      expectedRefund,
      expectedShortfall,
    }) => {
      const result = calculateSettlementPreview({
        heldDeposit: held,
        unpaidRent: unpaid,
        utilityDues: utilities,
        maintenanceDeduction: maintenance,
        otherDeductions: other,
      });
      expect(result.totalDeductions).toBe(expectedTotal);
      expect(result.netRefundable).toBe(expectedRefund);
      expect(result.shortfall).toBe(expectedShortfall);
    }
  );

  it.each([
    [115_000, 10, 126_500],
    [100_000, 0, 100_000],
    [80_000, 12.5, 90_000],
    [0, 10, 0],
  ])("calculateRenewedRent(%i, %d%%) === %i", (base, pct, expected) => {
    expect(calculateRenewedRent(base, pct)).toBe(expected);
  });

  it("exposes complete Pakistani payment, settlement, and maintenance taxonomy maps", () => {
    expect(Object.keys(PAYMENT_METHOD_META)).toEqual([
      "ibft",
      "raast",
      "easypaisa_jazzcash",
      "crossed_cheque",
      "cash",
      "govt_treasury_direct",
    ]);
    expect(Object.keys(PAYMENT_STATUS_META)).toEqual([
      "paid",
      "pending_verification",
      "unpaid",
      "overdue",
      "waived",
    ]);
    expect(Object.keys(SETTLEMENT_STATUS_META)).toEqual([
      "draft",
      "proposed",
      "accepted",
      "settled",
    ]);
    expect(Object.keys(MAINTENANCE_CATEGORY_META)).toEqual([
      "plumbing",
      "electrical",
      "hvac_ac",
      "structural_seepage",
      "gas_geyser",
      "carpentry",
      "general",
    ]);
    expect(Object.keys(URGENCY_META)).toEqual([
      "low",
      "medium",
      "high",
      "emergency",
    ]);
    expect(Object.keys(RESPONSIBILITY_META)).toEqual([
      "landlord",
      "tenant",
      "shared",
    ]);
    expect(Object.keys(TICKET_STATUS_META)).toEqual([
      "triaging",
      "awaiting_approval",
      "approved",
      "in_progress",
      "completed",
      "rejected",
    ]);
  });

  it("provides both English and Roman Urdu maintenance complaint examples", () => {
    const langs = new Set(
      MAINTENANCE_COMPLAINT_EXAMPLES.map((item) => item.language)
    );
    expect(langs.has("English")).toBe(true);
    expect(langs.has("Roman Urdu")).toBe(true);
  });

  it("computes non-overlapping next-day renewal start date for inclusive calendar terms", () => {
    expect(getNextRenewalStartDate("2026-09-01", "2027-07-31")).toBe("2027-08-01");
    expect(getNextRenewalStartDate("2026-09-01", "2027-08-01")).toBe("2027-08-01");
  });

  it("formats estimated repair cost range consistently", () => {
    expect(formatEstimatedCostRange(6500, 14000)).toBe("Est. PKR 6,500 – 14,000");
    expect(formatEstimatedCostRange(4500, null)).toBe("Est. PKR 4,500");
    expect(formatEstimatedCostRange(null, null)).toBe("");
  });
});
