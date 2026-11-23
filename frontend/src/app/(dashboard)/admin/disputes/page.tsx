"use client";

/**
 * Rentillect — Admin Mediation Console Landing (Phase 1 RBAC / Phase 7 Expansion)
 *
 * Default post-login destination for Admin accounts (`/admin/disputes`),
 * gated behind the `admin` role in both DashboardLayout and FastAPI.
 */

import { Scale } from "lucide-react";
import { useAuthStore } from "@/stores/useAuthStore";

export default function AdminDisputesPage() {
  const profile = useAuthStore((s) => s.profile);
  const summary = useAuthStore((s) => s.summary);

  return (
    <div className="space-y-8">
      <header className="border-b border-[#D5DED8] pb-5 space-y-1">
        <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
          Disputes mediation queue
        </h1>
        <p className="text-sm text-[#4C5E56]">
          Signed in as {profile?.full_name || "Administrator"}. Review escalated
          tenancy disputes and chronological evidence packets.
        </p>
      </header>

      <section className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5 text-[#0F3D2E]">
            <Scale className="h-5 w-5" aria-hidden="true" />
            <h2 className="font-heading text-base font-semibold text-[#13201B]">
              Open escalated disputes
            </h2>
          </div>
          <span className="rounded-md bg-[#edf4f0] px-2.5 py-1 text-xs font-semibold tabular-nums text-[#0F3D2E]">
            {summary.open_disputes_count} open
          </span>
        </div>

        <p className="text-sm text-[#4C5E56] leading-relaxed">
          No escalated disputes require mediation yet. Full evidence packet
          review, account suspension controls, and master data management will
          connect to this console in Phase 7.
        </p>
      </section>
    </div>
  );
}
