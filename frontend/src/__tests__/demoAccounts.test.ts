/**
 * Rentillect — Parameterized Unit Tests for Live Demo Personas & Admin Guardrail (Phase 8C)
 */

import { describe, expect, it } from "vitest";
import {
  DEMO_ACCOUNTS,
  DEMO_REVIEWER_TOUR,
  hasOnlySafeNonAdminDemoAccounts,
  isDemoAccountEmail,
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
          personaName: "Admin",
          badge: "Admin",
          email: "admin@rentillect.pk",
          password: "secret",
          roles: ["landlord"],
          defaultRoute: "/landlord",
          summary: "Should be rejected by guardrail",
          highlights: [],
        },
      ])
    ).toBe(false);
  });

  it.each(DEMO_ACCOUNTS.map((acct) => [acct.id, acct] as const))(
    "persona '%s' has valid demo credentials, non-admin roles, highlights, and safe default route",
    (_id, acct) => {
      expect(acct.email).toMatch(/@demo\.rentillect\.pk$/);
      expect(acct.personaName.length).toBeGreaterThan(3);
      expect(acct.highlights.length).toBeGreaterThanOrEqual(2);
      expect(acct.password.length).toBeGreaterThanOrEqual(8);
      expect(acct.roles.length).toBeGreaterThanOrEqual(1);
      expect((acct.roles as readonly string[]).includes("admin")).toBe(false);
      expect(canAccessPath("/admin/disputes", acct.roles)).toBe(false);
      expect(getDefaultRouteForRoles(acct.roles)).toBe(acct.defaultRoute);
    }
  );

  it("identifies only the 3 public demo accounts in isDemoAccountEmail (never admin or regular users)", () => {
    expect(isDemoAccountEmail("landlord@demo.rentillect.pk")).toBe(true);
    expect(isDemoAccountEmail("TENANT@demo.rentillect.pk")).toBe(true);
    expect(isDemoAccountEmail("dual@demo.rentillect.pk")).toBe(true);
    expect(isDemoAccountEmail("admin@rentillect.pk")).toBe(false);
    expect(isDemoAccountEmail("user@gmail.com")).toBe(false);
    expect(isDemoAccountEmail(null)).toBe(false);
  });

  it("provides a 5-step reviewer tour covering all 3 personas with non-admin routes", () => {
    expect(DEMO_REVIEWER_TOUR).toHaveLength(5);
    const personasCovered = new Set(DEMO_REVIEWER_TOUR.map((s) => s.personaId));
    expect(personasCovered).toEqual(new Set(["landlord", "tenant", "dual"]));
    for (const step of DEMO_REVIEWER_TOUR) {
      expect(step.href.startsWith("/")).toBe(true);
      expect(step.href.startsWith("/admin")).toBe(false);
    }
  });
});
