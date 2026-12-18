/**
 * Rentillect — Frontend Unit Tests for Migration 004 Features
 *
 * Verifies:
 *   1. WhatsApp URL normalization for Pakistani numbers (`buildWhatsAppUrl`)
 *   2. Semi-furnished helpers (`getFurnishingStatus`, `getFurnishingLabel`)
 *   3. Government Hiring metadata & payment method (`govt_treasury_direct`)
 *   4. Zod schemas for Property Wizard (furnishing + Govt Hiring BPS bounds)
 *      and Application Form (`applicant_gender` + Govt Hiring ceiling/BPS)
 *   5. Post-login / post-signup redirect safety for `/properties/:id`
 */

import { describe, expect, it } from "vitest";
import {
  buildWhatsAppUrl,
  getFurnishingLabel,
  getFurnishingStatus,
  getGovtHiringLabel,
} from "@/lib/propertyMeta";
import { PAYMENT_METHOD_META } from "@/lib/phase6Meta";
import {
  applicationFormSchema,
  canAccessPath,
  isSafeInternalRedirectPath,
  propertyWizardSchema,
} from "@/lib/validators";

describe("WhatsApp redirect URL builder", () => {
  it("normalizes Pakistani 03XX local mobile numbers to 923XX", () => {
    expect(buildWhatsAppUrl("0300-1234567")).toBe("https://wa.me/923001234567");
  });

  it("normalizes +92 and 0092 numbers and encodes prefilled messages", () => {
    expect(buildWhatsAppUrl("+92 321 7654321", "Salam, interested!")).toBe(
      "https://wa.me/923217654321?text=Salam%2C%20interested!"
    );
    expect(buildWhatsAppUrl("00923331112233")).toBe("https://wa.me/923331112233");
  });

  it("returns null for empty or invalid phone numbers", () => {
    expect(buildWhatsAppUrl(null)).toBeNull();
    expect(buildWhatsAppUrl("")).toBeNull();
    expect(buildWhatsAppUrl("abc-123")).toBeNull();
  });
});

describe("Semi-furnished & Government Hiring metadata", () => {
  it("resolves furnishing_status and falls back to legacy is_furnished", () => {
    expect(getFurnishingStatus("semi_furnished", false)).toBe("semi_furnished");
    expect(getFurnishingLabel("semi_furnished", false)).toBe("Semi-furnished");
    expect(getFurnishingLabel(undefined, true)).toBe("Furnished");
    expect(getFurnishingLabel(undefined, false)).toBe("Unfurnished");
  });

  it("formats government hiring badges and treasury payment method", () => {
    expect(getGovtHiringLabel("accepted")).toBe("Govt Hiring eligible");
    expect(getGovtHiringLabel("only")).toBe("Govt Hiring only");
    expect(getGovtHiringLabel("not_eligible")).toBe("Private tenancy");
    expect(PAYMENT_METHOD_META.govt_treasury_direct.requiresRef).toBe(true);
    expect(PAYMENT_METHOD_META.govt_treasury_direct.label).toContain("AGPR");
  });
});

describe("Property Wizard & Application Zod schemas (Migration 004 fields)", () => {
  const baseProperty = {
    title: "10 Marla Semi-Furnished Portion E-11",
    description: "Clean unit",
    property_type: "upper_portion" as const,
    area_size: 10,
    area_unit: "marla" as const,
    bedrooms: 3,
    bathrooms: 3,
    is_furnished: false,
    furnishing_status: "semi_furnished" as const,
    govt_hiring_mode: "accepted" as const,
    govt_hiring_bps_min: 14,
    govt_hiring_bps_max: 19,
    occupancy_preference: "family_only" as const,
    electricity_meter: "separate" as const,
    gas_meter: "separate" as const,
    city_id: 1,
    area_id: 101,
    street_address: "Street 12",
    latitude: 33.699,
    longitude: 72.974,
    rent_amount: 85000,
    security_deposit_months: 2,
    advance_rent_months: 1,
    society_maintenance_fee: 0,
    amenities: [],
    available_from: "",
    status: "active" as const,
  };

  it("accepts semi_furnished + valid Govt Hiring BPS range", () => {
    const parsed = propertyWizardSchema.safeParse(baseProperty);
    expect(parsed.success).toBe(true);
  });

  it("rejects inverted Govt Hiring BPS range (min > max)", () => {
    const parsed = propertyWizardSchema.safeParse({
      ...baseProperty,
      govt_hiring_bps_min: 20,
      govt_hiring_bps_max: 14,
    });
    expect(parsed.success).toBe(false);
  });

  it("accepts applicant_gender and govt hiring fields in applicationFormSchema", () => {
    const parsed = applicationFormSchema.safeParse({
      occupancy_type: "bachelors",
      applicant_gender: "male",
      household_size: 1,
      income_source: "salaried",
      employer_or_institution: "Federal Directorate of Education",
      monthly_income: 120000,
      move_in_date: "2026-12-01",
      intended_months: 11,
      is_govt_hiring: true,
      govt_bps_grade: 17,
      govt_department: "Education",
      govt_entitlement_ceiling: 55000,
      guarantors: [
        { name: "Ali Khan", cnic: "61101-1111111-1", phone: "03001112233", relation: "Brother" },
        { name: "Omar Tariq", cnic: "61101-2222222-3", phone: "03214445566", relation: "Colleague" },
      ],
    });
    expect(parsed.success).toBe(true);
  });

  it("preserves null for blank/null optional govt hiring numeric fields instead of coercing to 0", () => {
    const appParsed = applicationFormSchema.safeParse({
      occupancy_type: "family",
      applicant_gender: "",
      household_size: 3,
      income_source: "salaried",
      employer_or_institution: "NUST",
      monthly_income: 150000,
      move_in_date: "2026-12-01",
      intended_months: 11,
      is_govt_hiring: false,
      govt_bps_grade: "",
      govt_department: "",
      govt_entitlement_ceiling: "",
      guarantors: [
        { name: "Ali Khan", cnic: "61101-1111111-1", phone: "03001112233", relation: "Brother" },
        { name: "Omar Tariq", cnic: "61101-2222222-3", phone: "03214445566", relation: "Colleague" },
      ],
    });
    expect(appParsed.success).toBe(true);
    if (appParsed.success) {
      expect(appParsed.data.applicant_gender).toBeUndefined();
      expect(appParsed.data.govt_bps_grade).toBeNull();
      expect(appParsed.data.govt_entitlement_ceiling).toBeNull();
    }

    const nullCeilingParsed = applicationFormSchema.safeParse({
      occupancy_type: "family",
      applicant_gender: undefined,
      household_size: 2,
      income_source: "salaried",
      employer_or_institution: "NUST",
      monthly_income: 150000,
      move_in_date: "2026-12-01",
      intended_months: 11,
      is_govt_hiring: true,
      govt_bps_grade: null,
      govt_entitlement_ceiling: null,
      guarantors: [
        { name: "Ali Khan", cnic: "61101-1111111-1", phone: "03001112233", relation: "Brother" },
        { name: "Omar Tariq", cnic: "61101-2222222-3", phone: "03214445566", relation: "Colleague" },
      ],
    });
    expect(nullCeilingParsed.success).toBe(true);
    if (nullCeilingParsed.success) {
      expect(nullCeilingParsed.data.govt_entitlement_ceiling).toBeNull();
    }

    const propParsed = propertyWizardSchema.safeParse({
      ...baseProperty,
      govt_hiring_bps_min: "",
      govt_hiring_bps_max: "",
    });
    expect(propParsed.success).toBe(true);
    if (propParsed.success) {
      expect(propParsed.data.govt_hiring_bps_min).toBeNull();
      expect(propParsed.data.govt_hiring_bps_max).toBeNull();
    }
  });
});

describe("Post-login / post-signup property redirect preservation", () => {
  it("allows returning any role back to a viewed property detail route", () => {
    const path = "/properties/prop-123";
    expect(isSafeInternalRedirectPath(path)).toBe(true);
    expect(canAccessPath(path, ["tenant"])).toBe(true);
    expect(canAccessPath(path, ["landlord"])).toBe(true);
    expect(isSafeInternalRedirectPath("https://evil.example/properties/1")).toBe(false);
  });
});
