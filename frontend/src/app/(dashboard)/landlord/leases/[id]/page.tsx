"use client";

/**
 * Rentillect — Landlord Lease Workspace Detail Page (Phase 4 / Module 5)
 *
 * Loads a single lease by ID with short-lived signed URLs for draft/signed PDFs,
 * compliance checklist steps, and private vault records, rendering them inside
 * the unified `LeaseWorkspace`.
 */

import { useCallback } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";

import { LeaseWorkspace } from "@/components/leases/LeaseWorkspace";
import { ApiError, fetchLeaseDetail } from "@/lib/api";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import { useAuthStore } from "@/stores/useAuthStore";

export default function LandlordLeaseDetailPage() {
  const params = useParams<{ id: string }>();
  const leaseId = typeof params?.id === "string" ? params.id : "";
  const profile = useAuthStore((s) => s.profile);
  const queryClient = useQueryClient();

  const {
    data: lease,
    isLoading: loading,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.leaseDetail(leaseId),
    enabled: Boolean(leaseId),
    queryFn: async () => {
      const token = await getRequiredAccessToken(
        "Session expired. Sign in again to open this lease."
      );
      return fetchLeaseDetail(token, leaseId);
    },
  });

  const error =
    queryError instanceof ApiError || queryError instanceof Error
      ? queryError.message
      : null;

  const handleRefresh = useCallback(async () => {
    await refetch();
    void queryClient.invalidateQueries({ queryKey: queryKeys.leases("landlord") });
    void queryClient.invalidateQueries({ queryKey: queryKeys.landlordPendingActions });
  }, [queryClient, refetch]);

  if (loading) {
    return (
      <div className="flex items-center gap-2.5 rounded-xl border border-border bg-card shadow-xs p-10 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        <span>Loading lease workspace...</span>
      </div>
    );
  }

  if (error || !lease) {
    return (
      <div className="rounded-xl border border-border bg-card shadow-xs p-8 space-y-4">
        <p className="text-sm font-medium text-[var(--destructive-ink)]">
          {error || "Lease agreement not found."}
        </p>
        <Link
          href="/landlord/leases"
          className="inline-block rounded-md border border-border bg-card px-3.5 py-2 text-xs font-medium text-foreground hover:bg-muted"
        >
          Return to leases
        </Link>
      </div>
    );
  }

  return (
    <LeaseWorkspace
      lease={lease}
      currentUserId={profile?.id || lease.landlord_id}
      backHref="/landlord/leases"
      backLabel="Back to leases"
      onRefresh={handleRefresh}
    />
  );
}
