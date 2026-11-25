"use client";

/**
 * Rentillect — Landlord Workspace Overview (Phase 1 / Module 1)
 *
 * Displays the landlord's account readiness, summary counters, and quick links
 * to complete Pakistani identity/banking details before listing properties.
 */

import Link from "next/link";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { useAuthStore } from "@/stores/useAuthStore";

export default function LandlordDashboardPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

  const profileReady = Boolean(
    profile?.cnic && profile?.phone && profile?.permanent_address
  );

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D5DED8] pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
            Landlord workspace
          </h1>
          <p className="text-sm text-[#4C5E56]">
            Welcome back, {profile?.full_name || "Landlord"}. Manage your
            properties, tenant screening, and flexible-term lease compliance.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link
            href="/landlord/applications"
            className="rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
          >
            Review applicants
          </Link>
          <Link
            href="/landlord/properties"
            className="rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
          >
            View properties
          </Link>
          <Link
            href="/landlord/properties/new"
            className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
          >
            Add property
          </Link>
        </div>
      </header>

      {!profileReady ? (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#B45309]/35 bg-[#fffbeb] p-5">
          <div className="flex items-start gap-3">
            <AlertTriangle
              className="h-5 w-5 text-[#B45309] mt-0.5 shrink-0"
              aria-hidden="true"
            />
            <div className="space-y-0.5">
              <h2 className="font-heading text-sm font-semibold text-[#78350f]">
                Complete your CNIC &amp; bank details
              </h2>
              <p className="text-sm text-[#92400e]">
                Add your NADRA CNIC, permanent address, and payout IBAN so
                lease drafts auto-fill accurately.
              </p>
            </div>
          </div>
          <Link
            href="/profile"
            className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
          >
            Complete profile
          </Link>
        </section>
      ) : (
        <section className="flex items-center gap-2.5 rounded-lg border border-[#0F3D2E]/25 bg-[#edf4f0] px-4 py-3 text-sm text-[#0F3D2E]">
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Identity profile complete (CNIC{" "}
            <span className="tabular-nums font-medium">{profile?.cnic}</span>).
          </span>
        </section>
      )}

      <section className="grid gap-px bg-[#D5DED8] border border-[#D5DED8] rounded-lg overflow-hidden sm:grid-cols-3">
        <div className="bg-white p-5 space-y-1">
          <p className="text-xs text-[#4C5E56]">Listed properties</p>
          <p className="font-heading text-2xl font-semibold tabular-nums text-[#13201B]">
            {summary.properties_count}
          </p>
        </div>
        <div className="bg-white p-5 space-y-1">
          <p className="text-xs text-[#4C5E56]">Active leases</p>
          <p className="font-heading text-2xl font-semibold tabular-nums text-[#13201B]">
            {summary.active_leases_count}
          </p>
        </div>
        <div className="bg-white p-5 space-y-1">
          <p className="text-xs text-[#4C5E56]">Open disputes</p>
          <p className="font-heading text-2xl font-semibold tabular-nums text-[#13201B]">
            {summary.open_disputes_count}
          </p>
        </div>
      </section>
    </div>
  );
}
