"use client";

/**
 * Rentillect — Public Navigation Header (Phase 2 / Module 2)
 *
 * Shared Pure Deed top bar for public entry and property discovery routes.
 * Detects an active Supabase session client-side so signed-in users can jump
 * directly back into their workspace.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createClient } from "@/lib/supabase/client";

export function PublicHeader() {
  const pathname = usePathname();
  const [hasSession, setHasSession] = useState(false);

  useEffect(() => {
    let active = true;
    createClient()
      .auth.getSession()
      .then(({ data }) => {
        if (active) setHasSession(Boolean(data.session));
      })
      .catch(() => {
        // Ignore unconfigured client in offline static tests
      });
    return () => {
      active = false;
    };
  }, []);

  const isListings = pathname === "/properties" || pathname.startsWith("/properties/");

  return (
    <header className="sticky top-0 z-30 border-b border-[#D5DED8] bg-white">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-5 py-3.5 sm:px-6">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#0F3D2E] text-white font-heading text-sm font-bold">
              R
            </span>
            <span className="font-heading text-lg font-semibold text-[#13201B]">
              Rentillect
            </span>
          </Link>

          <nav className="flex items-center gap-1" aria-label="Public navigation">
            <Link
              href="/properties"
              className={`rounded-md px-2.5 py-1.5 text-xs sm:px-3 sm:text-sm font-medium transition-colors ${
                isListings
                  ? "bg-[#edf4f0] text-[#0F3D2E]"
                  : "text-[#4C5E56] hover:bg-[#F7F8F6] hover:text-[#13201B]"
              }`}
            >
              <span className="sm:hidden">Listings</span>
              <span className="hidden sm:inline">Browse listings</span>
            </Link>
          </nav>
        </div>

        <nav className="flex items-center gap-2.5">
          {hasSession ? (
            <>
              <Link
                href="/landlord/properties"
                className="hidden sm:inline-flex rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
              >
                List a property
              </Link>
              <Link
                href="/profile"
                className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
              >
                Open workspace
              </Link>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="rounded-md px-3.5 py-2 text-sm font-medium text-[#13201B] hover:bg-[#EDF2EE]"
              >
                Sign in
              </Link>
              <Link
                href="/signup"
                className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
              >
                Create account
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
