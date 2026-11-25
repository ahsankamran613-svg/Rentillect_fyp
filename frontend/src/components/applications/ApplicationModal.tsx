"use client";

/**
 * Rentillect — Tenancy Application & Immediate CNIC Upload Modal (Phase 3 / Module 3)
 *
 * Two-stage Pakistani tenancy application sheet launched from `/properties/[id]`:
 *   1. Household, Income (with live PBS/SBP rent-to-income context), and 2 Statutory
 *      Guarantors/Witnesses required for Kiraya Nama & Police Registration.
 *   2. Immediate Document Verification Uploader (`VerificationUploader`) right after
 *      submission, with direct jump to `/tenant/applications`.
 */

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, type Resolver } from "react-hook-form";
import { CheckCircle2, Loader2, ShieldCheck, X } from "lucide-react";

import { VerificationUploader } from "@/components/verification/VerificationUploader";
import {
  ApiError,
  formatPKR,
  grantMyRole,
  submitApplication,
} from "@/lib/api";
import {
  describeRentToIncome,
  INCOME_SOURCE_OPTIONS,
  OCCUPANCY_TYPE_OPTIONS,
} from "@/lib/applicationMeta";
import { createClient } from "@/lib/supabase/client";
import {
  applicationFormSchema,
  type ApplicationFormValues,
} from "@/lib/validators";
import type { PropertyDetail, TenancyApplication, UserRole } from "@/types";

interface ApplicationModalProps {
  property: PropertyDetail;
  open: boolean;
  userRoles: UserRole[];
  onClose: () => void;
  onRoleGranted?: (roles: UserRole[]) => void;
}

function defaultMoveInDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 14);
  return d.toISOString().slice(0, 10);
}

export function ApplicationModal({
  property,
  open,
  userRoles,
  onClose,
  onRoleGranted,
}: ApplicationModalProps) {
  const router = useRouter();
  const [createdApp, setCreatedApp] = useState<TenancyApplication | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [grantingRole, setGrantingRole] = useState(false);

  const hasTenantRole = userRoles.includes("tenant");

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<ApplicationFormValues>({
    resolver: zodResolver(
      applicationFormSchema
    ) as unknown as Resolver<ApplicationFormValues>,
    defaultValues: {
      occupancy_type:
        property.occupancy_preference === "bachelors_only"
          ? "bachelors"
          : "family",
      household_size: 2,
      income_source: "salaried",
      occupation: "",
      employer_or_institution: "",
      monthly_income: Math.round(property.rent_amount * 3.5),
      move_in_date: property.available_from || defaultMoveInDate(),
      intended_months: 11,
      guarantors: [
        { name: "", cnic: "", phone: "", relation: "" },
        { name: "", cnic: "", phone: "", relation: "" },
      ],
      additional_notes: "",
    },
  });

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const watchedIncome = Number(watch("monthly_income") || 0);
  const watchedSource = watch("income_source");
  const employerPlaceholder =
    INCOME_SOURCE_OPTIONS.find((item) => item.value === watchedSource)
      ?.placeholder ?? "Employer, business, or university";
  const rti = describeRentToIncome(property.rent_amount, watchedIncome);

  async function handleEnableTenantRole() {
    setSubmitError(null);
    setGrantingRole(true);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        router.push(
          `/login?next=${encodeURIComponent(`/properties/${property.id}`)}`
        );
        return;
      }
      const res = await grantMyRole(session.access_token, "tenant");
      onRoleGranted?.(res.roles);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Could not enable Tenant mode."
      );
    } finally {
      setGrantingRole(false);
    }
  }

  async function onSubmit(values: ApplicationFormValues) {
    setSubmitError(null);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        router.push(
          `/login?next=${encodeURIComponent(`/properties/${property.id}`)}`
        );
        return;
      }

      const app = await submitApplication(session.access_token, {
        property_id: property.id,
        occupancy_type: values.occupancy_type,
        household_size: values.household_size,
        income_source: values.income_source,
        occupation: values.occupation || null,
        employer_or_institution: values.employer_or_institution,
        monthly_income: values.monthly_income,
        move_in_date: values.move_in_date,
        intended_months: values.intended_months,
        guarantors: values.guarantors,
        additional_notes: values.additional_notes || null,
      });
      setCreatedApp(app);
    } catch (err) {
      if (err instanceof ApiError) {
        setSubmitError(err.message);
      } else {
        setSubmitError("Could not submit application. Please try again.");
      }
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="apply-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#13201B]/60 p-4 overflow-y-auto"
    >
      <div className="my-auto w-full max-w-3xl rounded-lg border border-[#D5DED8] bg-[#F7F8F6] text-[#13201B] overflow-hidden max-h-[92vh] flex flex-col">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-[#D5DED8] bg-white px-6 py-4">
          <div className="space-y-0.5">
            <h2
              id="apply-modal-title"
              className="font-heading text-lg font-semibold text-[#13201B]"
            >
              {createdApp
                ? "Verify your NADRA CNIC"
                : "Tenancy application dossier"}
            </h2>
            <p className="text-xs text-[#4C5E56]">
              {property.title} — {formatPKR(property.rent_amount)} / month
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close application modal"
            className="rounded-md p-1.5 text-[#4C5E56] hover:bg-[#EEF2EF] hover:text-[#13201B]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Step Indicator Strip */}
        <div className="grid grid-cols-2 border-b border-[#D5DED8] bg-white text-xs">
          <div
            className={`px-6 py-2.5 font-medium border-b-2 ${
              !createdApp
                ? "border-[#0F3D2E] text-[#0F3D2E]"
                : "border-transparent text-[#4C5E56]"
            }`}
          >
            1. Household, income &amp; 2 witnesses
          </div>
          <div
            className={`px-6 py-2.5 font-medium border-b-2 ${
              createdApp
                ? "border-[#0F3D2E] text-[#0F3D2E]"
                : "border-transparent text-[#4C5E56]"
            }`}
          >
            2. Upload CNIC &amp; income proof
          </div>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {!hasTenantRole && !createdApp ? (
            <div className="rounded-lg border border-[#B45309]/35 bg-[#FFFBEB] p-5 space-y-3">
              <h3 className="font-heading text-sm font-semibold text-[#78350F]">
                Enable Tenant mode to apply
              </h3>
              <p className="text-sm text-[#92400E]">
                Your account currently holds only the Landlord role. Enable
                Tenant mode once to submit applications and track leases on the
                same account.
              </p>
              {submitError && (
                <p className="text-xs font-medium text-[#991B1B]">
                  {submitError}
                </p>
              )}
              <button
                type="button"
                onClick={handleEnableTenantRole}
                disabled={grantingRole}
                className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48] disabled:opacity-60"
              >
                {grantingRole && (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                )}
                Enable Tenant mode
              </button>
            </div>
          ) : createdApp ? (
            <div className="space-y-4">
              <div className="flex items-start gap-2.5 rounded-lg border border-[#0F3D2E]/25 bg-[#EDF4F0] px-4 py-3 text-sm text-[#0F3D2E]">
                <CheckCircle2
                  className="h-4 w-4 shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <div className="space-y-0.5">
                  <p className="font-medium">
                    Application submitted. Upload your CNIC front and back now.
                  </p>
                  <p className="text-xs text-[#0F3D2E]/85">
                    Verified CNICs raise your readiness automatically and
                    auto-fill your Kiraya Nama draft and Police Registration
                    packet.
                  </p>
                </div>
              </div>

              <VerificationUploader
                applicationId={createdApp.id}
                initialVerifications={createdApp.verifications}
                onVerificationComplete={(verif) => {
                  setCreatedApp((prev) =>
                    prev
                      ? {
                          ...prev,
                          match_score:
                            verif.application_match_score ?? prev.match_score,
                          status: verif.application_status ?? prev.status,
                        }
                      : prev
                  );
                }}
              />
            </div>
          ) : (
            <form
              id="tenancy-application-form"
              onSubmit={handleSubmit(onSubmit)}
              className="space-y-6"
            >
              {submitError && (
                <div
                  role="alert"
                  className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-xs font-medium text-[#991B1B]"
                >
                  {submitError}
                </div>
              )}

              {/* Section A: Household & Tenancy Terms */}
              <section className="rounded-lg border border-[#D5DED8] bg-white p-5 space-y-4">
                <h3 className="font-heading text-sm font-semibold text-[#13201B]">
                  Household &amp; tenancy terms
                </h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    label="Occupancy type"
                    error={errors.occupancy_type?.message}
                  >
                    <select
                      {...register("occupancy_type")}
                      className={inputClass}
                    >
                      {OCCUPANCY_TYPE_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </Field>

                  <Field
                    label="Household size (occupants)"
                    error={errors.household_size?.message}
                  >
                    <input
                      type="number"
                      min={1}
                      max={30}
                      {...register("household_size")}
                      className={inputClass}
                    />
                  </Field>

                  <Field
                    label="Preferred move-in date"
                    error={errors.move_in_date?.message}
                  >
                    <input
                      type="date"
                      {...register("move_in_date")}
                      className={inputClass}
                    />
                  </Field>

                  <Field
                    label="Intended duration (months)"
                    error={errors.intended_months?.message}
                  >
                    <input
                      type="number"
                      min={1}
                      max={60}
                      {...register("intended_months")}
                      className={inputClass}
                    />
                  </Field>
                </div>
              </section>

              {/* Section B: Income & Employment */}
              <section className="rounded-lg border border-[#D5DED8] bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-heading text-sm font-semibold text-[#13201B]">
                    Income &amp; occupation
                  </h3>
                  <span
                    className={`rounded px-2 py-0.5 text-[11px] font-medium tabular-nums ${
                      rti.tone === "positive"
                        ? "bg-[#EDF4F0] text-[#0F3D2E]"
                        : rti.tone === "neutral"
                          ? "bg-[#EEF2EF] text-[#13201B]"
                          : "bg-[#FFFBEB] text-[#92400E]"
                    }`}
                  >
                    {rti.label} — {rti.context}
                  </span>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    label="Income source"
                    error={errors.income_source?.message}
                  >
                    <select
                      {...register("income_source")}
                      className={inputClass}
                    >
                      {INCOME_SOURCE_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </Field>

                  <Field
                    label="Monthly household / sponsor income (PKR)"
                    error={errors.monthly_income?.message}
                  >
                    <input
                      type="number"
                      min={0}
                      step={1}
                      {...register("monthly_income")}
                      className={`${inputClass} tabular-nums`}
                    />
                  </Field>

                  <Field
                    label="Employer, business, or university"
                    error={errors.employer_or_institution?.message}
                  >
                    <input
                      type="text"
                      placeholder={employerPlaceholder}
                      {...register("employer_or_institution")}
                      className={inputClass}
                    />
                  </Field>

                  <Field
                    label="Occupation / role (optional)"
                    error={errors.occupation?.message}
                  >
                    <input
                      type="text"
                      placeholder="e.g. Senior Engineer, Medical Officer"
                      {...register("occupation")}
                      className={inputClass}
                    />
                  </Field>
                </div>
              </section>

              {/* Section C: 2 Statutory Guarantors / Witnesses */}
              <section className="rounded-lg border border-[#D5DED8] bg-white p-5 space-y-4">
                <div className="space-y-0.5">
                  <h3 className="font-heading text-sm font-semibold text-[#13201B]">
                    Two adult witnesses / guarantors
                  </h3>
                  <p className="text-xs text-[#4C5E56]">
                    Reused directly for your Kiraya Nama witness blocks and
                    provincial Police Registration (PRPA Sec. 6 &amp; KP
                    Security Act).
                  </p>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  {[0, 1].map((idx) => (
                    <div
                      key={idx}
                      className="rounded-md border border-[#E6ECE8] bg-[#F7F8F6] p-4 space-y-3"
                    >
                      <p className="font-heading text-xs font-semibold text-[#0F3D2E]">
                        Witness {idx + 1}
                      </p>
                      <Field
                        label="Full legal name"
                        error={errors.guarantors?.[idx]?.name?.message}
                      >
                        <input
                          type="text"
                          placeholder="e.g. Usman Tariq"
                          {...register(`guarantors.${idx}.name`)}
                          className={inputClass}
                        />
                      </Field>
                      <Field
                        label="13-digit CNIC"
                        error={errors.guarantors?.[idx]?.cnic?.message}
                      >
                        <input
                          type="text"
                          placeholder="61101-1234567-1"
                          {...register(`guarantors.${idx}.cnic`)}
                          className={`${inputClass} tabular-nums`}
                        />
                      </Field>
                      <div className="grid gap-3 grid-cols-2">
                        <Field
                          label="Mobile"
                          error={errors.guarantors?.[idx]?.phone?.message}
                        >
                          <input
                            type="text"
                            placeholder="+923001234567"
                            {...register(`guarantors.${idx}.phone`)}
                            className={`${inputClass} tabular-nums`}
                          />
                        </Field>
                        <Field
                          label="Relation"
                          error={errors.guarantors?.[idx]?.relation?.message}
                        >
                          <input
                            type="text"
                            placeholder="Brother / Colleague"
                            {...register(`guarantors.${idx}.relation`)}
                            className={inputClass}
                          />
                        </Field>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* Optional Note */}
              <Field
                label="Note for the landlord (optional)"
                error={errors.additional_notes?.message}
              >
                <textarea
                  rows={2}
                  placeholder="Share moving timeline, family details, or meter questions..."
                  {...register("additional_notes")}
                  className={inputClass}
                />
              </Field>
            </form>
          )}
        </div>

        {/* Sticky Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#D5DED8] bg-white px-6 py-4">
          {createdApp ? (
            <>
              <span className="inline-flex items-center gap-1.5 text-xs text-[#4C5E56]">
                <ShieldCheck
                  className="h-4 w-4 text-[#0F3D2E]"
                  aria-hidden="true"
                />
                You can also upload or replace photos later in My Applications.
              </span>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  router.push("/tenant/applications");
                }}
                className="rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
              >
                Open My Applications
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={onClose}
                className="rounded-md border border-[#CBD6CF] bg-white px-4 py-2 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
              >
                Cancel
              </button>
              {hasTenantRole && (
                <button
                  type="submit"
                  form="tenancy-application-form"
                  disabled={isSubmitting}
                  className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-5 py-2 text-sm font-medium text-white hover:bg-[#1F5C48] disabled:opacity-60"
                >
                  {isSubmitting && (
                    <Loader2
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                  )}
                  Submit &amp; continue to CNIC upload
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

const inputClass =
  "w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm text-[#13201B] placeholder:text-[#4C5E56]/60 focus:border-[#0F3D2E] focus:outline-none focus:ring-2 focus:ring-[#1F5C48]/20";

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1">
      <span className="block text-xs font-medium text-[#2d3e36]">{label}</span>
      {children}
      {error && <span className="block text-xs text-[#991B1B]">{error}</span>}
    </label>
  );
}
