/**
 * Rentillect — Zod Validators & Route-Guard Helpers (Phase 1 & Phase 2)
 *
 * Enforces Pakistani statutory formats (13-digit NADRA CNIC, +92/03 mobile
 * numbers, 24-character PK IBAN), Pakistani property wizard constraints
 * (Marla/Kanal/Sq.Yd/Sq.Ft sizes, PKR rent/deposits, meters), and role routing.
 */

import { z } from "zod";
import type { UserRole } from "@/types";

export const CNIC_PATTERN = /^\d{5}-\d{7}-\d$/;
export const PHONE_PATTERN = /^(\+92|0)3\d{9}$/;
export const IBAN_PATTERN = /^PK\d{2}[A-Z0-9]{20}$/;

export const PROTECTED_PATH_PREFIXES = [
  "/landlord",
  "/tenant",
  "/admin",
  "/profile",
] as const;

export const cnicSchema = z
  .string()
  .trim()
  .regex(CNIC_PATTERN, "Enter a valid 13-digit CNIC (e.g. 37405-1234567-1)");

export const phoneSchema = z
  .string()
  .trim()
  .transform((val) => val.replace(/[\s-]+/g, ""))
  .refine((val) => PHONE_PATTERN.test(val), {
    message: "Enter a valid Pakistani mobile (+923XXXXXXXXX or 03XXXXXXXXX)",
  });

export const ibanSchema = z
  .string()
  .trim()
  .transform((val) => val.replace(/\s+/g, "").toUpperCase())
  .refine((val) => IBAN_PATTERN.test(val), {
    message: "Enter a valid 24-character Pakistani IBAN starting with PK",
  });

const optionalText = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Must be ${max} characters or fewer`)
    .optional()
    .or(z.literal(""));

export const signupSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Enter your full legal name")
    .max(150, "Name must be 150 characters or fewer"),
  email: z.string().trim().email("Enter a valid email address"),
  password: z
    .string()
    .min(8, "Password must be at least 8 characters")
    .max(128, "Password is too long"),
  role: z.enum(["landlord", "tenant"], {
    message: "Choose whether you are starting as a Landlord or Tenant",
  }),
});

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});

export const profileUpdateSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Full name must be at least 2 characters")
    .max(150, "Full name must be 150 characters or fewer"),
  father_or_husband_name: optionalText(150),
  phone: z
    .string()
    .trim()
    .optional()
    .or(z.literal(""))
    .refine(
      (val) => !val || PHONE_PATTERN.test(val.replace(/[\s-]+/g, "")),
      "Enter a valid Pakistani mobile (+923XXXXXXXXX or 03XXXXXXXXX)"
    ),
  cnic: z
    .string()
    .trim()
    .optional()
    .or(z.literal(""))
    .refine(
      (val) => !val || CNIC_PATTERN.test(val),
      "Enter a valid 13-digit CNIC (XXXXX-XXXXXXX-X)"
    ),
  permanent_address: optionalText(500),
  bank_name: optionalText(100),
  iban: z
    .string()
    .trim()
    .optional()
    .or(z.literal(""))
    .refine(
      (val) => !val || IBAN_PATTERN.test(val.replace(/\s+/g, "").toUpperCase()),
      "Enter a valid 24-character Pakistani IBAN (PKXX...)"
    ),
});

// ---------------------------------------------------------------------------
// Phase 2: Pakistani Property Size & 4-Step Listing Wizard Schemas
// ---------------------------------------------------------------------------
export const propertyAreaSizeSchema = z
  .object({
    area_size: z.coerce
      .number()
      .positive("Area size must be greater than zero"),
    area_unit: z.enum(["marla", "kanal", "sq_yards", "sq_ft"]),
  })
  .superRefine((val, ctx) => {
    const limits: Record<typeof val.area_unit, { min: number; max: number; label: string }> = {
      marla: { min: 1, max: 200, label: "Marla" },
      kanal: { min: 0.25, max: 50, label: "Kanal" },
      sq_yards: { min: 25, max: 10000, label: "Sq. Yards" },
      sq_ft: { min: 100, max: 100000, label: "Sq. Ft" },
    };
    const rule = limits[val.area_unit];
    if (val.area_size < rule.min || val.area_size > rule.max) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["area_size"],
        message: `${rule.label} size must be between ${rule.min} and ${rule.max}`,
      });
    }
  });

export const propertyWizardSchema = z
  .object({
    // Step 1: Type & Pakistani Specs
    title: z
      .string()
      .trim()
      .min(5, "Listing title must be at least 5 characters")
      .max(200, "Listing title must be 200 characters or fewer"),
    description: optionalText(4000),
    property_type: z.enum([
      "upper_portion",
      "lower_portion",
      "full_house",
      "apartment",
      "annex",
      "hostel_room",
      "commercial",
    ]),
    area_size: z.coerce.number().positive("Enter a valid area size"),
    area_unit: z.enum(["marla", "kanal", "sq_yards", "sq_ft"]),
    bedrooms: z.coerce.number().int().min(0).max(30),
    bathrooms: z.coerce.number().int().min(0).max(30),
    is_furnished: z.boolean().default(false),
    furnishing_status: z
      .enum(["unfurnished", "semi_furnished", "furnished"])
      .default("unfurnished"),
    govt_hiring_mode: z
      .enum(["not_eligible", "accepted", "only"])
      .default("not_eligible"),
    govt_hiring_bps_min: z
      .preprocess(
        (v) => (v === "" || v === null || v === undefined ? null : v),
        z.coerce.number().int().min(1, "BPS must be 1–22").max(22, "BPS must be 1–22").nullable()
      ),
    govt_hiring_bps_max: z
      .preprocess(
        (v) => (v === "" || v === null || v === undefined ? null : v),
        z.coerce.number().int().min(1, "BPS must be 1–22").max(22, "BPS must be 1–22").nullable()
      ),
    govt_hiring_notes: optionalText(1000),
    occupancy_preference: z.enum([
      "any",
      "family_only",
      "bachelors_only",
      "female_only",
    ]),
    electricity_meter: z.enum(["separate", "shared", "none"]),
    gas_meter: z.enum(["separate", "shared", "lpg_cylinder", "none"]),

    // Step 2: Location & Map Pin
    city_id: z.coerce.number().int().positive("Select a Pakistani city"),
    area_id: z.coerce.number().int().positive("Select a sector or locality"),
    street_address: optionalText(500),
    latitude: z.number().min(-90).max(90).nullable(),
    longitude: z.number().min(-180).max(180).nullable(),

    // Step 3: Rent & Terms
    rent_amount: z.coerce
      .number()
      .min(3000, "Monthly rent must be at least PKR 3,000")
      .max(100000000, "Monthly rent exceeds limit"),
    security_deposit_months: z.coerce.number().int().min(0).max(12),
    advance_rent_months: z.coerce.number().int().min(0).max(12),
    society_maintenance_fee: z.coerce.number().min(0).max(10000000),
    amenities: z.array(z.string()),
    available_from: z.string().optional().or(z.literal("")),
    status: z.enum(["draft", "active"]),
  })
  .superRefine((val, ctx) => {
    const check = propertyAreaSizeSchema.safeParse({
      area_size: val.area_size,
      area_unit: val.area_unit,
    });
    if (!check.success) {
      check.error.issues.forEach((issue) =>
        ctx.addIssue({
          code: "custom",
          path: issue.path,
          message: issue.message,
        })
      );
    }
    if (
      val.govt_hiring_mode !== "not_eligible" &&
      val.govt_hiring_bps_min != null &&
      val.govt_hiring_bps_max != null &&
      val.govt_hiring_bps_min > val.govt_hiring_bps_max
    ) {
      ctx.addIssue({
        code: "custom",
        path: ["govt_hiring_bps_max"],
        message: "Max BPS grade must be greater than or equal to Min BPS grade",
      });
    }
  });

export type SignupFormValues = z.infer<typeof signupSchema>;
export type LoginFormValues = z.infer<typeof loginSchema>;
export type ProfileFormValues = z.infer<typeof profileUpdateSchema>;
export type PropertyWizardValues = z.infer<typeof propertyWizardSchema>;

// ---------------------------------------------------------------------------
// Phase 3: Applicant Screening & 2-Guarantor Validation (Module 3)
// ---------------------------------------------------------------------------
export const guarantorSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, "Enter guarantor full name")
    .max(150, "Name must be 150 characters or fewer"),
  cnic: cnicSchema,
  phone: phoneSchema,
  relation: z
    .string()
    .trim()
    .min(2, "Specify relation (e.g. Brother, Colleague)")
    .max(80, "Relation must be 80 characters or fewer"),
});

export const applicationFormSchema = z
  .object({
    occupancy_type: z.enum(["family", "bachelors", "students", "individual"]),
    applicant_gender: z
      .enum(["male", "female", "other"])
      .optional()
      .or(z.literal(""))
      .transform((v) => (v === "" ? undefined : v)),
    household_size: z.coerce
      .number()
      .int("Enter a whole number")
      .min(1, "At least 1 occupant is required")
      .max(30, "Household size cannot exceed 30"),
    income_source: z.enum([
      "salaried",
      "business",
      "freelancer",
      "student_sponsored",
    ]),
    occupation: optionalText(150),
    employer_or_institution: z
      .string()
      .trim()
      .min(2, "Enter employer, business name, or university")
      .max(150, "Must be 150 characters or fewer"),
    monthly_income: z.coerce
      .number()
      .min(0, "Monthly income cannot be negative")
      .max(1_000_000_000, "Monthly income exceeds limit"),
    move_in_date: z
      .string()
      .trim()
      .regex(/^\d{4}-\d{2}-\d{2}$/, "Select a valid move-in date"),
    intended_months: z.coerce
      .number()
      .int()
      .min(1, "Minimum tenancy duration is 1 month")
      .max(60, "Maximum tenancy duration is 60 months"),
    guarantors: z
      .array(guarantorSchema)
      .length(2, "Two adult guarantors with valid CNICs are required"),
    additional_notes: optionalText(1000),
    is_govt_hiring: z.boolean().default(false),
    govt_bps_grade: z
      .preprocess(
        (v) => (v === "" || v === null || v === undefined ? null : v),
        z.coerce.number().int().min(1, "BPS must be 1–22").max(22, "BPS must be 1–22").nullable()
      ),
    govt_department: optionalText(180),
    govt_entitlement_ceiling: z
      .preprocess(
        (v) => (v === "" || v === null || v === undefined ? null : v),
        z.coerce.number().min(0, "Ceiling cannot be negative").max(10_000_000).nullable()
      ),
  })
  .superRefine((val, ctx) => {
    if (
      val.guarantors.length === 2 &&
      val.guarantors[0].cnic === val.guarantors[1].cnic
    ) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["guarantors", 1, "cnic"],
        message: "Second guarantor must have a different CNIC from the first",
      });
    }
  });

export type ApplicationFormValues = z.infer<typeof applicationFormSchema>;

/**
 * Return True when a pathname requires an authenticated Supabase session.
 */
export function isProtectedPath(pathname: string): boolean {
  return PROTECTED_PATH_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

/**
 * Determine the default post-login landing route based on the user's roles.
 * Priority: admin -> /admin/disputes, landlord -> /landlord, tenant -> /tenant.
 */
export function getDefaultRouteForRoles(roles: readonly UserRole[]): string {
  if (roles.includes("admin")) return "/admin/disputes";
  if (roles.includes("landlord")) return "/landlord";
  if (roles.includes("tenant")) return "/tenant";
  return "/profile";
}

/**
 * Reject protocol-relative (`//evil.com`), absolute (`https://...`), or backslash
 * URLs to prevent open redirects after authentication.
 */
export function isSafeInternalRedirectPath(
  pathname: string | null | undefined
): pathname is string {
  if (!pathname) return false;
  if (!pathname.startsWith("/")) return false;
  if (pathname.startsWith("//")) return false;
  if (pathname.includes("://") || pathname.includes("\\")) return false;
  return true;
}

/**
 * Verify whether a user holding `roles` is permitted to view `pathname`.
 */
export function canAccessPath(
  pathname: string,
  roles: readonly UserRole[]
): boolean {
  if (!isSafeInternalRedirectPath(pathname)) return false;
  if (pathname === "/admin" || pathname.startsWith("/admin/")) {
    return roles.includes("admin");
  }
  if (pathname === "/landlord" || pathname.startsWith("/landlord/")) {
    return roles.includes("landlord");
  }
  if (pathname === "/tenant" || pathname.startsWith("/tenant/")) {
    return roles.includes("tenant");
  }
  return true;
}
