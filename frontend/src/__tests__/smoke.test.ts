/**
 * Rentillect — Phase 0 Parameterized Vitest Smoke Suite
 *
 * Verifies the Vitest test harness and core formatting/URL helpers using
 * data-driven `it.each(...)` test cases per Section 4B of implementation_plan.md.
 */

import { describe, expect, it } from "vitest";
import { API_BASE_URL, formatPKR } from "@/lib/api";

describe("Phase 0 core utilities", () => {
  it.each([
    [0, "PKR 0"],
    [45000, "PKR 45,000"],
    [115000, "PKR 115,000"],
    [1250000, "PKR 1,250,000"],
    [-500, "PKR 0"],
  ])("formatPKR(%s) -> %s", (input, expected) => {
    expect(formatPKR(input)).toBe(expected);
  });

  it("defaults API_BASE_URL to local FastAPI v1 prefix", () => {
    expect(API_BASE_URL).toMatch(/\/api\/v1$/);
  });
});
