/**
 * Rentillect — Phase 1 Parameterized Vitest Suite (Milestone M1)
 *
 * Tests Pakistani Zod validators (NADRA CNIC, +92/03 mobile phone, PK IBAN,
 * signup role constraints) and role-based route guards using `it.each(...)`.
 */

import { describe, expect, it } from "vitest";
import {
  canAccessPath,
  cnicSchema,
  getDefaultRouteForRoles,
  ibanSchema,
  isProtectedPath,
  phoneSchema,
  signupSchema,
} from "@/lib/validators";
import type { UserRole } from "@/types";

describe("Pakistani identity & banking Zod validators", () => {
  it.each([
    ["37405-1234567-1", true],
    ["61101-9876543-2", true],
    ["42101-0000001-9", true],
    ["3740512345671", false],
    ["3740-1234567-1", false],
    ["37405-123456-1", false],
    ["ABCDE-1234567-1", false],
  ])("cnicSchema(%s) -> valid=%s", (cnic, expected) => {
    expect(cnicSchema.safeParse(cnic).success).toBe(expected);
  });

  it.each([
    ["+923001234567", true],
    ["+92 321 9876543", true],
    ["03001234567", true],
    ["0345-7654321", true],
    ["+92211234567", false],
    ["0300123456", false],
    ["+14155550199", false],
    ["abc", false],
  ])("phoneSchema(%s) -> valid=%s", (phone, expected) => {
    expect(phoneSchema.safeParse(phone).success).toBe(expected);
  });

  it.each([
    ["PK36SCBL0000001123456702", true],
    ["pk36 mezn 0002 1201 0123 4567", true],
    ["PK36SCBL000000112345", false],
    ["US36SCBL0000001123456702", false],
    ["PKAASCBL0000001123456702", false],
  ])("ibanSchema(%s) -> valid=%s", (iban, expected) => {
    expect(ibanSchema.safeParse(iban).success).toBe(expected);
  });

  it.each([
    ["tenant", true],
    ["landlord", true],
    ["admin", false],
    ["superadmin", false],
  ])("signupSchema rejects non-public role=%s (valid=%s)", (role, expected) => {
    const result = signupSchema.safeParse({
      full_name: "Ali Khan",
      email: "ali@example.pk",
      password: "Password123!",
      role,
    });
    expect(result.success).toBe(expected);
  });
});

describe("Role-based route guards & default redirects", () => {
  it.each([
    ["/landlord", true],
    ["/landlord/properties", true],
    ["/tenant", true],
    ["/tenant/applications", true],
    ["/admin/disputes", true],
    ["/profile", true],
    ["/", false],
    ["/login", false],
    ["/signup", false],
    ["/properties", false],
  ])("isProtectedPath(%s) -> %s", (pathname, expected) => {
    expect(isProtectedPath(pathname)).toBe(expected);
  });

  it.each<[UserRole[], string]>([
    [["admin"], "/admin/disputes"],
    [["admin", "landlord"], "/admin/disputes"],
    [["landlord"], "/landlord"],
    [["landlord", "tenant"], "/landlord"],
    [["tenant"], "/tenant"],
    [[], "/profile"],
  ])("getDefaultRouteForRoles(%j) -> %s", (roles, expected) => {
    expect(getDefaultRouteForRoles(roles)).toBe(expected);
  });

  it.each<[string, UserRole[], boolean]>([
    ["/admin/disputes", ["admin"], true],
    ["/admin/disputes", ["landlord"], false],
    ["/admin/disputes", ["tenant"], false],
    ["/admin/disputes", ["landlord", "tenant"], false],
    ["/landlord", ["landlord"], true],
    ["/landlord", ["landlord", "tenant"], true],
    ["/landlord", ["tenant"], false],
    ["/tenant", ["tenant"], true],
    ["/tenant", ["landlord", "tenant"], true],
    ["/tenant", ["landlord"], false],
    ["/profile", ["tenant"], true],
    ["/profile", ["landlord"], true],
    ["/profile", ["admin"], true],
  ])("canAccessPath(%s, %j) -> %s", (pathname, roles, expected) => {
    expect(canAccessPath(pathname, roles)).toBe(expected);
  });
});
