"use client";

/**
 * Rentillect — Tenant Lease Workspace Page (Phase 4 / Module 5)
 *
 * Loads the authenticated tenant's active or drafted lease directly into the
 * unified `LeaseWorkspace` (with a compact selector if the tenant holds
 * multiple lease records), enabling draft/signed PDF downloads, compliance
 * step tracking, notice generation, and private vault uploads.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FileText, Loader2 } from "lucide-react";

import { LeaseWorkspace } from "@/components/leases/LeaseWorkspace";
import { ApiError, fetchLeaseDetail, fetchLeases } from "@/lib/api";
import { getLeaseStatusLabel } from "@/lib/leaseMeta";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import type { LeaseDetail, LeaseSummary } from "@/types";

export default function TenantLeasePage() {
  const profile = useAuthStore((s) => s.profile);

  const [summaries, setSummaries] = useState<LeaseSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeLease, setActiveLease] = useState<LeaseDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTenantLeases = useCallback(async (preferredId?: string | null) => {
    setError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setError("Session expired. Sign in again to view your lease.");
        return;
      }
      const list = await fetchLeases(session.access_token, "tenant");
      setSummaries(list);

      if (list.length === 0) {
        setSelectedId(null);
        setActiveLease(null);
        return;
      }

      const targetId =
        preferredId && list.some((l) => l.id === preferredId)
          ? preferredId
          : (list.find((l) => l.status === "active") ?? list[0]).id;

      setSelectedId(targetId);
      const detail = await fetchLeaseDetail(session.access_token, targetId);
      setActiveLease(detail);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not load your lease workspace."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTenantLeases();
  }, [loadTenantLeases]);

  async function handleSelectLease(nextId: string) {
    setLoading(true);
    await loadTenantLeases(nextId);
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2.5 rounded-lg border border-[#D5DED8] bg-white p-10 text-sm text-[#4C5E56]">
        <Loader2 className="h-4 w-4 animate-spin text-[#0F3D2E]" />
        <span>Loading your lease workspace...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-sm text-[#991B1B]"
      >
        {error}
      </div>
    );
  }

  if (!activeLease) {
    return (
      <div className="space-y-6">
        <header className="border-b border-[#D5DED8] pb-5 space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
            My lease
          </h1>
          <p className="text-sm text-[#4C5E56]">
            Access your executed lease agreement, statutory compliance checklist,
            and private document vault once a landlord drafts your lease.
          </p>
        </header>

        <section className="rounded-lg border border-[#D5DED8] bg-white p-10 space-y-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-md border border-[#D5DED8] bg-[#F7F8F6] text-[#0F3D2E]">
            <FileText className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1 max-w-[58ch]">
            <h2 className="font-heading text-base font-semibold text-[#13201B]">
              No active or draft lease yet
            </h2>
            <p className="text-sm text-[#4C5E56]">
              Apply to a listing and upload your NADRA Smart CNIC for
              verification. Once the landlord accepts your application and drafts
              the lease, it will appear here immediately.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link
              href="/tenant/applications"
              className="rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
            >
              Check my applications
            </Link>
            <Link
              href="/properties"
              className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
            >
              Browse listings
            </Link>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {summaries.length > 1 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#D5DED8] bg-white px-4 py-3">
          <span className="text-xs font-medium text-[#4C5E56]">
            Select lease record ({summaries.length})
          </span>
          <select
            aria-label="Select lease record"
            value={selectedId || activeLease.id}
            onChange={(e) => void handleSelectLease(e.target.value)}
            className="rounded-md border border-[#CBD6CF] bg-white px-3 py-1.5 text-xs text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
          >
            {summaries.map((item) => (
              <option key={item.id} value={item.id}>
                {item.property?.title || "Lease"} ({getLeaseStatusLabel(item.status)})
              </option>
            ))}
          </select>
        </div>
      )}

      <LeaseWorkspace
        lease={activeLease}
        currentUserId={profile?.id || activeLease.tenant_id}
        onRefresh={() => loadTenantLeases(activeLease.id)}
      />
    </div>
  );
}
