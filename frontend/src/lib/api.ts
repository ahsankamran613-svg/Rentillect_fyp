/**
 * Rentillect — Frontend API Client Helper (Phase 0, 1 & 2)
 *
 * Centralizes typed REST calls to the FastAPI backend (`NEXT_PUBLIC_API_URL`),
 * attaching Bearer JWT tokens and surfacing structured error details (including
 * suspended-account reasons and occupied-property conflicts).
 */

import type {
  Area,
  City,
  GrantRoleResponse,
  Profile,
  ProfileMeResponse,
  ProfileUpdatePayload,
  PropertyDetail,
  PropertyImage,
  PropertyImagePayload,
  PropertyListResponse,
  PropertyPayload,
  PropertySearchFilters,
  PropertySummary,
} from "@/types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://localhost:8000/api/v1";

export interface HealthStatus {
  status: "ok" | "degraded";
  db: "connected" | "unconfigured" | "error";
  cities_count: number;
  detail?: string | null;
}

export class ApiError extends Error {
  status: number;
  reason?: string;

  constructor(message: string, status: number, reason?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.reason = reason;
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  mergedHeaders.set("Accept", "application/json");
  if (rest.body && !mergedHeaders.has("Content-Type")) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed with HTTP ${res.status}`;
    let reason: string | undefined;
    try {
      const data = (await res.json()) as {
        detail?: string | Array<{ msg?: string }>;
        reason?: string;
      };
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      }
      if (typeof data.reason === "string") {
        reason = data.reason;
      }
    } catch {
      // Fall back to generic HTTP status message
    }
    throw new ApiError(message, res.status, reason);
  }

  return (await res.json()) as T;
}

// ---------------------------------------------------------------------------
// Phase 0 & 1: Health & Identity
// ---------------------------------------------------------------------------
export async function fetchApiHealth(): Promise<HealthStatus> {
  return apiRequest<HealthStatus>("/health", { method: "GET" });
}

export async function fetchMyProfile(token: string): Promise<ProfileMeResponse> {
  return apiRequest<ProfileMeResponse>("/profiles/me", {
    method: "GET",
    token,
  });
}

export async function updateMyProfile(
  token: string,
  payload: ProfileUpdatePayload
): Promise<Profile> {
  return apiRequest<Profile>("/profiles/me", {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function grantMyRole(
  token: string,
  role: "landlord" | "tenant"
): Promise<GrantRoleResponse> {
  return apiRequest<GrantRoleResponse>("/profiles/me/roles", {
    method: "POST",
    token,
    body: JSON.stringify({ role }),
  });
}

// ---------------------------------------------------------------------------
// Phase 2: Locations & Pakistani Property Hub
// ---------------------------------------------------------------------------
export async function fetchCities(): Promise<City[]> {
  return apiRequest<City[]>("/locations/cities", { method: "GET" });
}

export async function fetchAreasByCity(cityId: number): Promise<Area[]> {
  return apiRequest<Area[]>(`/locations/cities/${cityId}/areas`, {
    method: "GET",
  });
}

export async function fetchPublicProperties(
  filters: PropertySearchFilters = {}
): Promise<PropertyListResponse> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  });
  const qs = params.toString();
  return apiRequest<PropertyListResponse>(`/properties${qs ? `?${qs}` : ""}`, {
    method: "GET",
  });
}

export async function fetchPropertyById(id: string): Promise<PropertyDetail> {
  return apiRequest<PropertyDetail>(`/properties/${encodeURIComponent(id)}`, {
    method: "GET",
  });
}

export async function fetchMyProperties(token: string): Promise<PropertySummary[]> {
  return apiRequest<PropertySummary[]>("/properties/mine", {
    method: "GET",
    token,
  });
}

export async function createProperty(
  token: string,
  payload: PropertyPayload
): Promise<PropertyDetail> {
  return apiRequest<PropertyDetail>("/properties", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateProperty(
  token: string,
  id: string,
  payload: Partial<PropertyPayload>
): Promise<PropertyDetail> {
  return apiRequest<PropertyDetail>(`/properties/${encodeURIComponent(id)}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function delistProperty(
  token: string,
  id: string
): Promise<PropertySummary> {
  return apiRequest<PropertySummary>(`/properties/${encodeURIComponent(id)}`, {
    method: "DELETE",
    token,
  });
}

export async function savePropertyImage(
  token: string,
  propertyId: string,
  payload: PropertyImagePayload
): Promise<PropertyImage> {
  return apiRequest<PropertyImage>(
    `/properties/${encodeURIComponent(propertyId)}/images`,
    {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    }
  );
}

export async function deletePropertyImage(
  token: string,
  propertyId: string,
  imgId: string
): Promise<{ deleted: boolean; id: string }> {
  return apiRequest<{ deleted: boolean; id: string }>(
    `/properties/${encodeURIComponent(propertyId)}/images/${encodeURIComponent(imgId)}`,
    {
      method: "DELETE",
      token,
    }
  );
}

/**
 * Format a numeric PKR amount using Pakistani locale grouping (e.g., "PKR 115,000").
 */
export function formatPKR(amount: number): string {
  const safe = Number.isFinite(amount) ? Math.max(0, Math.round(amount)) : 0;
  return `PKR ${safe.toLocaleString("en-PK")}`;
}
