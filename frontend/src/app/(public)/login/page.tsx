"use client";

/**
 * Rentillect — Shared Login Page with 1-Click Live Demo Panel (Phase 1 + 8C)
 *
 * Authenticates Landlord, Tenant, and Admin accounts via Supabase Auth,
 * resolves roles through FastAPI `GET /api/v1/profiles/me`, and routes each
 * user to their role-appropriate workspace. Includes a compact 1-click
 * "Explore Live Demo" card for Demo Landlord, Demo Tenant, and Demo Dual-Role
 * while strictly keeping Admin manual-login only.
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
    <div className="min-h-screen flex bg-[#F7F8F6] text-[#13201B]">
      <AuthLedgerPanel />

      <main className="flex-1 flex items-center justify-center px-5 py-10 sm:px-12">
        <div className="w-full max-w-[440px] space-y-6">
          <div className="space-y-2">
            <Link
              href="/"
              className="inline-flex items-center gap-2 text-sm font-semibold text-[#0F3D2E] lg:hidden"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded bg-[#0F3D2E] text-white text-xs font-bold">
                R
              </span>
              Rentillect
            </Link>
            <h2 className="font-heading text-2xl font-semibold text-[#13201B]">
              Sign in to your account
            </h2>
            <p className="text-sm text-[#4C5E56]">
              Use your email and password to open your Landlord, Tenant, or
              Admin workspace.
            </p>
          </div>

          {serverError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-[#dc2626]/30 bg-[#fef2f2] px-4 py-3 text-sm text-[#991b1b]"
            >
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span>{serverError}</span>
            </div>
          )}

          <form
            onSubmit={handleSubmit(onSubmit)}
            noValidate
            className="rounded-lg border border-[#D5DED8] bg-white p-6 space-y-5"
          >
            <div className="space-y-1.5">
              <label
                htmlFor="email"
                className="block text-sm font-medium text-[#13201B]"
              >
                Email address
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="name@example.com"
                {...register("email")}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2.5 text-sm text-[#13201B] placeholder:text-[#7c8e85] focus:border-[#0F3D2E] focus:outline-none focus:ring-2 focus:ring-[#0F3D2E]/15"
              />
              {errors.email && (
                <p className="text-xs text-[#B91C1C]">{errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="password"
                className="block text-sm font-medium text-[#13201B]"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                {...register("password")}
                className="w-full rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2.5 text-sm text-[#13201B] placeholder:text-[#7c8e85] focus:border-[#0F3D2E] focus:outline-none focus:ring-2 focus:ring-[#0F3D2E]/15"
              />
              {errors.password && (
                <p className="text-xs text-[#B91C1C]">
                  {errors.password.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isBusy}
              className="flex w-full items-center justify-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#1F5C48] disabled:opacity-60"
            >
              {isSubmitting && (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              )}
              {isSubmitting ? "Signing in" : "Sign in"}
            </button>
          </form>

          {/* Compact 1-Click Explore Live Demo Panel (Non-Admin Personas Only) */}
          <section
            id="demo"
            aria-label="Explore Live Demo accounts"
            className="rounded-lg border border-[#CBD6CF] bg-white p-5 space-y-3.5"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-0.5">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F3D2E]">
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Explore Live Demo</span>
                </div>
                <p className="text-xs text-[#4C5E56]">
                  Sign in with one click to explore sample listings, Smart Lease
                  AI, rent receipts, and live chat.
                </p>
              </div>
            </div>

            <div className="space-y-2">
              {DEMO_ACCOUNTS.map((demo) => {
                const isLoadingThis = activeDemoId === demo.id;
                return (
                  <button
                    key={demo.id}
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDemoSignIn(demo)}
                    className="group flex w-full items-center justify-between gap-3 rounded-md border border-[#D5DED8] bg-[#F7F8F6] px-3.5 py-2.5 text-left transition-colors hover:border-[#0F3D2E] hover:bg-[#EDF4F0] disabled:opacity-60"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[#13201B]">
                          {demo.label}
                        </span>
                        <span className="rounded bg-white border border-[#D5DED8] px-1.5 py-0.5 text-[10px] font-medium text-[#0F3D2E]">
                          {demo.badge}
                        </span>
                      </div>
                      <p className="text-xs text-[#4C5E56] leading-snug">
                        {demo.summary}
                      </p>
                    </div>
                    <span className="shrink-0 text-[#0F3D2E]">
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

            <p className="flex items-center gap-1.5 text-[11px] text-[#647870] pt-0.5">
              <Shield className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span>
                Platform Administrators sign in manually using the form above.
              </span>
            </p>
          </section>

          <p className="text-sm text-[#4C5E56]">
            New to Rentillect?{" "}
            <Link
              href="/signup"
              className="font-medium text-[#0F3D2E] underline underline-offset-4 hover:text-[#1F5C48]"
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
        <div className="min-h-screen flex items-center justify-center bg-[#F7F8F6] text-sm text-[#4C5E56]">
          Loading sign-in form…
        </div>
      }
    >
      <LoginFormContent />
    </Suspense>
  );
}
