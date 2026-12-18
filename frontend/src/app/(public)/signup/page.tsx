"use client";

/**
 * Rentillect — Public Signup Page (Civic Navy & Multani Cobalt)
 *
 * Registers a new Landlord or Tenant account (never Admin) via Supabase Auth,
 * then initializes the `profiles` and `user_roles` records through FastAPI.
 */

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Building2, CheckCircle2, KeyRound, Loader2 } from "lucide-react";

import { AuthLedgerPanel } from "@/components/shell/AuthLedgerPanel";
import { RentillectLogo } from "@/components/shell/RentillectLogo";
import { fetchMyProfile } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import {
  canAccessPath,
  getDefaultRouteForRoles,
  isSafeInternalRedirectPath,
  signupSchema,
  type SignupFormValues,
} from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";

function SignupFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const hydrateFromMe = useAuthStore((s) => s.hydrateFromMe);
  const [serverError, setServerError] = useState<string | null>(null);
  const [pendingEmailConfirm, setPendingEmailConfirm] = useState(false);

  const requestedNextParam = searchParams.get("next");
  const safeNext = isSafeInternalRedirectPath(requestedNextParam)
    ? requestedNextParam
    : null;
  const loginHref = safeNext
    ? `/login?next=${encodeURIComponent(safeNext)}`
    : "/login";

  const {
    register,
    watch,
    setValue,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignupFormValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      full_name: "",
      email: "",
      password: "",
      role: "tenant",
    },
  });

  const selectedRole = watch("role");

  const onSubmit = async (values: SignupFormValues) => {
    setServerError(null);
    setPendingEmailConfirm(false);

    try {
      const supabase = createClient();
      const { data, error } = await supabase.auth.signUp({
        email: values.email,
        password: values.password,
        options: {
          data: {
            full_name: values.full_name,
            initial_role: values.role,
          },
        },
      });

      if (error) {
        setServerError(error.message);
        return;
      }

      if (!data.session) {
        setPendingEmailConfirm(true);
        return;
      }

      // Initialize profile and role via FastAPI immediately after signup
      const me = await fetchMyProfile(data.session.access_token);
      hydrateFromMe(me, values.role);
      const target =
        safeNext && canAccessPath(safeNext, me.roles)
          ? safeNext
          : getDefaultRouteForRoles(me.roles);
      router.push(target);
      router.refresh();
    } catch (err) {
      setServerError(
        err instanceof Error
          ? err.message
          : "Unable to create your account right now."
      );
    }
  };

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      <AuthLedgerPanel />

      <main className="flex-1 flex items-center justify-center px-6 py-12 sm:px-12">
        <div className="w-full max-w-[440px] space-y-7">
          <div className="space-y-2">
            <Link
              href="/"
              className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--navy)] lg:hidden"
            >
              <RentillectLogo variant="navy" size="sm" />
              Rentillect
            </Link>
            <h2 className="font-heading text-2xl font-semibold text-foreground">
              Create your Rentillect account
            </h2>
            <p className="text-sm text-muted-foreground">
              Start as a Landlord or Tenant. You can enable the second role
              anytime from your profile.
            </p>
            {safeNext && safeNext.startsWith("/properties") && (
              <p className="rounded-lg bg-[var(--primary-soft)] px-3 py-2 text-xs font-medium text-primary">
                After creating your account, we&apos;ll return you directly to the listing you selected.
              </p>
            )}
          </div>

          {pendingEmailConfirm ? (
            <div className="rounded-xl border border-[var(--jade)]/30 bg-card p-6 shadow-xs space-y-4">
              <div className="flex items-start gap-3">
                <CheckCircle2 className="h-5 w-5 text-[var(--jade)] mt-0.5 shrink-0" />
                <div className="space-y-1">
                  <h3 className="font-heading text-base font-semibold text-foreground">
                    Confirm your email address
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    We sent a verification link to your inbox. Confirm your
                    email, then sign in to finish setting up your Pakistani
                    identity profile.
                  </p>
                </div>
              </div>
              <Link
                href={loginHref}
                className="inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow-xs hover:bg-[var(--primary-hover)] shadow-glow"
              >
                Go to sign in
              </Link>
            </div>
          ) : (
            <>
              {serverError && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-xl border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
                >
                  <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
                  <span>{serverError}</span>
                </div>
              )}

              <form
                onSubmit={handleSubmit(onSubmit)}
                noValidate
                className="rounded-xl border border-border bg-card p-6 shadow-xs space-y-5"
              >
                <fieldset className="space-y-2">
                  <legend className="text-sm font-medium text-foreground">
                    How will you start?
                  </legend>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setValue("role", "tenant", { shouldValidate: true })}
                      aria-pressed={selectedRole === "tenant"}
                      className={`flex flex-col items-start gap-1 rounded-lg border p-3.5 text-left transition-colors ${
                        selectedRole === "tenant"
                          ? "border-transparent bg-[var(--jade-soft)] text-[var(--jade-ink)]"
                          : "border-border bg-card text-foreground hover:border-input hover:bg-muted/50"
                      }`}
                    >
                      <KeyRound
                        className={`h-4 w-4 ${
                          selectedRole === "tenant"
                            ? "text-[var(--jade)]"
                            : "text-muted-foreground"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="text-sm font-semibold">Tenant</span>
                      <span className="text-xs text-muted-foreground">
                        Apply, verify CNIC, and manage your lease
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setValue("role", "landlord", { shouldValidate: true })}
                      aria-pressed={selectedRole === "landlord"}
                      className={`flex flex-col items-start gap-1 rounded-lg border p-3.5 text-left transition-colors ${
                        selectedRole === "landlord"
                          ? "border-transparent bg-[var(--primary-soft)] text-primary"
                          : "border-border bg-card text-foreground hover:border-input hover:bg-muted/50"
                      }`}
                    >
                      <Building2
                        className={`h-4 w-4 ${
                          selectedRole === "landlord"
                            ? "text-primary"
                            : "text-muted-foreground"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="text-sm font-semibold">Landlord</span>
                      <span className="text-xs text-muted-foreground">
                        List properties, screen tenants, draft leases
                      </span>
                    </button>
                  </div>
                  {errors.role && (
                    <p className="text-xs text-[var(--destructive)]">{errors.role.message}</p>
                  )}
                </fieldset>

                <div className="space-y-1.5">
                  <label
                    htmlFor="full_name"
                    className="block text-sm font-medium text-foreground"
                  >
                    Full legal name
                  </label>
                  <input
                    id="full_name"
                    type="text"
                    autoComplete="name"
                    placeholder="As printed on your CNIC"
                    {...register("full_name")}
                    className="w-full rounded-lg border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
                  />
                  {errors.full_name && (
                    <p className="text-xs text-[var(--destructive)]">
                      {errors.full_name.message}
                    </p>
                  )}
                </div>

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
                    <p className="text-xs text-[var(--destructive)]">
                      {errors.email.message}
                    </p>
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
                    autoComplete="new-password"
                    placeholder="At least 8 characters"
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
                  disabled={isSubmitting}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground shadow-xs transition-colors hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                >
                  {isSubmitting && (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  )}
                  {isSubmitting ? "Creating account" : "Create account"}
                </button>
              </form>
            </>
          )}

          <p className="text-sm text-muted-foreground">
            Already have an account?{" "}
            <Link
              href={loginHref}
              className="font-medium text-primary underline underline-offset-4 hover:text-[var(--primary-hover)]"
            >
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

export default function SignupPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-background text-sm text-muted-foreground">
          Loading sign-up form…
        </div>
      }
    >
      <SignupFormContent />
    </Suspense>
  );
}
