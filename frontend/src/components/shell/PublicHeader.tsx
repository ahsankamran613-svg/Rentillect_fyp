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
import { fetchMyProfile } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { getDefaultRouteForRoles } from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";
import type { UserRole } from "@/types";

export function PublicHeader() {
  const pathname = usePathname();
  const storeRoles = useAuthStore((s) => s.roles);
  const [hasSession, setHasSession] = useState(false);
  const [resolvedRoles, setResolvedRoles] = useState<UserRole[]>([]);

  useEffect(() => {
    let active = true;
    createClient()
      .auth.getSession()
      .then(async ({ data }) => {
        if (!active) return;
        const session = data.session;
        setHasSession(Boolean(session));
        if (session?.access_token && storeRoles.length === 0) {
          try {
            const me = await fetchMyProfile(session.access_token);
            if (active) setResolvedRoles(me.roles);
          } catch {
            // Fall back cleanly if profile fetch fails on public page
          }
        }
      })
      .catch(() => {
        // Ignore unconfigured client in offline static tests
      });
    return () => {
      active = false;
    };
  }, [storeRoles.length]);

  const effectiveRoles = storeRoles.length > 0 ? storeRoles : resolvedRoles;
  const isLandlord = effectiveRoles.includes("landlord");
  const workspaceHref =
    effectiveRoles.length > 0
      ? getDefaultRouteForRoles(effectiveRoles)
      : "/profile";

  const isListings =
    pathname === "/properties" || pathname.startsWith("/properties/");

  return (
    <header className="sticky top-0 z-30 border-b border-[#D5DED8] bg-white">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-2 px-3.5 py-3 sm:gap-4 sm:px-6 sm:py-3.5">
        <div className="flex items-center gap-2.5 sm:gap-6 min-w-0">
          <Link href="/" className="flex items-center gap-2 shrink-0">
            <span className="flex h-7 w-7 sm:h-8 sm:w-8 items-center justify-center rounded-md bg-[#0F3D2E] text-white font-heading text-xs sm:text-sm font-bold">
              R
            </span>
            <span className="font-heading text-base sm:text-lg font-semibold text-[#13201B]">
              Rentillect
            </span>
          </Link>

          <nav className="flex items-center gap-1" aria-label="Public navigation">
            <Link
              href="/properties"
              className={`rounded-md px-2 py-1.5 text-xs sm:px-3 sm:text-sm font-medium whitespace-nowrap transition-colors ${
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

        <nav className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
          {hasSession ? (
            <>
              {isLandlord && (
                <Link
                  href="/landlord/properties"
                  className="hidden sm:inline-flex rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-sm font-medium whitespace-nowrap text-[#13201B] hover:bg-[#F7F8F6]"
                >
                  List a property
                </Link>
              )}
              <Link
                href={workspaceHref}
                className="rounded-md bg-[#0F3D2E] px-3 py-1.5 sm:px-4 sm:py-2 text-xs sm:text-sm font-medium whitespace-nowrap text-white hover:bg-[#1F5C48]"
              >
                Open workspace
              </Link>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="rounded-md px-2.5 py-1.5 sm:px-3.5 sm:py-2 text-xs sm:text-sm font-medium whitespace-nowrap text-[#13201B] hover:bg-[#EDF2EE]"
              >
                Sign in
              </Link>
              <Link
                href="/signup"
                className="rounded-md bg-[#0F3D2E] px-2.5 py-1.5 sm:px-4 sm:py-2 text-xs sm:text-sm font-medium whitespace-nowrap text-white hover:bg-[#1F5C48]"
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
