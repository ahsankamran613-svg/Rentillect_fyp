/**
 * Rentillect — Phase 2 Parameterized Vitest Suite (Milestone M2)
 *
 * Tests Pakistani Marla/Kanal/Sq.Yd/Sq.Ft size validators, 4-step property
 * wizard Zod validation, PKR & compact map-pin currency formatting, and
 * statutory metadata for all 6 Pakistani rental jurisdictions.
 */

import { describe, expect, it } from "vitest";
import { formatPKR } from "@/lib/api";
import {
  formatAreaSize,
  formatCompactPKR,
  JURISDICTION_META,
} from "@/lib/propertyMeta";
import {
  propertyAreaSizeSchema,
  propertyWizardSchema,
} from "@/lib/validators";
import type { AreaUnit, LegalJurisdiction } from "@/types";

describe("Pakistani Marla / Kanal / Sq.Yd / Sq.Ft size validation", () => {
  it.each<[number, AreaUnit, boolean]>([
    [5, "marla", true],
    [10, "marla", true],
    [0.5, "marla", false],       // below 1 Marla
    [250, "marla", false],       // above 200 Marla
    [1, "kanal", true],
    [0.5, "kanal", true],
    [0.1, "kanal", false],       // below 0.25 Kanal
    [250, "sq_yards", true],
    [10, "sq_yards", false],     // below 25 Sq. Yards
    [1200, "sq_ft", true],
    [50, "sq_ft", false],        // below 100 Sq. Ft
    [0, "marla", false],
    [-5, "marla", false],
  ])("propertyAreaSizeSchema(%s %s) -> valid=%s", (area_size, area_unit, expected) => {
    const res = propertyAreaSizeSchema.safeParse({ area_size, area_unit });
    expect(res.success).toBe(expected);
  });
});

describe("PKR currency and area formatting", () => {
  it.each<[number, string]>([
    [115000, "PKR 115,000"],
    [85000, "PKR 85,000"],
    [0, "PKR 0"],
    [-500, "PKR 0"],
  ])("formatPKR(%s) -> %s", (amount, expected) => {
    expect(formatPKR(amount)).toBe(expected);
  });

  it.each<[number, string]>([
    [115000, "PKR 115k"],
    [85500, "PKR 85.5k"],
    [1000000, "PKR 1M"],
    [1500000, "PKR 1.5M"],
    [850, "PKR 850"],
    [0, "PKR 0"],
  ])("formatCompactPKR(%s) -> %s", (amount, expected) => {
    expect(formatCompactPKR(amount)).toBe(expected);
  });

  it.each<[number, AreaUnit, string]>([
    [10, "marla", "10 Marla"],
    [1.5, "kanal", "1.5 Kanal"],
    [250, "sq_yards", "250 Sq. Yards"],
    [1200, "sq_ft", "1200 Sq. Ft"],
  ])("formatAreaSize(%s, %s) -> %s", (size, unit, expected) => {
    expect(formatAreaSize(size, unit)).toBe(expected);
  });
});

describe("Pakistani 6-jurisdiction statute metadata", () => {
  it.each<[LegalJurisdiction, string, boolean]>([
    ["islamabad", "Islamabad Rent Restriction Ordinance, 2001", false],
    ["punjab", "Punjab Rented Premises Act, 2009", false],
    ["sindh", "Sindh Rented Premises Ordinance, 1979", false],
    ["kpk", "KP Urban Rent Restriction Ordinance, 1959", false],
    ["balochistan", "Balochistan Urban Rent Restriction Ordinance, 1959", false],
    ["cantonment", "Cantonments Rent Restriction Act, 1963", true],
  ])("JURISDICTION_META[%s] matches statute", (jurisdiction, statute, isCantt) => {
    const meta = JURISDICTION_META[jurisdiction];
    expect(meta.statute).toBe(statute);
    expect(Boolean(meta.isCantonment)).toBe(isCantt);
  });
});

describe("4-step property wizard Zod validation", () => {
  const validPayload = {
    title: "10 Marla Upper Portion in Rawalpindi Cantt",
    description: "Independent entrance, separate IESCO & SNGPL meters.",
    property_type: "upper_portion",
    area_size: 10,
    area_unit: "marla",
    bedrooms: 3,
    bathrooms: 3,
    is_furnished: false,
    occupancy_preference: "family_only",
    electricity_meter: "separate",
    gas_meter: "separate",
    city_id: 2,
    area_id: 202,
    street_address: "Street 4, Chaklala",
    latitude: 33.5973,
    longitude: 73.0479,
    rent_amount: 115000,
    security_deposit_months: 2,
    advance_rent_months: 1,
    society_maintenance_fee: 3000,
    amenities: ["ups_solar", "parking"],
    available_from: "2026-12-01",
    status: "active",
  };

  it.each<[string, Record<string, unknown>, boolean]>([
    ["valid Rawalpindi Cantt portion", {}, true],
    ["short title rejected", { title: "Flat" }, false],
    ["missing city rejected", { city_id: 0 }, false],
    ["missing area rejected", { area_id: 0 }, false],
    ["below minimum PKR rent rejected", { rent_amount: 500 }, false],
    ["invalid Marla size rejected", { area_size: 0.2, area_unit: "marla" }, false],
    ["security months above 12 rejected", { security_deposit_months: 15 }, false],
  ])("%s -> valid=%s", (_label, override, expected) => {
    const res = propertyWizardSchema.safeParse({ ...validPayload, ...override });
    expect(res.success).toBe(expected);
  });
});
