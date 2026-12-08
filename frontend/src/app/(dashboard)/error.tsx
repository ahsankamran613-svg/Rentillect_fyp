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
    <div className="rounded-xl border border-border bg-card shadow-xs p-7 space-y-4">
      <div className="flex items-center gap-2.5 text-[var(--destructive-ink)]">
        <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
        <h1 className="font-heading text-lg font-semibold text-foreground">
          Workspace view encountered an error
        </h1>
      </div>
      <p className="text-sm text-muted-foreground max-w-xl leading-relaxed">
        {error.message ||
          "We could not render this workspace panel. You can retry loading it or return to your profile."}
      </p>
      <div className="flex flex-wrap gap-3 pt-1">
        <button
          type="button"
          onClick={reset}
          className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry section
        </button>
        <Link
          href="/profile"
          className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
        >
          Open profile
        </Link>
      </div>
    </div>
  );
}
