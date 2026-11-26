"use client";

/**
 * Rentillect — Dashboard Error Boundary (Phase 8C / Resilience)
 *
 * Isolates runtime errors inside Landlord, Tenant, or Admin workspace routes
 * so users can recover immediately without losing their navigation context.
 */

import { useEffect } from "react";
import Link from "next/link";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface DashboardErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function DashboardError({ error, reset }: DashboardErrorProps) {
  useEffect(() => {
    console.error("Rentillect dashboard error boundary:", error);
  }, [error]);

  return (
    <div className="rounded-lg border border-[#D5DED8] bg-white p-7 space-y-4">
      <div className="flex items-center gap-2.5 text-[#991b1b]">
        <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
        <h1 className="font-heading text-lg font-semibold text-[#13201B]">
          Workspace view encountered an error
        </h1>
      </div>
      <p className="text-sm text-[#4C5E56] max-w-xl leading-relaxed">
        {error.message ||
          "We could not render this workspace panel. You can retry loading it or return to your profile."}
      </p>
      <div className="flex flex-wrap gap-3 pt-1">
        <button
          type="button"
          onClick={reset}
          className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry section
        </button>
        <Link
          href="/profile"
          className="rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
        >
          Open profile
        </Link>
      </div>
    </div>
  );
}
