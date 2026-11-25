/**
 * Rentillect — Parameterized Lease & Compliance Vault Frontend Tests (Phase 4 / M4)
 *
 * Verifies Registration Act Sec. 17 threshold logic, default notice period rules,
 * statutory deadline labels, and strict "Lease" terminology (zero "Kiraya Nama").
 */

import { describe, expect, it } from "vitest";
import {
  defaultNoticePeriodDays,
  formatStatutoryDeadline,
  getVaultCategoryLabel,
  NOTICE_TYPE_OPTIONS,
  requiresSubRegistrarRegistration,
  VAULT_CATEGORY_OPTIONS,
} from "@/lib/leaseMeta";

describe("Phase 4 Lease & Compliance metadata helpers", () => {
  it.each([
    [1, false],
    [3, false],
    [6, false],
    [11, false],
    [12, true],
    [24, true],
    [60, true],
  ])(
    "requiresSubRegistrarRegistration(%i months) === %s",
    (months, expected) => {
      expect(requiresSubRegistrarRegistration(months)).toBe(expected);
    }
  );

  it.each([
    [1, 15],
    [2, 15],
    [3, 30],
    [6, 30],
    [11, 30],
    [12, 30],
  ])(
    "defaultNoticePeriodDays(%i months) === %i days",
    (months, expected) => {
      expect(defaultNoticePeriodDays(months)).toBe(expected);
    }
  );

  it.each([
    [1, "24-hour window"],
    [2, "48-hour window"],
    [15, "15-day window"],
    [30, "30-day window"],
    [null, null],
    [0, null],
  ])("formatStatutoryDeadline(%s) === %s", (days, expected) => {
    expect(formatStatutoryDeadline(days)).toBe(expected);
  });

  it("maps database enum `kiraya_nama_draft` to 'Lease draft' with zero Kiraya Nama labels", () => {
    expect(getVaultCategoryLabel("kiraya_nama_draft")).toBe("Lease draft");

    for (const opt of VAULT_CATEGORY_OPTIONS) {
      expect(opt.label.toLowerCase()).not.toContain("kiraya");
    }
    for (const notice of NOTICE_TYPE_OPTIONS) {
      expect(notice.label.toLowerCase()).not.toContain("kiraya");
      expect(notice.description.toLowerCase()).not.toContain("kiraya");
    }
  });
});
