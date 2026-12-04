/**
 * Rentillect — Shared React Query Keys & Auth Token Helper
 *
 * Centralizes cache keys for stale-while-revalidate queries across pages and
 * workspace tabs, and provides a single helper to read the active Supabase JWT.
 */

import { createClient } from "@/lib/supabase/client";
import type { PropertySearchFilters } from "@/types";

export const queryKeys = {
  cities: ["locations", "cities"] as const,
  areas: (cityId: number | undefined) => ["locations", "areas", cityId] as const,
  publicProperties: (filters: PropertySearchFilters) =>
    ["properties", "public", filters] as const,
  propertyMapPins: (filters: Omit<PropertySearchFilters, "page" | "page_size">) =>
    ["properties", "map-pins", filters] as const,
  myProperties: ["landlord", "properties"] as const,
  landlordPendingActions: ["landlord", "pending-actions"] as const,
  landlordApplications: ["landlord", "applications"] as const,
  myApplications: ["tenant", "applications"] as const,
  leases: (role?: "landlord" | "tenant") => ["leases", role ?? "all"] as const,
  leaseDetail: (leaseId: string) => ["leases", "detail", leaseId] as const,
  leasePayments: (leaseId: string) => ["leases", leaseId, "payments"] as const,
  leaseHandovers: (leaseId: string) => ["leases", leaseId, "handovers"] as const,
  leaseSettlement: (leaseId: string) => ["leases", leaseId, "settlement"] as const,
  leaseRentBundle: (leaseId: string) => ["leases", leaseId, "rent-bundle"] as const,
  leaseMaintenanceBundle: (leaseId: string) =>
    ["leases", leaseId, "maintenance-bundle"] as const,
  leaseAiState: (leaseId: string) => ["leases", leaseId, "ai-state"] as const,
};

export async function getRequiredAccessToken(
  expiredMessage = "Session expired. Please sign in again."
): Promise<string> {
  const {
    data: { session },
  } = await createClient().auth.getSession();
  if (!session?.access_token) {
    throw new Error(expiredMessage);
  }
  return session.access_token;
}
