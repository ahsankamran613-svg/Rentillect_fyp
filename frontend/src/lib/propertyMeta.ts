/**
 * Rentillect — Pakistani Property & Jurisdiction Metadata (Phase 2 / Module 2)
 *
 * Centralizes human-readable labels, statutory act names for all 6 Pakistani
 * rental regimes, utility meter labels, amenities, and compact PKR / Marla
 * formatters shared across the map, discovery grid, detail dossier, and wizard.
 */

import type {
  AreaUnit,
  FurnishingStatus,
  GovtHiringMode,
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
    shortStatute: "Islamabad Rent Law (IRRO 2001)",
    filingHint: "Submit to the ICT Rent Controller within 30 days and complete ICT Police tenant verification.",
  },
  punjab: {
    label: "Punjab",
    statute: "Punjab Rented Premises Act, 2009",
    shortStatute: "Punjab Rent Law (PRPA 2009)",
    filingHint: "Print on Punjab E-Stamp (Challan 32-A), file with the Rent Registrar, and register on the Police App within 15 days.",
  },
  sindh: {
    label: "Sindh",
    statute: "Sindh Rented Premises Ordinance, 1979",
    shortStatute: "Sindh Rent Law (SRPO 1979)",
    filingHint: "Attest the agreement with the Rent Controller and register on the Sindh Police TRUST portal within 48 hours.",
  },
  kpk: {
    label: "Khyber Pakhtunkhwa",
    statute: "KP Urban Rent Restriction Ordinance, 1959",
    shortStatute: "KP Rent Law",
    filingHint: "Include 2 CNIC references and submit to the local police station within 24 hours.",
  },
  balochistan: {
    label: "Balochistan",
    statute: "Balochistan Urban Rent Restriction Ordinance, 1959",
    shortStatute: "Balochistan Rent Law",
    filingHint: "Sign on stamp paper with 2 adult witnesses and inform the local police station.",
  },
  cantonment: {
    label: "Cantonment Board",
    statute: "Cantonments Rent Restriction Act, 1963",
    shortStatute: "Cantonment Rent Law",
    filingHint:
      "Handled by the Cantonment Board Rent Controller instead of city rent courts.",
    isCantonment: true,
  },
  federal: {
    label: "Federal",
    statute: "Transfer of Property Act, 1882 & Registration Act, 1908",
    shortStatute: "Federal Rent Rules",
    filingHint: "Applies nationwide for rental agreements of 12 months or longer.",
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

export const FURNISHING_OPTIONS: { value: FurnishingStatus; label: string }[] = [
  { value: "unfurnished", label: "Unfurnished" },
  { value: "semi_furnished", label: "Semi-furnished" },
  { value: "furnished", label: "Furnished" },
];

export const GOVT_HIRING_OPTIONS: {
  value: GovtHiringMode;
  label: string;
  description: string;
}[] = [
  {
    value: "not_eligible",
    label: "Not for Govt Hiring",
    description: "Standard private tenancy only",
  },
  {
    value: "accepted",
    label: "Govt Hiring accepted",
    description: "Open to both private tenants and AGPR / Treasury direct-pay govt employees",
  },
  {
    value: "only",
    label: "Govt Hiring only",
    description: "Reserved for federal/provincial govt employees (direct treasury rent payout)",
  },
];

export const ELECTRICITY_METER_OPTIONS: { value: Exclude<MeterType, "lpg_cylinder">; label: string }[] = [
  { value: "separate", label: "Separate meter" },
  { value: "shared", label: "Shared / Sub-meter" },
  { value: "none", label: "Not installed" },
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

const EXTRA_AMENITY_LABELS: Record<string, string> = {
  elevator: "Elevator / Lift",
  security_24_7: "24/7 Security",
  cctv: "CCTV Security",
  lawn: "Private Lawn",
  terrace: "Terrace / Balcony",
  wifi_fiber: "Fibre Internet Ready",
  ac: "Air Conditioning",
  geyser: "Gas / Electric Geyser",
};

export const PROPERTY_STATUS_META: Record<
  PropertyStatus,
  { label: string; badgeClass: string }
> = {
  active: {
    label: "Active",
    badgeClass:
      "bg-[var(--jade-soft)] text-[var(--jade-ink)] border-[var(--jade)]/30",
  },
  occupied: {
    label: "Occupied",
    badgeClass:
      "bg-[var(--brass-soft)] text-[var(--brass-ink)] border-[var(--brass)]/35",
  },
  draft: {
    label: "Draft",
    badgeClass: "bg-muted text-muted-foreground border-border",
  },
  delisted: {
    label: "Delisted",
    badgeClass: "bg-muted/70 text-muted-foreground border-border",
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

export function getFurnishingStatus(
  status?: FurnishingStatus | null,
  isFurnished?: boolean
): FurnishingStatus {
  if (status === "furnished" || status === "semi_furnished" || status === "unfurnished") {
    return status;
  }
  return isFurnished ? "furnished" : "unfurnished";
}

export function getFurnishingLabel(
  status?: FurnishingStatus | null,
  isFurnished?: boolean
): string {
  const resolved = getFurnishingStatus(status, isFurnished);
  return FURNISHING_OPTIONS.find((o) => o.value === resolved)?.label ?? "Unfurnished";
}

export function getGovtHiringLabel(mode?: GovtHiringMode | null): string {
  if (mode === "only") return "Govt Hiring only";
  if (mode === "accepted") return "Govt Hiring eligible";
  return "Private tenancy";
}

/**
 * Normalize a Pakistani phone number (03XX..., +923XX..., 00923XX...) and build
 * a direct WhatsApp chat URL (`https://wa.me/...`).
 */
export function buildWhatsAppUrl(
  phone: string | null | undefined,
  message?: string
): string | null {
  if (!phone) return null;
  const stripped = phone.replace(/[\s\-()]/g, "");
  let digits = "";
  if (stripped.startsWith("+")) {
    digits = stripped.slice(1);
  } else if (stripped.startsWith("0092")) {
    digits = `92${stripped.slice(4)}`;
  } else if (stripped.startsWith("03") && stripped.length === 11) {
    digits = `92${stripped.slice(1)}`;
  } else {
    digits = stripped;
  }
  if (!/^\d{10,15}$/.test(digits)) return null;
  const base = `https://wa.me/${digits}`;
  if (message && message.trim()) {
    return `${base}?text=${encodeURIComponent(message.trim())}`;
  }
  return base;
}

export function getMeterLabel(meter: MeterType): string {
  return METER_OPTIONS.find((o) => o.value === meter)?.label ?? meter;
}

export function getAmenityLabel(slug: string): string {
  const key = slug.trim().toLowerCase();
  const known =
    PAKISTANI_AMENITIES.find((a) => a.slug === key)?.label ??
    EXTRA_AMENITY_LABELS[key];
  if (known) return known;
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

/**
 * Join street address, sector/area, and city without repeating the sector or city name.
 */
export function formatPropertyLocation(
  streetAddress?: string | null,
  areaName?: string | null,
  cityName?: string | null
): string {
  const street = (streetAddress ?? "").trim();
  const area = (areaName ?? "").trim();
  const city = (cityName ?? "").trim();
  const parts: string[] = [];
  if (street) parts.push(street);
  if (area && !street.toLowerCase().includes(area.toLowerCase())) {
    parts.push(area);
  }
  const soFar = parts.join(" ").toLowerCase();
  if (city && !soFar.includes(city.toLowerCase())) {
    parts.push(city);
  }
  return parts.join(", ");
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
