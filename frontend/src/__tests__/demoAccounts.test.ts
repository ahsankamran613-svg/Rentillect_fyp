/**
 * Rentillect — Parameterized Unit Tests for Live Demo Personas & Admin Guardrail (Phase 8C)
 */

import { describe, expect, it } from "vitest";
import {
  DEMO_ACCOUNTS,
  hasOnlySafeNonAdminDemoAccounts,
} from "@/lib/demoAccounts";
import { canAccessPath, getDefaultRouteForRoles } from "@/lib/validators";

describe("Phase 8C Public Live Demo Accounts & Security Guardrail", () => {
  it("exposes exactly three non-admin demo personas (landlord, tenant, dual)", () => {
    expect(DEMO_ACCOUNTS.map((a) => a.id)).toEqual([
      "landlord",
      "tenant",
      "dual",
    ]);
    expect(hasOnlySafeNonAdminDemoAccounts()).toBe(true);
  });

  it("never exposes an admin persona or admin route in public demo accounts", () => {
    expect(
      hasOnlySafeNonAdminDemoAccounts([
        ...DEMO_ACCOUNTS,
        {
          id: "landlord",
          label: "Bad Admin",
          badge: "Admin",
          email: "admin@rentillect.pk",
          password: "secret",
          roles: ["landlord"],
          defaultRoute: "/landlord",
          summary: "Should be rejected by guardrail",
        },
      ])
    ).toBe(false);
  });

  it.each(DEMO_ACCOUNTS.map((acct) => [acct.id, acct] as const))(
    "persona '%s' has valid demo credentials, non-admin roles, and safe default route",
    (_id, acct) => {
      expect(acct.email).toMatch(/@demo\.rentillect\.pk$/);
      expect(acct.password.length).toBeGreaterThanOrEqual(8);
      expect(acct.roles.length).toBeGreaterThanOrEqual(1);
      expect((acct.roles as readonly string[]).includes("admin")).toBe(false);
      expect(canAccessPath("/admin/disputes", acct.roles)).toBe(false);
      expect(getDefaultRouteForRoles(acct.roles)).toBe(acct.defaultRoute);
    }
  );
});
