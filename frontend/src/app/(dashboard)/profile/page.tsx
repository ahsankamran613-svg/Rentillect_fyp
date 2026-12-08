"use client";

/**
 * Rentillect — Pakistani Profile, Banking & Dual-Role Page (Phase 1 / Module 1)
 *
 * Lets authenticated users complete NADRA CNIC, father/husband name, mobile
 * phone, permanent address, and optional PK IBAN payout details, and unlock
 * their secondary role (`Enable Landlord Mode` or `Enable Tenant Mode`) without
 * re-registering.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertCircle,
  ArrowLeftRight,
  Building2,
  CheckCircle2,
  KeyRound,
  Loader2,
  ShieldCheck,
} from "lucide-react";

import { grantMyRole, updateMyProfile } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { profileUpdateSchema, type ProfileFormValues } from "@/lib/validators";
import { useAuthStore } from "@/stores/useAuthStore";

export default function ProfilePage() {
  const router = useRouter();
  const profile = useAuthStore((s) => s.profile);
  const roles = useAuthStore((s) => s.roles);
  const setProfile = useAuthStore((s) => s.setProfile);
  const setRoles = useAuthStore((s) => s.setRoles);
  const setActiveView = useAuthStore((s) => s.setActiveView);

  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [roleLoading, setRoleLoading] = useState(false);
  const [roleMessage, setRoleMessage] = useState<string | null>(null);
  const [roleError, setRoleError] = useState<string | null>(null);

  const {
    register,
    reset,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileFormValues>({
    resolver: zodResolver(profileUpdateSchema),
    defaultValues: {
      full_name: "",
      father_or_husband_name: "",
      phone: "",
      cnic: "",
      permanent_address: "",
      bank_name: "",
      iban: "",
    },
  });

  useEffect(() => {
    if (!profile) return;
    reset({
      full_name: profile.full_name || "",
      father_or_husband_name: profile.father_or_husband_name || "",
      phone: profile.phone || "",
      cnic: profile.cnic || "",
      permanent_address: profile.permanent_address || "",
      bank_name: profile.bank_name || "",
      iban: profile.iban || "",
    });
  }, [profile, reset]);

  const onSubmit = async (values: ProfileFormValues) => {
    setSaveMessage(null);
    setSaveError(null);
    try {
      const supabase = createClient();
      const {
        data: { session },
      } = await supabase.auth.getSession();

      if (!session) {
        router.replace("/login");
        return;
      }

      const updated = await updateMyProfile(session.access_token, {
        full_name: values.full_name,
        father_or_husband_name: values.father_or_husband_name || null,
        phone: values.phone || null,
        cnic: values.cnic || null,
        permanent_address: values.permanent_address || null,
        bank_name: values.bank_name || null,
        iban: values.iban || null,
      });

      setProfile(updated);
      setSaveMessage("Profile saved.");
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : "Could not save profile changes."
      );
    }
  };

  const isAdminOnly = roles.includes("admin") && roles.length === 1;
  const hasLandlord = roles.includes("landlord");
  const hasTenant = roles.includes("tenant");
  const missingRole: "landlord" | "tenant" | null =
    !isAdminOnly && !hasLandlord
      ? "landlord"
      : !isAdminOnly && !hasTenant
        ? "tenant"
        : null;

  const handleEnableSecondRole = async (targetRole: "landlord" | "tenant") => {
    setRoleLoading(true);
    setRoleMessage(null);
    setRoleError(null);

    try {
      const supabase = createClient();
      const {
        data: { session },
      } = await supabase.auth.getSession();
      if (!session) {
        router.replace("/login");
        return;
      }

      const res = await grantMyRole(session.access_token, targetRole);
      setRoles(res.roles);
      setActiveView(targetRole);
      setRoleMessage(
        targetRole === "landlord"
          ? "Landlord Mode enabled. Use the workspace switcher in the sidebar anytime."
          : "Tenant Mode enabled. Use the workspace switcher in the sidebar anytime."
      );
    } catch (err) {
      setRoleError(
        err instanceof Error ? err.message : "Unable to update account roles."
      );
    } finally {
      setRoleLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      <header className="border-b border-border pb-5 space-y-1.5">
        <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
          {hasLandlord
            ? "Profile, CNIC & bank details"
            : "Profile & CNIC details"}
        </h1>
        <p className="text-sm text-muted-foreground max-w-2xl">
          These details fill in your Kiraya Nama, police registration form, and
          CNIC verification automatically.
        </p>
      </header>

      {/* Dual-Role Account Access Panel */}
      {!isAdminOnly && (
        <section className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <ArrowLeftRight
                  className="h-4 w-4 text-primary"
                  aria-hidden="true"
                />
                <h2 className="font-heading text-base font-semibold text-foreground">
                  Account roles
                </h2>
              </div>
              <p className="text-sm text-muted-foreground">
                Active roles:{" "}
                <span className="font-medium text-foreground capitalize">
                  {roles.join(" and ") || "None"}
                </span>
                .
              </p>
            </div>

            {missingRole ? (
              <button
                type="button"
                disabled={roleLoading}
                onClick={() => handleEnableSecondRole(missingRole)}
                className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
              >
                {roleLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : missingRole === "landlord" ? (
                  <Building2 className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <KeyRound className="h-4 w-4" aria-hidden="true" />
                )}
                {missingRole === "landlord"
                  ? "Enable Landlord Mode"
                  : "Enable Tenant Mode"}
              </button>
            ) : (
              <div className="flex items-center gap-2 text-sm text-primary font-medium">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Dual-role account active
              </div>
            )}
          </div>

          {roleMessage && (
            <div className="flex items-center gap-2 rounded-md border border-transparent bg-[var(--primary-soft)] px-3.5 py-2.5 text-sm text-primary">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{roleMessage}</span>
            </div>
          )}

          {roleError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-md border border-transparent bg-[var(--destructive-soft)] px-3.5 py-2.5 text-sm text-[var(--destructive-ink)]"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{roleError}</span>
            </div>
          )}
        </section>
      )}

      {/* Identity & Banking Form */}
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-6">
        {saveMessage && (
          <div className="flex items-center gap-2 rounded-md border border-transparent bg-[var(--primary-soft)] px-4 py-3 text-sm text-primary">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{saveMessage}</span>
          </div>
        )}

        {saveError && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{saveError}</span>
          </div>
        )}

        <section className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--divider)] pb-3">
            <div>
              <h2 className="font-heading text-base font-semibold text-foreground">
                Identity &amp; CNIC details
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Enter details exactly as printed on your NADRA Smart CNIC.
              </p>
            </div>
            {profile?.cnic ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-transparent bg-[var(--jade-soft)] px-3 py-1 text-xs font-medium text-[var(--jade-ink)] tabular-nums">
                <ShieldCheck className="h-3.5 w-3.5 text-[var(--jade)]" aria-hidden="true" />
                CNIC on file: <span className="font-mono">{profile.cnic}</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-transparent bg-[var(--brass-soft)] px-3 py-1 text-xs font-medium text-[var(--brass-ink)]">
                CNIC not added yet
              </span>
            )}
          </div>
          {hasTenant && (
            <div className="rounded-md border border-[var(--divider)] bg-background px-3.5 py-2.5 text-xs text-muted-foreground flex flex-wrap items-center justify-between gap-2">
              <span>
                CNIC front &amp; back photos are uploaded and verified per rental
                application.
              </span>
              <Link
                href="/tenant/applications"
                className="font-medium text-primary hover:underline"
              >
                Manage CNIC photos in My Applications →
              </Link>
            </div>
          )}

          <div className="grid gap-5 sm:grid-cols-2">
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
                {...register("full_name")}
                className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.full_name && (
                <p className="text-xs text-[var(--destructive)]">
                  {errors.full_name.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="father_or_husband_name"
                className="block text-sm font-medium text-foreground"
              >
                Father or husband’s name
              </label>
              <input
                id="father_or_husband_name"
                type="text"
                placeholder="Required for Kiraya Nama"
                {...register("father_or_husband_name")}
                className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.father_or_husband_name && (
                <p className="text-xs text-[var(--destructive)]">
                  {errors.father_or_husband_name.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="cnic"
                className="block text-sm font-medium text-foreground"
              >
                NADRA CNIC number
              </label>
              <input
                id="cnic"
                type="text"
                placeholder="37405-1234567-1"
                {...register("cnic")}
                className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 font-mono text-sm tabular-nums text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.cnic && (
                <p className="text-xs text-[var(--destructive)]">{errors.cnic.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="phone"
                className="block text-sm font-medium text-foreground"
              >
                Pakistani mobile number
              </label>
              <input
                id="phone"
                type="tel"
                placeholder="+923001234567"
                {...register("phone")}
                className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 text-sm tabular-nums text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
              />
              {errors.phone && (
                <p className="text-xs text-[var(--destructive)]">{errors.phone.message}</p>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="permanent_address"
              className="block text-sm font-medium text-foreground"
            >
              Permanent address
            </label>
            <textarea
              id="permanent_address"
              rows={3}
              placeholder="House/Flat no., Street, Sector/Mohalla, City (as on CNIC)"
              {...register("permanent_address")}
              className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
            />
            {errors.permanent_address && (
              <p className="text-xs text-[var(--destructive)]">
                {errors.permanent_address.message}
              </p>
            )}
          </div>
        </section>

        {hasLandlord && (
          <section className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-5">
            <div className="border-b border-[var(--divider)] pb-3">
              <h2 className="font-heading text-base font-semibold text-foreground">
                Bank account for receiving rent (optional)
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Printed on your rental agreements so tenants can pay rent via
                IBFT or Raast.
              </p>
            </div>

            <div className="grid gap-5 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="bank_name"
                  className="block text-sm font-medium text-foreground"
                >
                  Bank name
                </label>
                <input
                  id="bank_name"
                  type="text"
                  placeholder="e.g. Meezan Bank, HBL, UBL"
                  {...register("bank_name")}
                  className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
                />
                {errors.bank_name && (
                  <p className="text-xs text-[var(--destructive)]">
                    {errors.bank_name.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="iban"
                  className="block text-sm font-medium text-foreground"
                >
                  Pakistani IBAN
                </label>
                <input
                  id="iban"
                  type="text"
                  placeholder="PK36MEZN0002120101234567"
                  {...register("iban")}
                  className="w-full rounded-md border border-input bg-card px-3.5 py-2.5 font-mono text-sm tabular-nums uppercase text-foreground placeholder:normal-case placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/15"
                />
                {errors.iban && (
                  <p className="text-xs text-[var(--destructive)]">{errors.iban.message}</p>
                )}
              </div>
            </div>
          </section>
        )}

        <div className="flex items-center justify-end">
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
          >
            {isSubmitting && (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            )}
            {isSubmitting ? "Saving changes" : "Save profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
