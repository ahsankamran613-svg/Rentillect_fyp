/**
 * Rentillect — Public Live Demo Personas Registry (Phase 8C / Viva Polish)
 *
 * Supplies the 1-click "Explore Live Demo" credentials on `/login` so examiners
 * and visitors can inspect the complete Pakistani rental lifecycle without
 * manual registration.
 *
 * SECURITY GUARDRAIL:
 * Platform Admin accounts MUST NEVER be listed here or exposed via 1-click
 * login. Admin remains manual-login only so public visitors cannot suspend
 * demo accounts or mutate master law/vendor tables.
 */

import type { UserRole } from "@/types";

export interface DemoAccountSpec {
  id: "landlord" | "tenant" | "dual";
  label: string;
  badge: string;
  email: string;
  password: string;
  roles: Exclude<UserRole, "admin">[];
  defaultRoute: "/landlord" | "/tenant";
  summary: string;
}

export const DEMO_ACCOUNTS: readonly DemoAccountSpec[] = [
  {
    id: "landlord",
    label: "Demo Landlord",
    badge: "Landlord",
    email: "landlord@demo.rentillect.pk",
    password: "DemoLandlord#2026",
    roles: ["landlord"],
    defaultRoute: "/landlord",
    summary:
      "Owns Islamabad & Cantt listings, an active 11-month lease with Smart Lease AI, and a pending applicant.",
  },
  {
    id: "tenant",
    label: "Demo Tenant",
    badge: "Tenant",
    email: "tenant@demo.rentillect.pk",
    password: "DemoTenant#2026",
    roles: ["tenant"],
    defaultRoute: "/tenant",
    summary:
      "Active tenancy with ready-to-use Smart Lease AI, rent receipts, repairs & live chat.",
  },
  {
    id: "dual",
    label: "Demo Dual-Role",
    badge: "Landlord ⇄ Tenant",
    email: "dual@demo.rentillect.pk",
    password: "DemoDual#2026",
    roles: ["landlord", "tenant"],
    defaultRoute: "/landlord",
    summary:
      "Both roles enabled to test switching between Landlord & Tenant views (prevents applying to your own property).",
  },
] as const;

/**
 * Runtime invariant confirming zero Admin accounts are exposed in the public
 * demo login panel.
 */
export function hasOnlySafeNonAdminDemoAccounts(
  accounts: readonly DemoAccountSpec[] = DEMO_ACCOUNTS
): boolean {
  return accounts.every(
    (acct) =>
      !(acct.roles as readonly string[]).includes("admin") &&
      !acct.email.toLowerCase().includes("admin") &&
      !acct.defaultRoute.startsWith("/admin")
  );
}
