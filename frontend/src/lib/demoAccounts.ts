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

export type DemoPersonaId = "landlord" | "tenant" | "dual";

export interface DemoAccountSpec {
  id: DemoPersonaId;
  label: string;
  personaName: string;
  badge: string;
  email: string;
  password: string;
  roles: Exclude<UserRole, "admin">[];
  defaultRoute: "/landlord" | "/tenant";
  summary: string;
  highlights: readonly string[];
}

export interface DemoTourStep {
  id: string;
  personaId: DemoPersonaId;
  title: string;
  detail: string;
  href: string;
}

export const DEMO_ACCOUNTS: readonly DemoAccountSpec[] = [
  {
    id: "landlord",
    label: "Demo Landlord",
    personaName: "Chaudhry Tariq Mehmood",
    badge: "Landlord",
    email: "landlord@demo.rentillect.pk",
    password: "DemoLandlord#2026",
    roles: ["landlord"],
    defaultRoute: "/landlord",
    summary:
      "Active Islamabad lease (92/100 AI), flagged Cantt draft (52/100 catching illegal clauses), 2 competing applicants & pending Raast slip.",
    highlights: ["IRRO 92/100 AI", "Cantt Draft 52/100", "2 Applicants"],
  },
  {
    id: "tenant",
    label: "Demo Tenant",
    personaName: "Amina Siddiqui",
    badge: "Tenant",
    email: "tenant@demo.rentillect.pk",
    password: "DemoTenant#2026",
    roles: ["tenant"],
    defaultRoute: "/tenant",
    summary:
      "Active Sector F-10/3 lease with instant pre-cached Smart Lease AI (EN & Roman Urdu Q&A), rent receipts, repairs & live chat.",
    highlights: ["EN / Roman Urdu AI", "Rent Receipts", "Repair Triage"],
  },
  {
    id: "dual",
    label: "Demo Dual-Role",
    personaName: "Hamza Javed Qureshi",
    badge: "Landlord ⇄ Tenant",
    email: "dual@demo.rentillect.pk",
    password: "DemoDual#2026",
    roles: ["landlord", "tenant"],
    defaultRoute: "/landlord",
    summary:
      "Month-11 Lahore (PRPA) lease ready for Deposit Settlement/Renewal, incoming applicant & Tenant-side Cantt application.",
    highlights: ["Switch Roles", "Month-11 Settlement", "PRPA 2009"],
  },
] as const;

export const DEMO_REVIEWER_TOUR: readonly DemoTourStep[] = [
  {
    id: "map-atlas",
    personaId: "landlord",
    title: "Explore 50 Listings & 6 Rent Laws on Map",
    detail:
      "Compare Provincial/ICT listings (Multani Cobalt) against Cantonment Boards (Burnished Brass) across 45 Pakistani sectors.",
    href: "/properties",
  },
  {
    id: "screening-drawer",
    personaId: "landlord",
    title: "Compare Verified vs. Flagged CNIC Applicants",
    detail:
      "Open the Rawalpindi Cantt applicants to see Advisory Fit ranking, OpenCV blur/glare warnings, and Zero-Gatekeeping.",
    href: "/landlord/applications",
  },
  {
    id: "smart-lease-ai",
    personaId: "landlord",
    title: "Inspect Clean (92/100) vs. Flagged Cantt (52/100) AI Audits",
    detail:
      "Open Agreements & Docs to see PII-redacted clauses and Smart Lease AI catching unlawful utility-cutoff & lockout terms.",
    href: "/landlord/leases",
  },
  {
    id: "tenant-bilingual-qa",
    personaId: "tenant",
    title: "Experience Tenant Smart Lease AI, Raast Slips & Repairs",
    detail:
      "Switch to Amina Siddiqui's lease for pre-cached Roman Urdu Q&A with clickable clause citations, rent receipts, and seepage triage.",
    href: "/tenant/lease?tab=ai",
  },
  {
    id: "dual-settlement",
    personaId: "dual",
    title: "Test Dual-Role Switching & Month-11 Deposit Settlement",
    detail:
      "Inspect Hamza's expiring Gulberg III (PRPA 2009) lease with move-out meter readings, PKR 210,300 refund calculator, and role switcher.",
    href: "/landlord/leases",
  },
] as const;

/**
 * Strictly identifies one of the 3 public `@demo.rentillect.pk` accounts.
 * Never matches Platform Admin (`admin@rentillect.pk`) or regular user accounts.
 */
export function isDemoAccountEmail(email?: string | null): boolean {
  if (!email) return false;
  const normalized = email.trim().toLowerCase();
  return DEMO_ACCOUNTS.some((acct) => acct.email.toLowerCase() === normalized);
}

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
