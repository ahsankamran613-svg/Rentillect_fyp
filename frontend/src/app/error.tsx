"use client";

/**
 * Rentillect — Root Application Error Boundary (Phase 8C / Resilience)
 *
 * Catches unexpected runtime errors across public routes and renders a calm,
 * actionable recovery surface with a one-click retry and safe navigation links.
 */

import { useEffect } from "react";
import Link from "next/link";
import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorBoundaryProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function RootError({ error, reset }: ErrorBoundaryProps) {
  useEffect(() => {
    console.error("Rentillect root error boundary:", error);
  }, [error]);

  return (
    <div className="min-h-screen bg-background text-foreground flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-xl border border-border bg-card shadow-xs p-7 space-y-4">
        <div className="flex items-center gap-2.5 text-[var(--destructive-ink)]">
          <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
          <h1 className="font-heading text-lg font-semibold text-foreground">
            Something went wrong
          </h1>
        </div>
        <p className="text-sm text-muted-foreground leading-relaxed">
          {error.message ||
            "An unexpected error interrupted this page. Your tenancy records remain safe."}
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={reset}
            className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Try again
          </button>
          <Link
            href="/"
            className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
          >
            Return home
          </Link>
        </div>
      </div>
    </div>
  );
}
