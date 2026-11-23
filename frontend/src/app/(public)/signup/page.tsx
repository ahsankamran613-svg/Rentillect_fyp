"use client";

/**
 * Rentillect — Public Signup Page (Phase 1 / Module 1)
 *
 * Registers a new Landlord or Tenant account (never Admin) via Supabase Auth,
 * then initializes the `profiles` and `user_roles` records through FastAPI.
 */

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Building2, CheckCircle2, KeyRound, Loader2 } from "lucide-react";

import { AuthLedgerPanel } from "@/components/shell/AuthLedgerPanel";
import { fetchMyProfile } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import {
  getDefaultRouteForRoles,
  signupSchema,
  type SignupFormValues,
} from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";

export default function SignupPage() {
  const router = useRouter();
  const hydrateFromMe = useAuthStore((s) => s.hydrateFromMe);
  const [serverError, setServerError] = useState<string | null>(null);
  const [pendingEmailConfirm, setPendingEmailConfirm] = useState(false);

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
      router.push(getDefaultRouteForRoles(me.roles));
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
    <div className="min-h-screen flex bg-[#F7F8F6] text-[#13201B]">
      <AuthLedgerPanel />

      <main className="flex-1 flex items-center justify-center px-6 py-12 sm:px-12">
        <div className="w-full max-w-[440px] space-y-7">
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
              Create your Rentillect account
            </h2>
            <p className="text-sm text-[#4C5E56]">
              Start as a Landlord or Tenant. You can enable the second role
              anytime from your profile.
            </p>
          </div>

          {pendingEmailConfirm ? (
            <div className="rounded-lg border border-[#0F3D2E]/25 bg-white p-6 space-y-4">
              <div className="flex items-start gap-3">
                <CheckCircle2 className="h-5 w-5 text-[#0F3D2E] mt-0.5 shrink-0" />
                <div className="space-y-1">
                  <h3 className="font-heading text-base font-semibold text-[#13201B]">
                    Confirm your email address
                  </h3>
                  <p className="text-sm text-[#4C5E56]">
                    We sent a verification link to your inbox. Confirm your
                    email, then sign in to finish setting up your Pakistani
                    identity profile.
                  </p>
                </div>
              </div>
              <Link
                href="/login"
                className="inline-flex items-center justify-center rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
              >
                Go to sign in
              </Link>
            </div>
          ) : (
            <>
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
                <fieldset className="space-y-2">
                  <legend className="text-sm font-medium text-[#13201B]">
                    How will you start?
                  </legend>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setValue("role", "tenant", { shouldValidate: true })}
                      aria-pressed={selectedRole === "tenant"}
                      className={`flex flex-col items-start gap-1 rounded-md border p-3.5 text-left transition-colors ${
                        selectedRole === "tenant"
                          ? "border-[#0F3D2E] bg-[#edf4f0] text-[#0F3D2E]"
                          : "border-[#D5DED8] bg-white text-[#13201B] hover:border-[#9eb3a8]"
                      }`}
                    >
                      <KeyRound className="h-4 w-4" aria-hidden="true" />
                      <span className="text-sm font-semibold">Tenant</span>
                      <span className="text-xs text-[#4C5E56]">
                        Apply, verify CNIC, and manage your lease
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setValue("role", "landlord", { shouldValidate: true })}
                      aria-pressed={selectedRole === "landlord"}
                      className={`flex flex-col items-start gap-1 rounded-md border p-3.5 text-left transition-colors ${
                        selectedRole === "landlord"
                          ? "border-[#0F3D2E] bg-[#edf4f0] text-[#0F3D2E]"
                          : "border-[#D5DED8] bg-white text-[#13201B] hover:border-[#9eb3a8]"
                      }`}
                    >
                      <Building2 className="h-4 w-4" aria-hidden="true" />
                      <span className="text-sm font-semibold">Landlord</span>
                      <span className="text-xs text-[#4C5E56]">
                        List properties, screen tenants, draft leases
                      </span>
                    </button>
                  </div>
                  {errors.role && (
                    <p className="text-xs text-[#B91C1C]">{errors.role.message}</p>
                  )}
                </fieldset>

                <div className="space-y-1.5">
                  <label
                    htmlFor="full_name"
                    className="block text-sm font-medium text-[#13201B]"
                  >
                    Full legal name
                  </label>
                  <input
                    id="full_name"
                    type="text"
                    autoComplete="name"
                    placeholder="As printed on your CNIC"
                    {...register("full_name")}
                    className="w-full rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2.5 text-sm text-[#13201B] placeholder:text-[#7c8e85] focus:border-[#0F3D2E] focus:outline-none focus:ring-2 focus:ring-[#0F3D2E]/15"
                  />
                  {errors.full_name && (
                    <p className="text-xs text-[#B91C1C]">
                      {errors.full_name.message}
                    </p>
                  )}
                </div>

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
                    <p className="text-xs text-[#B91C1C]">
                      {errors.email.message}
                    </p>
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
                    autoComplete="new-password"
                    placeholder="At least 8 characters"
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
                  disabled={isSubmitting}
                  className="flex w-full items-center justify-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#1F5C48] disabled:opacity-60"
                >
                  {isSubmitting && (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  )}
                  {isSubmitting ? "Creating account" : "Create account"}
                </button>
              </form>
            </>
          )}

          <p className="text-sm text-[#4C5E56]">
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-[#0F3D2E] underline underline-offset-4 hover:text-[#1F5C48]"
            >
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
