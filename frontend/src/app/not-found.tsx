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
    <div className="min-h-screen bg-[#F7F8F6] text-[#13201B] flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-lg border border-[#D5DED8] bg-white p-8 space-y-5">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#0F3D2E] tabular-nums">
            Error 404
          </p>
          <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
            Page not found
          </h1>
          <p className="text-sm text-[#4C5E56] leading-relaxed">
            The listing, tenancy record, or route you requested does not exist
            or may have been moved.
          </p>
        </div>

        <div className="flex flex-wrap gap-3 pt-1">
          <Link
            href="/properties"
            className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
          >
            <Building2 className="h-4 w-4" aria-hidden="true" />
            Browse listings
          </Link>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
          >
            <Home className="h-4 w-4" aria-hidden="true" />
            Home
          </Link>
        </div>
      </div>
    </div>
  );
}
