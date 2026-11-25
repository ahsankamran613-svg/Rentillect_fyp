/**
 * Rentillect — Phase 3 Parameterized Vitest Suite (Milestone M3)
 *
 * Tests Pakistani tenancy application Zod validation (2 distinct witnesses with
 * valid 13-digit CNICs & +92/03 mobile numbers), PBS/SBP rent-to-income bracket
 * descriptions, and role-based route access for `/tenant/applications` and
 * `/landlord/applications`.
 */

import { describe, expect, it } from "vitest";

import { describeRentToIncome } from "@/lib/applicationMeta";
import { applicationFormSchema, canAccessPath } from "@/lib/validators";
import type { UserRole } from "@/types";

const BASE_APPLICATION = {
  occupancy_type: "family" as const,
  household_size: 4,
  income_source: "salaried" as const,
  occupation: "Software Engineer",
  employer_or_institution: "Systems Limited",
  monthly_income: 350000,
  move_in_date: "2026-12-01",
  intended_months: 11,
  guarantors: [
    {
      name: "Usman Tariq",
      cnic: "61101-2222222-3",
      phone: "+923001234567",
      relation: "Brother",
    },
    {
      name: "Bilal Ahmed",
      cnic: "37405-3333333-5",
      phone: "03217654321",
      relation: "Colleague",
    },
  ],
  additional_notes: "Long-term family tenancy.",
};

describe("Phase 3 Pakistani tenancy application Zod schema", () => {
  it.each<[string, Record<string, unknown>, boolean]>([
    ["valid 2-witness Pakistani application", {}, true],
    [
      "duplicate witness CNICs rejected",
      {
        guarantors: [
          BASE_APPLICATION.guarantors[0],
          { ...BASE_APPLICATION.guarantors[1], cnic: "61101-2222222-3" },
        ],
      },
      false,
    ],
    [
      "only 1 witness rejected",
      { guarantors: [BASE_APPLICATION.guarantors[0]] },
      false,
    ],
    [
      "malformed witness CNIC rejected",
      {
        guarantors: [
          { ...BASE_APPLICATION.guarantors[0], cnic: "6110122222223" },
          BASE_APPLICATION.guarantors[1],
        ],
      },
      false,
    ],
    [
      "non-Pakistani witness phone rejected",
      {
        guarantors: [
          { ...BASE_APPLICATION.guarantors[0], phone: "+14155550199" },
          BASE_APPLICATION.guarantors[1],
        ],
      },
      false,
    ],
    ["missing employer/institution rejected", { employer_or_institution: "" }, false],
    ["negative monthly income rejected", { monthly_income: -1000 }, false],
    ["zero monthly income allowed for sponsor verification", { monthly_income: 0 }, true],
    ["invalid move-in date format rejected", { move_in_date: "01-12-2026" }, false],
  ])("%s -> valid=%s", (_label, overrides, expected) => {
    const res = applicationFormSchema.safeParse({
      ...BASE_APPLICATION,
      ...overrides,
    });
    expect(res.success).toBe(expected);
  });
});

describe("PBS HIES / UN-Habitat / SBP rent-to-income bracket helper", () => {
  it.each<[number, number, number | null, "positive" | "neutral" | "caution"]>([
    [90000, 300000, 30, "positive"],
    [105000, 300000, 35, "positive"],
    [135000, 300000, 45, "neutral"],
    [165000, 300000, 55, "caution"],
    [210000, 300000, 70, "caution"],
    [100000, 0, null, "caution"],
  ])(
    "describeRentToIncome(rent=%s, income=%s) -> pct=%s tone=%s",
    (rent, income, expectedPct, expectedTone) => {
      const res = describeRentToIncome(rent, income);
      expect(res.percent).toBe(expectedPct);
      expect(res.tone).toBe(expectedTone);
    }
  );
});

describe("Phase 3 dashboard route guards", () => {
  it.each<[string, UserRole[], boolean]>([
    ["/tenant/applications", ["tenant"], true],
    ["/tenant/applications", ["landlord"], false],
    ["/tenant/applications", ["landlord", "tenant"], true],
    ["/landlord/applications", ["landlord"], true],
    ["/landlord/applications", ["tenant"], false],
    ["/landlord/applications", ["landlord", "tenant"], true],
  ])("canAccessPath(%s, %j) -> %s", (pathname, roles, expected) => {
    expect(canAccessPath(pathname, roles)).toBe(expected);
  });
});
