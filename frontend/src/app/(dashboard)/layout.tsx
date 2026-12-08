"use client";

/**
 * Rentillect — Authenticated Dashboard Layout (Phase 1 / Module 1)
 *
 * Hydrates the Zustand auth store from Supabase Auth + FastAPI `/profiles/me`,
 * synchronizes the active sidebar view with the URL, blocks suspended accounts,
 * and enforces role-based route guards (403 Forbidden on unauthorized `/admin/*`).
 */

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Ban, Loader2, ShieldAlert } from "lucide-react";

import { AppShell } from "@/components/shell/AppShell";
import { ApiError, fetchMyProfile } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { canAccessPath, getDefaultRouteForRoles } from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();

  const hydrated = useAuthStore((s) => s.hydrated);
  const roles = useAuthStore((s) => s.roles);
  const suspendedReason = useAuthStore((s) => s.suspendedReason);
  const hydrateFromMe = useAuthStore((s) => s.hydrateFromMe);
  const setActiveView = useAuthStore((s) => s.setActiveView);
  const setSuspended = useAuthStore((s) => s.setSuspended);
  const reset = useAuthStore((s) => s.reset);

  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadSession() {
      try {
        const supabase = createClient();
        const {
          data: { session },
        } = await supabase.auth.getSession();

        if (!session) {
          reset();
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
          return;
        }

        const me = await fetchMyProfile(session.access_token);
        if (!active) return;

        const viewHint = pathname.startsWith("/admin")
          ? "admin"
          : pathname.startsWith("/landlord")
            ? "landlord"
            : pathname.startsWith("/tenant")
              ? "tenant"
              : undefined;

        hydrateFromMe(me, viewHint);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 403 && err.reason) {
          setSuspended(err.reason);
        } else if (err instanceof ApiError && err.status === 401) {
          reset();
          router.replace("/login");
        } else {
          setLoadError(
            err instanceof Error
              ? err.message
              : "Could not load your account from the API."
          );
        }
      }
    }

    if (!hydrated) {
      loadSession();
    }
    return () => {
      active = false;
    };
  }, [hydrated, pathname, hydrateFromMe, reset, router, setSuspended]);

  // Keep the sidebar view in sync when navigating directly to /landlord or /tenant
  useEffect(() => {
    if (!hydrated) return;
    if (pathname.startsWith("/landlord") && roles.includes("landlord")) {
      setActiveView("landlord");
    } else if (pathname.startsWith("/tenant") && roles.includes("tenant")) {
      setActiveView("tenant");
    } else if (pathname.startsWith("/admin") && roles.includes("admin")) {
      setActiveView("admin");
    }
  }, [hydrated, pathname, roles, setActiveView]);

  if (suspendedReason) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-6">
        <div className="w-full max-w-md rounded-lg border border-[var(--destructive)]/30 bg-card p-7 space-y-4">
          <div className="flex items-center gap-2.5 text-[var(--destructive-ink)]">
            <Ban className="h-5 w-5" aria-hidden="true" />
            <h1 className="font-heading text-lg font-semibold">
              Account suspended
            </h1>
          </div>
          <p className="text-sm text-muted-foreground leading-relaxed">
            {suspendedReason}
          </p>
          <button
            type="button"
            onClick={async () => {
              const supabase = createClient();
              await supabase.auth.signOut();
              queryClient.clear();
              reset();
              router.push("/login");
            }}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            Sign out
          </button>
        </div>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-6">
        <div className="w-full max-w-md rounded-xl border border-border bg-card shadow-xs p-7 space-y-4">
          <h1 className="font-heading text-lg font-semibold text-foreground">
            Unable to load workspace
          </h1>
          <p className="text-sm text-muted-foreground">{loadError}</p>
          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
            >
              Try again
            </button>
            <Link
              href="/login"
              className="rounded-md border border-input px-4 py-2 text-sm font-medium text-foreground hover:bg-background"
            >
              Sign in again
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (!hydrated) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-6">
        <div className="flex items-center gap-2.5 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading your workspace…</span>
        </div>
      </div>
    );
  }

  // Enforce role-based route protection client-side as well
  if (!canAccessPath(pathname, roles)) {
    const fallbackRoute = getDefaultRouteForRoles(roles);
    return (
      <AppShell>
        <div className="rounded-lg border border-[var(--destructive)]/25 bg-card p-8 space-y-4">
          <div className="flex items-center gap-2.5 text-[var(--destructive-ink)]">
            <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            <h1 className="font-heading text-xl font-semibold">
              403 — Access restricted
            </h1>
          </div>
          <p className="text-sm text-muted-foreground max-w-lg leading-relaxed">
            Your current account role does not have permission to open{" "}
            <code className="rounded bg-background px-1.5 py-0.5 text-xs text-foreground">
              {pathname}
            </code>
            .
          </p>
          <div className="flex flex-wrap gap-3 pt-1">
            <Link
              href={fallbackRoute}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
            >
              Return to your workspace
            </Link>
            {!pathname.startsWith("/admin") && (
              <Link
                href="/profile"
                className="rounded-md border border-input px-4 py-2 text-sm font-medium text-foreground hover:bg-background"
              >
                Manage roles in Profile
              </Link>
            )}
          </div>
        </div>
      </AppShell>
    );
  }

  return <AppShell>{children}</AppShell>;
}
