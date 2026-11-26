/**
 * Rentillect — Frontend API Client Helper (Phase 0, 1 & 2)
 *
 * Centralizes typed REST calls to the FastAPI backend (`NEXT_PUBLIC_API_URL`),
 * attaching Bearer JWT tokens and surfacing structured error details (including
 * suspended-account reasons and occupied-property conflicts).
 */

import type {
  ApplicationCreatePayload,
  ApplicationStatusUpdatePayload,
  Area,
  City,
  ComplianceStep,
  ClauseSearchResponse,
  GrantRoleResponse,
  LeaseAIStateResponse,
  LeaseAuditResponse,
  LeaseCreatePayload,
  LeaseDetail,
  LeaseIngestResponse,
  LeaseQAMessage,
  LeaseQAResponse,
  LeaseSummary,
  LeaseSummaryResponse,
  NoticeGeneratePayload,
  NoticeGenerateResponse,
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
  SignedLeaseUploadResponse,
  TenancyApplication,
  TenantVerification,
  VaultDocCategory,
  VaultDocument,
  VerificationDocType,
  VerificationOverridePayload,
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
  qualityIssues?: string[];
  blurScore?: number;
  glareScore?: number;

  constructor(
    message: string,
    status: number,
    reason?: string,
    qualityMeta?: {
      qualityIssues?: string[];
      blurScore?: number;
      glareScore?: number;
    }
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.reason = reason;
    this.qualityIssues = qualityMeta?.qualityIssues;
    this.blurScore = qualityMeta?.blurScore;
    this.glareScore = qualityMeta?.glareScore;
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  mergedHeaders.set("Accept", "application/json");
  const isFormData =
    typeof FormData !== "undefined" && rest.body instanceof FormData;
  if (rest.body && !isFormData && !mergedHeaders.has("Content-Type")) {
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
    let qualityMeta:
      | { qualityIssues?: string[]; blurScore?: number; glareScore?: number }
      | undefined;
    try {
      const data = (await res.json()) as {
        detail?:
          | string
          | Array<{ msg?: string }>
          | {
              message?: string;
              quality_issues?: string[];
              blur_score?: number;
              glare_score?: number;
            };
        reason?: string;
      };
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      } else if (
        data.detail &&
        typeof data.detail === "object" &&
        !Array.isArray(data.detail)
      ) {
        if (typeof data.detail.message === "string") {
          message = data.detail.message;
        } else if (
          Array.isArray(data.detail.quality_issues) &&
          data.detail.quality_issues[0]
        ) {
          message = data.detail.quality_issues[0];
        }
        qualityMeta = {
          qualityIssues: Array.isArray(data.detail.quality_issues)
            ? data.detail.quality_issues
            : undefined,
          blurScore:
            typeof data.detail.blur_score === "number"
              ? data.detail.blur_score
              : undefined,
          glareScore:
            typeof data.detail.glare_score === "number"
              ? data.detail.glare_score
              : undefined,
        };
      }
      if (typeof data.reason === "string") {
        reason = data.reason;
      }
    } catch {
      // Fall back to generic HTTP status message
    }
    throw new ApiError(message, res.status, reason, qualityMeta);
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

// ---------------------------------------------------------------------------
// Phase 3: Applicant Screening & AI CNIC Verification (Modules 3 & 4)
// ---------------------------------------------------------------------------
export async function submitApplication(
  token: string,
  payload: ApplicationCreatePayload
): Promise<TenancyApplication> {
  return apiRequest<TenancyApplication>("/applications", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function fetchMyApplications(
  token: string
): Promise<TenancyApplication[]> {
  return apiRequest<TenancyApplication[]>("/applications/mine", {
    method: "GET",
    token,
  });
}

export async function fetchLandlordApplications(
  token: string,
  propertyId?: string
): Promise<TenancyApplication[]> {
  const qs = propertyId
    ? `?property_id=${encodeURIComponent(propertyId)}`
    : "";
  return apiRequest<TenancyApplication[]>(`/landlord/applications${qs}`, {
    method: "GET",
    token,
  });
}

export async function updateApplicationStatus(
  token: string,
  applicationId: string,
  payload: ApplicationStatusUpdatePayload
): Promise<TenancyApplication> {
  return apiRequest<TenancyApplication>(
    `/applications/${encodeURIComponent(applicationId)}/status`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    }
  );
}

export async function uploadVerificationDocument(
  token: string,
  applicationId: string,
  documentType: VerificationDocType,
  file: File
): Promise<TenantVerification> {
  const form = new FormData();
  form.append("document_type", documentType);
  form.append("file", file);

  return apiRequest<TenantVerification>(
    `/applications/${encodeURIComponent(applicationId)}/verifications`,
    {
      method: "POST",
      token,
      body: form,
    }
  );
}

export async function fetchApplicationVerifications(
  token: string,
  applicationId: string
): Promise<TenantVerification[]> {
  return apiRequest<TenantVerification[]>(
    `/applications/${encodeURIComponent(applicationId)}/verifications`,
    {
      method: "GET",
      token,
    }
  );
}

export async function overrideVerification(
  token: string,
  verificationId: string,
  payload: VerificationOverridePayload
): Promise<TenantVerification> {
  return apiRequest<TenantVerification>(
    `/verifications/${encodeURIComponent(verificationId)}/override`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify(payload),
    }
  );
}

// ---------------------------------------------------------------------------
// Phase 4: Flexible-Term Lease & Dynamic Compliance Vault (Module 5)
// ---------------------------------------------------------------------------
export async function createLease(
  token: string,
  payload: LeaseCreatePayload
): Promise<LeaseDetail> {
  return apiRequest<LeaseDetail>("/leases", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function fetchLeases(
  token: string,
  role?: "landlord" | "tenant"
): Promise<LeaseSummary[]> {
  const qs = role ? `?role=${encodeURIComponent(role)}` : "";
  return apiRequest<LeaseSummary[]>(`/leases${qs}`, {
    method: "GET",
    token,
  });
}

export async function fetchLeaseDetail(
  token: string,
  leaseId: string
): Promise<LeaseDetail> {
  return apiRequest<LeaseDetail>(`/leases/${encodeURIComponent(leaseId)}`, {
    method: "GET",
    token,
  });
}

export async function uploadSignedLease(
  token: string,
  leaseId: string,
  file: File
): Promise<SignedLeaseUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<SignedLeaseUploadResponse>(
    `/leases/${encodeURIComponent(leaseId)}/upload-signed`,
    {
      method: "POST",
      token,
      body: form,
    }
  );
}

export async function generateLeaseNotice(
  token: string,
  leaseId: string,
  payload: NoticeGeneratePayload
): Promise<NoticeGenerateResponse> {
  return apiRequest<NoticeGenerateResponse>(
    `/leases/${encodeURIComponent(leaseId)}/notices`,
    {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    }
  );
}

export async function updateComplianceStep(
  token: string,
  stepId: string,
  options: { is_completed: boolean; file?: File | null; proof_document_id?: string | null }
): Promise<ComplianceStep> {
  if (options.file) {
    const form = new FormData();
    form.append("is_completed", String(options.is_completed));
    form.append("file", options.file);
    return apiRequest<ComplianceStep>(
      `/compliance/${encodeURIComponent(stepId)}`,
      {
        method: "PATCH",
        token,
        body: form,
      }
    );
  }
  return apiRequest<ComplianceStep>(
    `/compliance/${encodeURIComponent(stepId)}`,
    {
      method: "PATCH",
      token,
      body: JSON.stringify({
        is_completed: options.is_completed,
        proof_document_id: options.proof_document_id ?? null,
      }),
    }
  );
}

export async function fetchLeaseVault(
  token: string,
  leaseId: string
): Promise<VaultDocument[]> {
  return apiRequest<VaultDocument[]>(
    `/leases/${encodeURIComponent(leaseId)}/vault`,
    {
      method: "GET",
      token,
    }
  );
}

export async function uploadLeaseVaultDocument(
  token: string,
  leaseId: string,
  category: VaultDocCategory,
  title: string,
  file: File
): Promise<VaultDocument> {
  const form = new FormData();
  form.append("category", category);
  form.append("title", title);
  form.append("file", file);
  return apiRequest<VaultDocument>(
    `/leases/${encodeURIComponent(leaseId)}/vault`,
    {
      method: "POST",
      token,
      body: form,
    }
  );
}

export async function deleteLeaseVaultDocument(
  token: string,
  leaseId: string,
  docId: string
): Promise<{ deleted: boolean; id: string }> {
  return apiRequest<{ deleted: boolean; id: string }>(
    `/leases/${encodeURIComponent(leaseId)}/vault/${encodeURIComponent(docId)}`,
    {
      method: "DELETE",
      token,
    }
  );
}

// ---------------------------------------------------------------------------
// Phase 5C: Smart Lease AI Workbench (Module 6)
// ---------------------------------------------------------------------------
export async function fetchLeaseAIState(
  token: string,
  leaseId: string
): Promise<LeaseAIStateResponse> {
  return apiRequest<LeaseAIStateResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/state`,
    {
      method: "GET",
      token,
    }
  );
}

export async function ingestLeaseAI(
  token: string,
  leaseId: string
): Promise<LeaseIngestResponse> {
  return apiRequest<LeaseIngestResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/ingest`,
    {
      method: "POST",
      token,
    }
  );
}

export async function fetchLeaseAISummary(
  token: string,
  leaseId: string,
  refresh = false
): Promise<LeaseSummaryResponse> {
  const qs = refresh ? "?refresh=true" : "";
  return apiRequest<LeaseSummaryResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/summary${qs}`,
    {
      method: "GET",
      token,
    }
  );
}

export async function searchLeaseAIClauses(
  token: string,
  leaseId: string,
  query: string,
  topK = 5
): Promise<ClauseSearchResponse> {
  return apiRequest<ClauseSearchResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/search-clauses`,
    {
      method: "POST",
      token,
      body: JSON.stringify({ query, top_k: topK }),
    }
  );
}

export async function fetchLeaseAIQAHistory(
  token: string,
  leaseId: string
): Promise<LeaseQAMessage[]> {
  return apiRequest<LeaseQAMessage[]>(
    `/leases/${encodeURIComponent(leaseId)}/ai/qa`,
    {
      method: "GET",
      token,
    }
  );
}

export async function askLeaseAIQuestion(
  token: string,
  leaseId: string,
  question: string
): Promise<LeaseQAResponse> {
  return apiRequest<LeaseQAResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/qa`,
    {
      method: "POST",
      token,
      body: JSON.stringify({ question }),
    }
  );
}

export async function runLeaseAIAudit(
  token: string,
  leaseId: string,
  refresh = false
): Promise<LeaseAuditResponse> {
  const qs = refresh ? "?refresh=true" : "";
  return apiRequest<LeaseAuditResponse>(
    `/leases/${encodeURIComponent(leaseId)}/ai/audit${qs}`,
    {
      method: "POST",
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
