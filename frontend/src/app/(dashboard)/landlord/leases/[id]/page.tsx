"use client";

/**
 * Rentillect — Landlord Lease Workspace Detail Page (Phase 4 / Module 5)
 *
 * Loads a single lease by ID with short-lived signed URLs for draft/signed PDFs,
 * compliance checklist steps, and private vault records, rendering them inside
 * the unified `LeaseWorkspace`.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Loader2 } from "lucide-react";

import { LeaseWorkspace } from "@/components/leases/LeaseWorkspace";
import { ApiError, fetchLeaseDetail } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import type { LeaseDetail } from "@/types";

export default function LandlordLeaseDetailPage() {
  const params = useParams<{ id: string }>();
  const leaseId = typeof params?.id === "string" ? params.id : "";
  const profile = useAuthStore((s) => s.profile);

  const [lease, setLease] = useState<LeaseDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!leaseId) return;
    setError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to open this lease.");
        return;
      }
      const detail = await fetchLeaseDetail(session.access_token, leaseId);
      setLease(detail);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not load this lease workspace."
      );
    } finally {
      setLoading(false);
    }
  }, [leaseId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  if (loading) {
    return (
      <div className="flex items-center gap-2.5 rounded-lg border border-border bg-white p-10 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        <span>Loading lease workspace...</span>
      </div>
    );
  }

  if (error || !lease) {
    return (
      <div className="rounded-lg border border-border bg-white p-8 space-y-4">
        <p className="text-sm font-medium text-[var(--destructive-ink)]">
          {error || "Lease agreement not found."}
        </p>
        <Link
          href="/landlord/leases"
          className="inline-block rounded-md border border-input bg-white px-3.5 py-2 text-xs font-medium text-foreground hover:bg-background"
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
      onRefresh={loadDetail}
    />
  );
}
