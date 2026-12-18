/**
 * Rentillect — Frontend API Client Helper (Phase 0, 1 & 2)
 *
 * Centralizes typed REST calls to the FastAPI backend (`NEXT_PUBLIC_API_URL`),
 * attaching Bearer JWT tokens and surfacing structured error details (including
 * suspended-account reasons and occupied-property conflicts).
 */

import type {
  AdminLawPayload,
  AdminLawProvision,
  AdminOverviewStats,
  AdminProperty,
  AdminUser,
  AdminVendor,
  AdminVendorPayload,
  ApplicationCreatePayload,
  ApplicationStatusUpdatePayload,
  Area,
  AttachmentTag,
  ChatMessage,
  ChatMessagesResponse,
  ChatRoom,
  ChatSearchResponse,
  City,
  CloudinaryUploadSignature,
  ComplianceStep,
  ClauseSearchResponse,
  Dispute,
  DisputeCreatePayload,
  EvidenceExportResponse,
  GrantRoleResponse,
  HandoverType,
  LandlordPendingActionsResponse,
  LeaseAIStateResponse,
  LeaseAuditResponse,
  LeaseCreatePayload,
  LeaseDetail,
  LeaseHandoversResponse,
  LeaseIngestResponse,
  LeasePaymentsResponse,
  LeaseQAMessage,
  LeaseQAResponse,
  LeaseRenewPayload,
  LeaseSummary,
  LeaseSummaryResponse,
  MaintenanceCategory,
  MaintenanceTicket,
  NoticeGeneratePayload,
  NoticeGenerateResponse,
  OtherDeductionItem,
  PaymentMethod,
  PaymentVerifyResponse,
  Profile,
  ProfileMeResponse,
  ProfileUpdatePayload,
  PropertyDetail,
  PropertyImage,
  PropertyImagePayload,
  PropertyListResponse,
  PropertyMapPin,
  PropertyPayload,
  PropertyReview,
  PropertyReviewPayload,
  PropertyReviewsResponse,
  PropertySearchFilters,
  PropertySummary,
  PropertyViewResponse,
  RentPayment,
  SecuritySettlement,
  SettlementPreview,
  SignedLeaseUploadResponse,
  TenancyApplication,
  TenantVerification,
  TicketDecisionPayload,
  UtilityHandover,
  VaultDocCategory,
  VaultDocument,
  Vendor,
  VerificationDocType,
  VerificationOverridePayload,
} from "@/types";
import {
  assertUploadPayloadSize,
  compressImageForUpload,
  prepareFilesForUpload,
  prepareSingleFileForUpload,
} from "@/lib/fileUpload";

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

export async function fetchPropertyMapPins(
  filters: Omit<PropertySearchFilters, "page" | "page_size"> = {}
): Promise<PropertyMapPin[]> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null) {
      const serialized = String(value);
      if (serialized !== "") {
        params.set(key, serialized);
      }
    }
  });
  const qs = params.toString();
  return apiRequest<PropertyMapPin[]>(
    `/properties/map-pins${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
    }
  );
}

export async function fetchPropertyById(
  id: string,
  token?: string
): Promise<PropertyDetail> {
  return apiRequest<PropertyDetail>(`/properties/${encodeURIComponent(id)}`, {
    method: "GET",
    token,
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

export async function signPropertyImageUpload(
  token: string,
  propertyId: string
): Promise<CloudinaryUploadSignature> {
  return apiRequest<CloudinaryUploadSignature>(
    `/properties/${encodeURIComponent(propertyId)}/images/sign`,
    {
      method: "POST",
      token,
    }
  );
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

export async function recordPropertyView(
  propertyId: string,
  token?: string
): Promise<PropertyViewResponse> {
  return apiRequest<PropertyViewResponse>(
    `/properties/${encodeURIComponent(propertyId)}/view`,
    {
      method: "POST",
      token,
    }
  );
}

export async function fetchPropertyReviews(
  propertyId: string
): Promise<PropertyReviewsResponse> {
  return apiRequest<PropertyReviewsResponse>(
    `/properties/${encodeURIComponent(propertyId)}/reviews`,
    {
      method: "GET",
    }
  );
}

export async function submitPropertyReview(
  token: string,
  propertyId: string,
  payload: PropertyReviewPayload
): Promise<PropertyReview> {
  return apiRequest<PropertyReview>(
    `/properties/${encodeURIComponent(propertyId)}/reviews`,
    {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    }
  );
}

export async function deletePropertyReview(
  token: string,
  propertyId: string,
  reviewId: string
): Promise<{ deleted: boolean; id: string }> {
  return apiRequest<{ deleted: boolean; id: string }>(
    `/properties/${encodeURIComponent(propertyId)}/reviews/${encodeURIComponent(reviewId)}`,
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

export async function fetchLandlordPendingActions(
  token: string
): Promise<LandlordPendingActionsResponse> {
  return apiRequest<LandlordPendingActionsResponse>(
    "/landlord/pending-actions",
    {
      method: "GET",
      token,
    }
  );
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
  const preparedFile = await prepareSingleFileForUpload(file);
  const form = new FormData();
  form.append("document_type", documentType);
  form.append("file", preparedFile);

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
  file: File,
  deferAi = true
): Promise<SignedLeaseUploadResponse> {
  assertUploadPayloadSize([file]);
  const form = new FormData();
  form.append("file", file);
  const qs = deferAi ? "?defer_ai=true" : "";
  return apiRequest<SignedLeaseUploadResponse>(
    `/leases/${encodeURIComponent(leaseId)}/upload-signed${qs}`,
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
    const preparedFile = await prepareSingleFileForUpload(options.file);
    const form = new FormData();
    form.append("is_completed", String(options.is_completed));
    form.append("file", preparedFile);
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
  const preparedFile = await prepareSingleFileForUpload(file);
  const form = new FormData();
  form.append("category", category);
  form.append("title", title);
  form.append("file", preparedFile);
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

// ---------------------------------------------------------------------------
// Phase 6: Rent Ledger, Handovers, Security Settlement & Maintenance (M7 & M8)
// ---------------------------------------------------------------------------
export async function fetchLeasePayments(
  token: string,
  leaseId: string
): Promise<LeasePaymentsResponse> {
  return apiRequest<LeasePaymentsResponse>(
    `/leases/${encodeURIComponent(leaseId)}/payments`,
    { method: "GET", token }
  );
}

export async function submitRentPaymentProof(
  token: string,
  paymentId: string,
  payload: {
    payment_method: PaymentMethod;
    transaction_ref?: string;
    notes?: string;
    file: File;
  }
): Promise<RentPayment> {
  const preparedFile = await prepareSingleFileForUpload(payload.file);
  const formData = new FormData();
  formData.append("payment_method", payload.payment_method);
  if (payload.transaction_ref) {
    formData.append("transaction_ref", payload.transaction_ref);
  }
  if (payload.notes) {
    formData.append("notes", payload.notes);
  }
  formData.append("file", preparedFile);

  return apiRequest<RentPayment>(
    `/payments/${encodeURIComponent(paymentId)}/submit-proof`,
    { method: "POST", token, body: formData }
  );
}

export async function verifyRentPayment(
  token: string,
  paymentId: string,
  payload: { action: "approve" | "reject"; notes?: string }
): Promise<PaymentVerifyResponse> {
  return apiRequest<PaymentVerifyResponse>(
    `/payments/${encodeURIComponent(paymentId)}/verify`,
    { method: "POST", token, body: JSON.stringify(payload) }
  );
}

export async function fetchLeaseHandovers(
  token: string,
  leaseId: string
): Promise<LeaseHandoversResponse> {
  return apiRequest<LeaseHandoversResponse>(
    `/leases/${encodeURIComponent(leaseId)}/handovers`,
    { method: "GET", token }
  );
}

export async function recordLeaseHandover(
  token: string,
  leaseId: string,
  payload: {
    handover_type: HandoverType;
    electricity_meter_reading?: number | null;
    gas_meter_reading?: number | null;
    pending_utility_dues?: number;
    property_condition_notes?: string;
    electricity_photo?: File | null;
    gas_photo?: File | null;
  }
): Promise<UtilityHandover> {
  const formData = new FormData();
  formData.append("handover_type", payload.handover_type);
  if (
    payload.electricity_meter_reading !== undefined &&
    payload.electricity_meter_reading !== null
  ) {
    formData.append(
      "electricity_meter_reading",
      String(payload.electricity_meter_reading)
    );
  }
  if (
    payload.gas_meter_reading !== undefined &&
    payload.gas_meter_reading !== null
  ) {
    formData.append("gas_meter_reading", String(payload.gas_meter_reading));
  }
  formData.append(
    "pending_utility_dues",
    String(payload.pending_utility_dues ?? 0)
  );
  if (payload.property_condition_notes) {
    formData.append("property_condition_notes", payload.property_condition_notes);
  }
  const [preparedElecPhoto, preparedGasPhoto] = await Promise.all([
    payload.electricity_photo
      ? compressImageForUpload(payload.electricity_photo)
      : Promise.resolve(null),
    payload.gas_photo
      ? compressImageForUpload(payload.gas_photo)
      : Promise.resolve(null),
  ]);
  assertUploadPayloadSize([preparedElecPhoto, preparedGasPhoto]);

  if (preparedElecPhoto) {
    formData.append("electricity_photo", preparedElecPhoto);
  }
  if (preparedGasPhoto) {
    formData.append("gas_photo", preparedGasPhoto);
  }

  return apiRequest<UtilityHandover>(
    `/leases/${encodeURIComponent(leaseId)}/handovers`,
    { method: "POST", token, body: formData }
  );
}

export async function confirmLeaseHandover(
  token: string,
  handoverId: string
): Promise<UtilityHandover> {
  return apiRequest<UtilityHandover>(
    `/handovers/${encodeURIComponent(handoverId)}/confirm`,
    { method: "PATCH", token }
  );
}

export async function renewLeaseAgreement(
  token: string,
  leaseId: string,
  payload: LeaseRenewPayload
): Promise<LeaseDetail> {
  return apiRequest<LeaseDetail>(
    `/leases/${encodeURIComponent(leaseId)}/renew`,
    { method: "POST", token, body: JSON.stringify(payload) }
  );
}

export async function fetchSecuritySettlement(
  token: string,
  leaseId: string
): Promise<SettlementPreview> {
  return apiRequest<SettlementPreview>(
    `/leases/${encodeURIComponent(leaseId)}/settlement`,
    { method: "GET", token }
  );
}

export async function proposeSecuritySettlement(
  token: string,
  leaseId: string,
  payload: {
    other_deductions: OtherDeductionItem[];
    status: "draft" | "proposed";
  }
): Promise<SecuritySettlement> {
  return apiRequest<SecuritySettlement>(
    `/leases/${encodeURIComponent(leaseId)}/settlement`,
    { method: "POST", token, body: JSON.stringify(payload) }
  );
}

export async function respondSecuritySettlement(
  token: string,
  settlementId: string,
  payload: { action: "accept" | "escalate" | "settle"; reason?: string }
): Promise<SecuritySettlement> {
  return apiRequest<SecuritySettlement>(
    `/settlements/${encodeURIComponent(settlementId)}/respond`,
    { method: "PATCH", token, body: JSON.stringify(payload) }
  );
}

export async function fetchLeaseTickets(
  token: string,
  leaseId: string
): Promise<MaintenanceTicket[]> {
  return apiRequest<MaintenanceTicket[]>(
    `/leases/${encodeURIComponent(leaseId)}/tickets`,
    { method: "GET", token }
  );
}

export async function createLeaseTicket(
  token: string,
  leaseId: string,
  payload: { description: string; photos?: File[] }
): Promise<MaintenanceTicket> {
  const preparedPhotos = await prepareFilesForUpload(payload.photos ?? []);
  const formData = new FormData();
  formData.append("description", payload.description);
  for (const photo of preparedPhotos) {
    formData.append("photos", photo);
  }
  return apiRequest<MaintenanceTicket>(
    `/leases/${encodeURIComponent(leaseId)}/tickets`,
    { method: "POST", token, body: formData }
  );
}

export async function fetchLeaseCityVendors(
  token: string,
  leaseId: string,
  specialty?: MaintenanceCategory
): Promise<Vendor[]> {
  const qs = specialty ? `?specialty=${encodeURIComponent(specialty)}` : "";
  return apiRequest<Vendor[]>(
    `/leases/${encodeURIComponent(leaseId)}/vendors${qs}`,
    { method: "GET", token }
  );
}

export async function decideMaintenanceTicket(
  token: string,
  ticketId: string,
  payload: TicketDecisionPayload
): Promise<MaintenanceTicket> {
  return apiRequest<MaintenanceTicket>(
    `/tickets/${encodeURIComponent(ticketId)}/decision`,
    { method: "PATCH", token, body: JSON.stringify(payload) }
  );
}

// ---------------------------------------------------------------------------
// Phase 7: Context-Aware Chat, Evidence Export, Disputes & Admin (M9 + Admin)
// ---------------------------------------------------------------------------
export async function fetchChatRooms(token: string): Promise<ChatRoom[]> {
  return apiRequest<ChatRoom[]>("/chat/rooms", { method: "GET", token });
}

export async function createOrGetChatRoom(
  token: string,
  payload: {
    property_id: string;
    landlord_id?: string | null;
    tenant_id?: string | null;
    lease_id?: string | null;
  }
): Promise<ChatRoom> {
  return apiRequest<ChatRoom>("/chat/rooms", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function fetchChatMessages(
  token: string,
  roomId: string,
  limit = 100
): Promise<ChatMessagesResponse> {
  return apiRequest<ChatMessagesResponse>(
    `/chat/rooms/${encodeURIComponent(roomId)}/messages?limit=${limit}`,
    { method: "GET", token }
  );
}

export async function sendChatMessage(
  token: string,
  roomId: string,
  payload: {
    content?: string;
    attachment_tag?: AttachmentTag;
    file?: File | null;
  }
): Promise<ChatMessage> {
  if (payload.file) {
    const preparedFile = await prepareSingleFileForUpload(payload.file);
    const formData = new FormData();
    if (payload.content) {
      formData.append("content", payload.content);
    }
    if (payload.attachment_tag) {
      formData.append("attachment_tag", payload.attachment_tag);
    }
    formData.append("file", preparedFile);
    return apiRequest<ChatMessage>(
      `/chat/rooms/${encodeURIComponent(roomId)}/messages`,
      { method: "POST", token, body: formData }
    );
  }
  return apiRequest<ChatMessage>(
    `/chat/rooms/${encodeURIComponent(roomId)}/messages`,
    {
      method: "POST",
      token,
      body: JSON.stringify({ content: payload.content ?? "" }),
    }
  );
}

export async function searchChatMessages(
  token: string,
  roomId: string,
  query: string
): Promise<ChatSearchResponse> {
  return apiRequest<ChatSearchResponse>(
    `/chat/rooms/${encodeURIComponent(roomId)}/search?q=${encodeURIComponent(query)}`,
    { method: "GET", token }
  );
}

export async function exportChatEvidencePdf(
  token: string,
  roomId: string
): Promise<EvidenceExportResponse> {
  return apiRequest<EvidenceExportResponse>(
    `/chat/rooms/${encodeURIComponent(roomId)}/export-evidence`,
    { method: "POST", token }
  );
}

export async function createDispute(
  token: string,
  payload: DisputeCreatePayload
): Promise<Dispute> {
  return apiRequest<Dispute>("/disputes", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function fetchMyDisputes(token: string): Promise<Dispute[]> {
  return apiRequest<Dispute[]>("/disputes/mine", { method: "GET", token });
}

export async function fetchAdminOverview(
  token: string
): Promise<AdminOverviewStats> {
  return apiRequest<AdminOverviewStats>("/admin/overview", {
    method: "GET",
    token,
  });
}

export async function fetchAdminDisputes(
  token: string,
  statusFilter?: string
): Promise<Dispute[]> {
  const qs =
    statusFilter && statusFilter !== "all"
      ? `?status=${encodeURIComponent(statusFilter)}`
      : "";
  return apiRequest<Dispute[]>(`/admin/disputes${qs}`, {
    method: "GET",
    token,
  });
}

export async function updateAdminDispute(
  token: string,
  disputeId: string,
  payload: {
    status: "under_mediation" | "resolved" | "dismissed";
    resolution_notes?: string;
  }
): Promise<Dispute> {
  return apiRequest<Dispute>(
    `/admin/disputes/${encodeURIComponent(disputeId)}`,
    { method: "PATCH", token, body: JSON.stringify(payload) }
  );
}

export async function fetchAdminUsers(
  token: string,
  params?: { search?: string; account_status?: string; signal?: AbortSignal }
): Promise<AdminUser[]> {
  const sp = new URLSearchParams();
  if (params?.search) sp.set("search", params.search);
  if (params?.account_status && params.account_status !== "all") {
    sp.set("account_status", params.account_status);
  }
  const qs = sp.toString();
  return apiRequest<AdminUser[]>(`/admin/users${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
    signal: params?.signal,
  });
}

export async function updateAdminUserStatus(
  token: string,
  userId: string,
  payload: {
    account_status: "active" | "suspended";
    suspension_reason?: string;
  }
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    `/admin/users/${encodeURIComponent(userId)}/status`,
    { method: "PATCH", token, body: JSON.stringify(payload) }
  );
}

export async function fetchAdminProperties(
  token: string,
  params?: { status?: string; search?: string; signal?: AbortSignal }
): Promise<AdminProperty[]> {
  const sp = new URLSearchParams();
  if (params?.status && params.status !== "all") sp.set("status", params.status);
  if (params?.search) sp.set("search", params.search);
  const qs = sp.toString();
  return apiRequest<AdminProperty[]>(
    `/admin/properties${qs ? `?${qs}` : ""}`,
    { method: "GET", token, signal: params?.signal }
  );
}

export async function delistAdminProperty(
  token: string,
  propertyId: string,
  reason?: string
): Promise<AdminProperty> {
  return apiRequest<AdminProperty>(
    `/admin/properties/${encodeURIComponent(propertyId)}/delist`,
    { method: "PATCH", token, body: JSON.stringify({ reason }) }
  );
}

export async function fetchAdminVendors(
  token: string,
  params?: { city_id?: number; specialty?: string }
): Promise<AdminVendor[]> {
  const sp = new URLSearchParams();
  if (params?.city_id) sp.set("city_id", String(params.city_id));
  if (params?.specialty && params.specialty !== "all") {
    sp.set("specialty", params.specialty);
  }
  const qs = sp.toString();
  return apiRequest<AdminVendor[]>(`/admin/vendors${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
  });
}

export async function createAdminVendor(
  token: string,
  payload: AdminVendorPayload
): Promise<AdminVendor> {
  return apiRequest<AdminVendor>("/admin/vendors", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateAdminVendor(
  token: string,
  vendorId: string,
  payload: Partial<AdminVendorPayload>
): Promise<AdminVendor> {
  return apiRequest<AdminVendor>(
    `/admin/vendors/${encodeURIComponent(vendorId)}`,
    { method: "PATCH", token, body: JSON.stringify(payload) }
  );
}

export async function deleteAdminVendor(
  token: string,
  vendorId: string
): Promise<{ deleted: boolean; id: string }> {
  return apiRequest<{ deleted: boolean; id: string }>(
    `/admin/vendors/${encodeURIComponent(vendorId)}`,
    { method: "DELETE", token }
  );
}

export async function fetchAdminLaws(
  token: string,
  params?: { jurisdiction?: string; category?: string; search?: string }
): Promise<AdminLawProvision[]> {
  const sp = new URLSearchParams();
  if (params?.jurisdiction && params.jurisdiction !== "all") {
    sp.set("jurisdiction", params.jurisdiction);
  }
  if (params?.category && params.category !== "all") {
    sp.set("category", params.category);
  }
  if (params?.search) sp.set("search", params.search);
  const qs = sp.toString();
  return apiRequest<AdminLawProvision[]>(`/admin/laws${qs ? `?${qs}` : ""}`, {
    method: "GET",
    token,
  });
}

export async function createAdminLaw(
  token: string,
  payload: AdminLawPayload
): Promise<AdminLawProvision> {
  return apiRequest<AdminLawProvision>("/admin/laws", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function updateAdminLaw(
  token: string,
  lawId: number,
  payload: Partial<AdminLawPayload>
): Promise<AdminLawProvision> {
  return apiRequest<AdminLawProvision>(`/admin/laws/${lawId}`, {
    method: "PATCH",
    token,
    body: JSON.stringify(payload),
  });
}

export async function deleteAdminLaw(
  token: string,
  lawId: number
): Promise<{ deleted: boolean; id: number }> {
  return apiRequest<{ deleted: boolean; id: number }>(`/admin/laws/${lawId}`, {
    method: "DELETE",
    token,
  });
}

/**
 * Format a numeric PKR amount using Pakistani locale grouping (e.g., "PKR 115,000").
 */
export function formatPKR(amount: number): string {
  const safe = Number.isFinite(amount) ? Math.max(0, Math.round(amount)) : 0;
  return `PKR ${safe.toLocaleString("en-PK")}`;
}
