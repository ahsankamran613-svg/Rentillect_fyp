/**
 * Rentillect — Pakistani Property & Jurisdiction Metadata (Phase 2 / Module 2)
 *
 * Centralizes human-readable labels, statutory act names for all 6 Pakistani
 * rental regimes, utility meter labels, amenities, and compact PKR / Marla
 * formatters shared across the map, discovery grid, detail dossier, and wizard.
 */

import type {
  AreaUnit,
  LegalJurisdiction,
  MeterType,
  OccupancyPreference,
  PropertyStatus,
  PropertyType,
} from "@/types";

export interface JurisdictionInfo {
  label: string;
  statute: string;
  shortStatute: string;
  filingHint: string;
  isCantonment?: boolean;
}

export const JURISDICTION_META: Record<LegalJurisdiction, JurisdictionInfo> = {
  islamabad: {
    label: "Islamabad (ICT)",
    statute: "Islamabad Rent Restriction Ordinance, 2001",
    shortStatute: "IRRO 2001",
    filingHint: "Rent Controller submission within 30 days plus ICT Police verification.",
  },
  punjab: {
    label: "Punjab",
    statute: "Punjab Rented Premises Act, 2009",
    shortStatute: "PRPA 2009",
    filingHint: "E-Stamp Challan 32-A, Rent Registrar filing, and Police App within 15 days.",
  },
  sindh: {
    label: "Sindh",
    statute: "Sindh Rented Premises Ordinance, 1979",
    shortStatute: "SRPO 1979",
    filingHint: "Rent Controller attestation and Sindh TRUST Police registration within 48 hours.",
  },
  kpk: {
    label: "Khyber Pakhtunkhwa",
    statute: "KP Urban Rent Restriction Ordinance, 1959",
    shortStatute: "KP Rent Act & 2014 Security Act",
    filingHint: "Two CNIC references and local police station submission within 24 hours.",
  },
  balochistan: {
    label: "Balochistan",
    statute: "Balochistan Urban Rent Restriction Ordinance, 1959",
    shortStatute: "Balochistan Rent Ordinance",
    filingHint: "Stamp paper execution with 2 witnesses and local police station intimation.",
  },
  cantonment: {
    label: "Cantonment Board",
    statute: "Cantonments Rent Restriction Act, 1963",
    shortStatute: "Cantonments Act 1963",
    filingHint:
      "Routed to Cantonment Board Rent Controller rather than provincial rent tribunals.",
    isCantonment: true,
  },
  federal: {
    label: "Federal",
    statute: "Transfer of Property Act, 1882 & Registration Act, 1908",
    shortStatute: "Federal Baseline",
    filingHint: "Nationwide statutory baseline for leases of 12 months or longer.",
  },
};

export const PROPERTY_TYPE_OPTIONS: { value: PropertyType; label: string }[] = [
  { value: "upper_portion", label: "Upper portion" },
  { value: "lower_portion", label: "Lower portion" },
  { value: "full_house", label: "Full house" },
  { value: "apartment", label: "Flat / Apartment" },
  { value: "annex", label: "Annex" },
  { value: "hostel_room", label: "Hostel room" },
  { value: "commercial", label: "Commercial" },
];

export const AREA_UNIT_OPTIONS: { value: AreaUnit; label: string }[] = [
  { value: "marla", label: "Marla" },
  { value: "kanal", label: "Kanal" },
  { value: "sq_yards", label: "Sq. Yards" },
  { value: "sq_ft", label: "Sq. Ft" },
];

export const OCCUPANCY_OPTIONS: { value: OccupancyPreference; label: string }[] = [
  { value: "any", label: "Any tenant" },
  { value: "family_only", label: "Family only" },
  { value: "bachelors_only", label: "Bachelors only" },
  { value: "female_only", label: "Female only" },
];

export const METER_OPTIONS: { value: MeterType; label: string }[] = [
  { value: "separate", label: "Separate meter" },
  { value: "shared", label: "Shared / Sub-meter" },
  { value: "lpg_cylinder", label: "LPG cylinder" },
  { value: "none", label: "Not installed" },
];

export const PAKISTANI_AMENITIES: { slug: string; label: string }[] = [
  { slug: "ups_solar", label: "UPS / Solar backup" },
  { slug: "sweet_water", label: "Sweet water / Boring" },
  { slug: "parking", label: "Dedicated car parking" },
  { slug: "servant_quarter", label: "Servant quarter" },
  { slug: "backup_generator", label: "Society generator" },
  { slug: "lawn_terrace", label: "Lawn / Terrace" },
  { slug: "cctv_security", label: "Gated / CCTV security" },
  { slug: "fibre_internet", label: "Fibre internet ready" },
];

export const PROPERTY_STATUS_META: Record<
  PropertyStatus,
  { label: string; badgeClass: string }
> = {
  active: {
    label: "Active",
    badgeClass: "bg-[#edf4f0] text-[#0F3D2E] border-[#0F3D2E]/25",
  },
  occupied: {
    label: "Occupied",
    badgeClass: "bg-[#fffbeb] text-[#92400e] border-[#B45309]/35",
  },
  draft: {
    label: "Draft",
    badgeClass: "bg-[#eef2ef] text-[#4C5E56] border-[#CBD6CF]",
  },
  delisted: {
    label: "Delisted",
    badgeClass: "bg-[#f4f5f4] text-[#64746d] border-[#D5DED8]",
  },
};

export function getPropertyTypeLabel(type: PropertyType): string {
  return PROPERTY_TYPE_OPTIONS.find((o) => o.value === type)?.label ?? type;
}

export function getAreaUnitLabel(unit: AreaUnit): string {
  return AREA_UNIT_OPTIONS.find((o) => o.value === unit)?.label ?? unit;
}

export function getOccupancyLabel(pref: OccupancyPreference): string {
  return OCCUPANCY_OPTIONS.find((o) => o.value === pref)?.label ?? pref;
}

export function getMeterLabel(meter: MeterType): string {
  return METER_OPTIONS.find((o) => o.value === meter)?.label ?? meter;
}

export function getAmenityLabel(slug: string): string {
  return (
    PAKISTANI_AMENITIES.find((a) => a.slug === slug)?.label ??
    slug.replace(/_/g, " ")
  );
}

/**
 * Format compact PKR rent badges for MapLibre GL price markers (e.g., "PKR 115k", "PKR 1.2M").
 */
export function formatCompactPKR(amount: number): string {
  if (!Number.isFinite(amount) || amount <= 0) return "PKR 0";
  if (amount >= 1_000_000) {
    const m = amount / 1_000_000;
    return `PKR ${Number.isInteger(m) ? m : m.toFixed(1).replace(/\.0$/, "")}M`;
  }
  if (amount >= 1_000) {
    const k = amount / 1_000;
    return `PKR ${Number.isInteger(k) ? k : k.toFixed(1).replace(/\.0$/, "")}k`;
  }
  return `PKR ${Math.round(amount)}`;
}

/**
 * Format Pakistani property size cleanly (e.g., "10 Marla", "1.5 Kanal").
 */
export function formatAreaSize(size: number, unit: AreaUnit): string {
  const formatted = Number.isInteger(size) ? String(size) : String(Number(size.toFixed(2)));
  return `${formatted} ${getAreaUnitLabel(unit)}`;
}
