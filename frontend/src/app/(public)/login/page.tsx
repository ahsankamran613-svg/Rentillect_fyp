"use client";

/**
 * Rentillect — Shared Login Page with 1-Click Live Demo Panel
 *
 * Authenticates Landlord, Tenant, and Admin accounts via Supabase Auth,
 * resolves roles through FastAPI `GET /api/v1/profiles/me`, and routes each
 * user to their role-appropriate workspace. Includes role-coded 1-click demo
 * persona buttons while keeping Admin manual-login only.
 */

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Loader2, Shield, Sparkles } from "lucide-react";

import { AuthLedgerPanel } from "@/components/shell/AuthLedgerPanel";
import { ApiError, fetchMyProfile } from "@/lib/api";
import { DEMO_ACCOUNTS, type DemoAccountSpec } from "@/lib/demoAccounts";
import { createClient } from "@/lib/supabase/client";
import {
  canAccessPath,
  getDefaultRouteForRoles,
  isSafeInternalRedirectPath,
  loginSchema,
  type LoginFormValues,
} from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";

function getDemoPersonaClasses(demo: DemoAccountSpec): {
  card: string;
  badge: string;
  arrow: string;
} {
  const key = `${demo.id} ${demo.badge}`.toLowerCase();
  if (key.includes("dual")) {
    return {
      card: "border-[var(--ai)]/25 bg-[var(--ai-soft)]/60 hover:border-[var(--ai)] hover:bg-[var(--ai-soft)]",
      badge: "border-[var(--ai)]/30 bg-card text-[var(--ai-ink)]",
      arrow: "text-[var(--ai)]",
    };
  }
  if (key.includes("tenant")) {
    return {
      card: "border-[var(--jade)]/25 bg-[var(--jade-soft)]/60 hover:border-[var(--jade)] hover:bg-[var(--jade-soft)]",
      badge: "border-[var(--jade)]/30 bg-card text-[var(--jade-ink)]",
      arrow: "text-[var(--jade)]",
    };
  }
  if (key.includes("admin")) {
    return {
      card: "border-[var(--brass)]/30 bg-[var(--brass-soft)]/70 hover:border-[var(--brass)] hover:bg-[var(--brass-soft)]",
      badge: "border-[var(--brass)]/35 bg-card text-[var(--brass-ink)]",
      arrow: "text-[var(--brass)]",
    };
  }
  return {
    card: "border-primary/25 bg-[var(--primary-soft)]/60 hover:border-primary hover:bg-[var(--primary-soft)]",
    badge: "border-primary/30 bg-card text-primary",
    arrow: "text-primary",
  };
}

function LoginFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const hydrateFromMe = useAuthStore((s) => s.hydrateFromMe);
  const [serverError, setServerError] = useState<string | null>(null);
  const [activeDemoId, setActiveDemoId] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const signInWithCredentials = async (email: string, password: string) => {
    setServerError(null);
    try {
      const supabase = createClient();
      const { data, error } = await supabase.auth.signInWithPassword({
        email,
        password,
      });

      if (error || !data.session) {
        setServerError(error?.message || "Invalid email or password.");
        return;
      }

      const me = await fetchMyProfile(data.session.access_token);
      hydrateFromMe(me);

      const requestedNext = searchParams.get("next");
      const target =
        isSafeInternalRedirectPath(requestedNext) &&
        canAccessPath(requestedNext, me.roles)
          ? requestedNext
          : getDefaultRouteForRoles(me.roles);

      router.push(target);
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 403 && err.reason) {
        setServerError(`Account suspended: ${err.reason}`);
      } else if (err instanceof Error) {
        setServerError(err.message);
      } else {
        setServerError(
          "Unable to sign in right now. Check your connection and try again."
        );
      }
    }
  };

  const onSubmit = async (values: LoginFormValues) => {
    await signInWithCredentials(values.email, values.password);
  };

  const handleDemoSignIn = async (demo: DemoAccountSpec) => {
    setActiveDemoId(demo.id);
    try {
      await signInWithCredentials(demo.email, demo.password);
    } finally {
      setActiveDemoId(null);
    }
  };

  const isBusy = isSubmitting || activeDemoId !== null;

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      <AuthLedgerPanel />

      <main className="flex-1 flex items-center justify-center px-5 py-8 sm:px-10">
        <div className="w-full max-w-[460px] space-y-5">
          <div className="space-y-1.5">
            <Link
              href="/"
              className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--navy)] lg:hidden"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--navy)] text-white text-xs font-bold">
                R
              </span>
              Rentillect
            </Link>
            <h2 className="font-heading text-2xl font-semibold text-foreground">
              Sign in to Rentillect
            </h2>
            <p className="text-sm text-muted-foreground">
              Launch a 1-click live demo workspace immediately, or sign in with
              your email and password below.
            </p>
          </div>

          {serverError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
            >
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span>{serverError}</span>
            </div>
          )}

          {/* Above-the-Fold 1-Click Explore Live Demo Panel (Non-Admin Personas Only) */}
          <section
            id="demo"
            aria-label="Explore Live Demo accounts"
            className="rounded-xl border border-border bg-card p-5 shadow-xs space-y-3.5"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-0.5">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--ai)]">
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Explore Live Demo (1-Click)</span>
                </div>
                <p className="text-xs text-muted-foreground">
                  Pre-loaded with 50 listings, 3 Pakistani jurisdictions, instant
                  Smart Lease AI audits, rent receipts, and live chat.
                </p>
              </div>
            </div>

            <div className="space-y-2">
              {DEMO_ACCOUNTS.map((demo) => {
                const isLoadingThis = activeDemoId === demo.id;
                const tone = getDemoPersonaClasses(demo);
                return (
                  <button
                    key={demo.id}
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDemoSignIn(demo)}
                    className={`group flex w-full items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-left transition-colors disabled:opacity-60 ${tone.card}`}
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-foreground">
                          {demo.label}
                        </span>
                        <span
                          className={`rounded-md border px-1.5 py-0.5 text-[10px] font-medium ${tone.badge}`}
                        >
                          {demo.badge}
                        </span>
                        <span className="text-[11px] text-muted-foreground truncate">
                          · {demo.personaName}
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground leading-snug">
                        {demo.summary}
                      </p>
                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                        {demo.highlights.map((chip) => (
                          <span
                            key={chip}
                            className="rounded bg-card/90 border border-border/80 px-1.5 py-0.5 text-[10px] font-medium text-foreground/85"
                          >
                            {chip}
                          </span>
                        ))}
                      </div>
                    </div>
                    <span className={`shrink-0 ${tone.arrow}`}>
                      {isLoadingThis ? (
                        <Loader2
                          className="h-4 w-4 animate-spin"
                          aria-hidden="true"
                        />
                      ) : (
                        <ArrowRight
                          className="h-4 w-4 transition-transform group-hover:translate-x-0.5"
                          aria-hidden="true"
                        />
                      )}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          <div className="relative flex items-center py-0.5">
            <div className="flex-grow border-t border-border" />
            <span className="mx-3 shrink-0 text-xs font-medium text-muted-foreground">
              Or sign in with email &amp; password
            </span>
            <div className="flex-grow border-t border-border" />
          </div>

          <form
            onSubmit={handleSubmit(onSubmit)}
            noValidate
            className="rounded-xl border border-border bg-card p-5 shadow-xs space-y-4"
          >
            <div className="space-y-1.5">
              <label
                htmlFor="email"
                className="block text-sm font-medium text-foreground"
              >
                Email address
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="name@example.com"
                {...register("email")}
                className="w-full rounded-lg border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.email && (
                <p className="text-xs text-[var(--destructive)]">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="password"
                className="block text-sm font-medium text-foreground"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                {...register("password")}
                className="w-full rounded-lg border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.password && (
                <p className="text-xs text-[var(--destructive)]">
                  {errors.password.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isBusy}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground shadow-xs transition-colors hover:bg-[var(--primary-hover)] disabled:opacity-60"
            >
              {isSubmitting && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              )}
              {isSubmitting ? "Signing in" : "Sign in"}
            </button>

            <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground pt-0.5">
              <Shield className="h-3 w-3 shrink-0 text-[var(--brass)]" aria-hidden="true" />
              <span>
                Platform Administrators sign in manually using this form.
              </span>
            </p>
          </form>

          <p className="text-sm text-muted-foreground">
            New to Rentillect?{" "}
            <Link
              href="/signup"
              className="font-medium text-primary underline underline-offset-4 hover:text-[var(--primary-hover)]"
            >
              Create an account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-background text-sm text-muted-foreground">
          Loading sign-in form…
        </div>
      }
    >
      <LoginFormContent />
    </Suspense>
  );
}
