/**
 * Rentillect — Global 404 Not Found Page (Phase 8C / Resilience)
 *
 * Clean deed-ledger fallback when a visitor opens an invalid route or a
 * removed property/lease link.
 */

import Link from "next/link";
import { Building2, Home } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-background text-foreground flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-xl border border-border bg-card shadow-xs p-8 space-y-5">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-primary tabular-nums">
            Error 404
          </p>
          <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
            Page not found
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed">
            The listing, tenancy record, or route you requested does not exist
            or may have been moved.
          </p>
        </div>

        <div className="flex flex-wrap gap-3 pt-1">
          <Link
            href="/properties"
            className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            <Building2 className="h-4 w-4" aria-hidden="true" />
            Browse listings
          </Link>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
          >
            <Home className="h-4 w-4" aria-hidden="true" />
            Home
          </Link>
        </div>
      </div>
    </div>
  );
}
