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
    <div className="min-h-screen bg-[#F7F8F6] text-[#13201B] flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-lg border border-[#D5DED8] bg-white p-7 space-y-4">
        <div className="flex items-center gap-2.5 text-[#991b1b]">
          <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
          <h1 className="font-heading text-lg font-semibold text-[#13201B]">
            Something went wrong
          </h1>
        </div>
        <p className="text-sm text-[#4C5E56] leading-relaxed">
          {error.message ||
            "An unexpected error interrupted this page. Your tenancy records remain safe."}
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={reset}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Try again
          </button>
          <Link
            href="/"
            className="rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
          >
            Return home
          </Link>
        </div>
      </div>
    </div>
  );
}
