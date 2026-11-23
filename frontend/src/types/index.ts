/**
 * Rentillect — Shared Frontend Domain Types (Phase 1 & Phase 2)
 *
 * Mirrors the FastAPI Pydantic schemas for profiles, dual-role RBAC,
 * Pakistani cities/areas/jurisdictions, properties, and Cloudinary images.
 */

export type UserRole = "landlord" | "tenant" | "admin";
export type ActiveView = "landlord" | "tenant" | "admin";
export type AccountStatus = "active" | "suspended";

export type LegalJurisdiction =
  | "punjab"
  | "sindh"
  | "islamabad"
  | "kpk"
  | "balochistan"
  | "cantonment"
  | "federal";

export type PropertyType =
  | "upper_portion"
  | "lower_portion"
  | "full_house"
  | "apartment"
  | "annex"
  | "hostel_room"
  | "commercial";

export type PropertyStatus = "draft" | "active" | "occupied" | "delisted";
export type AreaUnit = "marla" | "kanal" | "sq_yards" | "sq_ft";
export type OccupancyPreference =
  | "any"
  | "family_only"
  | "bachelors_only"
  | "female_only";
export type MeterType = "separate" | "shared" | "lpg_cylinder" | "none";

export interface Profile {
  id: string;
  full_name: string;
  father_or_husband_name: string | null;
  phone: string | null;
  cnic: string | null;
  permanent_address: string | null;
  avatar_url: string | null;
  bank_name: string | null;
  iban: string | null;
  account_status: AccountStatus;
  suspension_reason: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface DashboardSummary {
  properties_count: number;
  applications_count: number;
  active_leases_count: number;
  open_disputes_count: number;
}

export interface ProfileMeResponse {
  profile: Profile;
  roles: UserRole[];
  email: string | null;
  summary: DashboardSummary;
}

export interface ProfileUpdatePayload {
  full_name?: string;
  father_or_husband_name?: string | null;
  phone?: string | null;
  cnic?: string | null;
  permanent_address?: string | null;
  bank_name?: string | null;
  iban?: string | null;
}

export interface GrantRoleResponse {
  roles: UserRole[];
  granted_role: UserRole;
}

export interface City {
  id: number;
  name: string;
  province: string;
  center_lat: number;
  center_lng: number;
}

export interface Area {
  id: number;
  city_id: number;
  name: string;
  jurisdiction: LegalJurisdiction;
  center_lat: number | null;
  center_lng: number | null;
}

export interface PropertyImage {
  id: string;
  property_id: string;
  cloudinary_url: string;
  cloudinary_public_id: string;
  is_cover: boolean;
  display_order: number;
  created_at: string | null;
}

export interface PropertyOwnerSummary {
  id: string;
  full_name: string;
  phone: string | null;
}

export interface PropertySummary {
  id: string;
  owner_id: string;
  title: string;
  description: string | null;
  property_type: PropertyType;
  status: PropertyStatus;

  city_id: number;
  city_name: string | null;
  area_id: number;
  area_name: string | null;
  jurisdiction: LegalJurisdiction;
  street_address: string | null;
  latitude: number | null;
  longitude: number | null;

  area_size: number;
  area_unit: AreaUnit;
  rent_amount: number;
  security_deposit_months: number;
  advance_rent_months: number;
  society_maintenance_fee: number;

  bedrooms: number;
  bathrooms: number;
  is_furnished: boolean;
  occupancy_preference: OccupancyPreference;
  electricity_meter: MeterType;
  gas_meter: MeterType;
  amenities: string[];
  available_from: string | null;

  cover_image_url: string | null;
  images_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface PropertyDetail extends PropertySummary {
  images: PropertyImage[];
  owner: PropertyOwnerSummary | null;
}

export interface PropertyListResponse {
  items: PropertySummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PropertySearchFilters {
  city_id?: number;
  area_id?: number;
  jurisdiction?: LegalJurisdiction;
  property_type?: PropertyType;
  occupancy_preference?: OccupancyPreference;
  electricity_meter?: MeterType;
  min_rent?: number;
  max_rent?: number;
  bedrooms?: number;
  is_furnished?: boolean;
  page?: number;
  page_size?: number;
}

export interface PropertyPayload {
  title: string;
  description?: string | null;
  property_type: PropertyType;
  status?: "draft" | "active" | "delisted";

  city_id: number;
  area_id: number;
  street_address?: string | null;
  latitude?: number | null;
  longitude?: number | null;

  area_size: number;
  area_unit: AreaUnit;
  rent_amount: number;
  security_deposit_months: number;
  advance_rent_months: number;
  society_maintenance_fee: number;

  bedrooms: number;
  bathrooms: number;
  is_furnished: boolean;
  occupancy_preference: OccupancyPreference;
  electricity_meter: MeterType;
  gas_meter: MeterType;
  amenities: string[];
  available_from?: string | null;
}

export interface PropertyImagePayload {
  cloudinary_url: string;
  cloudinary_public_id: string;
  is_cover?: boolean;
  display_order?: number;
}
