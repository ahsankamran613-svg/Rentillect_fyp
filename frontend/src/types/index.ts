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

// ---------------------------------------------------------------------------
// Phase 3: Applicant Screening & AI CNIC Verification (Modules 3 & 4)
// ---------------------------------------------------------------------------
export type OccupancyType = "family" | "bachelors" | "students" | "individual";
export type IncomeSource =
  | "salaried"
  | "business"
  | "freelancer"
  | "student_sponsored";
export type ApplicationStatus =
  | "submitted"
  | "verifying_docs"
  | "shortlisted"
  | "accepted"
  | "rejected"
  | "withdrawn";
export type VerificationDocType = "cnic_front" | "cnic_back" | "income_proof";
export type VerificationStatus = "pending" | "verified" | "flagged" | "rejected";
export type MatchTier = "Strong Match" | "Good Match" | "Review Recommended";

export interface Guarantor {
  name: string;
  cnic: string;
  phone: string;
  relation: string;
}

export interface ScoreBreakdown {
  affordability?: number;
  affordability_ratio?: number | null;
  affordability_context?: string;
  verification?: number;
  verification_label?: string;
  refs_proof?: number;
  occupancy_fit?: number;
  occupancy_note?: string | null;
  match_tier?: MatchTier;
  advisory_notes?: string[];
}

export interface ApplicationPropertySummary {
  id: string;
  title: string;
  property_type: PropertyType | string;
  rent_amount: number;
  city_name: string | null;
  area_name: string | null;
  jurisdiction: LegalJurisdiction | string;
  occupancy_preference: OccupancyPreference | string;
  cover_image_url: string | null;
}

export interface ApplicantProfileSummary {
  id: string;
  full_name: string;
  father_or_husband_name: string | null;
  phone: string | null;
  cnic: string | null;
  permanent_address: string | null;
}

export interface CrossRefScores {
  name_ratio?: number | null;
  cnic_exact?: number | null;
  father_name_ratio?: number | null;
  overall?: number | null;
  reason?: string | null;
}

export interface VerificationSummary {
  id: string;
  document_type: VerificationDocType;
  status: VerificationStatus;
  quality_passed: boolean;
  is_cnic_expired: boolean;
  extraction_confidence: number | null;
  cross_ref_scores: CrossRefScores;
  review_notes: string | null;
  updated_at: string | null;
}

export interface TenantVerification extends VerificationSummary {
  application_id: string;
  tenant_id: string;
  storage_path: string;
  blur_score: number | null;
  glare_score: number | null;
  quality_issues: string[];
  ocr_engine: string | null;
  extracted_data: Record<string, string | number | null | undefined>;
  reviewed_by: string | null;
  signed_url: string | null;
  application_match_score: number | null;
  application_status: ApplicationStatus | null;
  created_at: string | null;
}

export interface TenancyApplication {
  id: string;
  property_id: string;
  applicant_id: string;
  status: ApplicationStatus;

  occupancy_type: OccupancyType;
  household_size: number;
  income_source: IncomeSource;
  occupation: string | null;
  employer_or_institution: string | null;
  monthly_income: number;
  move_in_date: string;
  intended_months: number;

  guarantors: Guarantor[];
  additional_notes: string | null;

  match_score: number | null;
  score_breakdown: ScoreBreakdown;
  review_notes: string | null;

  property: ApplicationPropertySummary | null;
  applicant: ApplicantProfileSummary | null;
  verifications: VerificationSummary[];

  created_at: string | null;
  updated_at: string | null;
}

export interface ApplicationCreatePayload {
  property_id: string;
  occupancy_type: OccupancyType;
  household_size: number;
  income_source: IncomeSource;
  occupation?: string | null;
  employer_or_institution?: string | null;
  monthly_income: number;
  move_in_date: string;
  intended_months: number;
  guarantors: Guarantor[];
  additional_notes?: string | null;
}

export interface ApplicationStatusUpdatePayload {
  status: "shortlisted" | "accepted" | "rejected" | "withdrawn";
  review_notes?: string | null;
}

export interface VerificationOverridePayload {
  status: "verified" | "rejected";
  review_notes?: string | null;
}

// ---------------------------------------------------------------------------
// Phase 4: Flexible-Term Lease & Dynamic Compliance Vault (Module 5)
// ---------------------------------------------------------------------------
export type LeaseStatus =
  | "draft"
  | "pending_signatures"
  | "active"
  | "renewed"
  | "expired"
  | "terminated";

export type VaultDocCategory =
  | "kiraya_nama_draft"
  | "signed_estamp_lease"
  | "police_verification_receipt"
  | "notice_to_vacate"
  | "renewal_notice"
  | "security_settlement_statement"
  | "rent_receipt"
  | "utility_handover_photo"
  | "cnic_copy"
  | "other";

export type NoticeType =
  | "police_registration_sheet"
  | "notice_to_vacate"
  | "renewal_offer";

export interface LeasePartySummary {
  id: string;
  full_name: string;
  father_or_husband_name: string | null;
  phone: string | null;
  cnic: string | null;
  permanent_address: string | null;
  bank_name: string | null;
  iban: string | null;
}

export interface LeasePropertySummary {
  id: string;
  title: string;
  property_type: PropertyType | string;
  status: PropertyStatus | string;
  city_name: string | null;
  area_name: string | null;
  street_address: string | null;
  area_size: number | null;
  area_unit: AreaUnit | string | null;
  electricity_meter: MeterType | string | null;
  gas_meter: MeterType | string | null;
  society_maintenance_fee: number;
  cover_image_url: string | null;
}

export interface ComplianceProofSummary {
  id: string;
  title: string;
  category: string;
  signed_url: string | null;
}

export interface ComplianceStep {
  id: string;
  lease_id: string;
  step_key: string;
  title: string;
  legal_reference: string | null;
  deadline_days: number | null;
  due_date: string | null;
  is_mandatory: boolean;
  is_completed: boolean;
  completed_by: string | null;
  completed_at: string | null;
  proof_document_id: string | null;
  proof_document: ComplianceProofSummary | null;
}

export interface VaultDocument {
  id: string;
  lease_id: string;
  uploaded_by: string;
  category: VaultDocCategory;
  title: string;
  storage_path: string;
  metadata: Record<string, unknown>;
  signed_url: string | null;
  created_at: string | null;
}

export interface LeaseSummary {
  id: string;
  property_id: string;
  application_id: string | null;
  landlord_id: string;
  tenant_id: string;
  parent_lease_id: string | null;
  jurisdiction: LegalJurisdiction;
  status: LeaseStatus;

  start_date: string;
  end_date: string;
  duration_months: number;
  monthly_rent: number;
  security_deposit: number;
  advance_rent: number;
  annual_increment_pct: number;
  payment_due_day: number;
  notice_period_days: number;

  draft_pdf_path: string | null;
  signed_pdf_path: string | null;
  signed_at: string | null;

  property: LeasePropertySummary | null;
  landlord: LeasePartySummary | null;
  tenant: LeasePartySummary | null;

  compliance_total: number;
  compliance_completed: number;
  requires_sub_registrar: boolean;
  payments_count: number;

  created_at: string | null;
  updated_at: string | null;
}

export interface LeaseDetail extends LeaseSummary {
  draft_pdf_url: string | null;
  signed_pdf_url: string | null;
  guarantors: Guarantor[];
  compliance_checklist: ComplianceStep[];
  vault_documents: VaultDocument[];
  chat_room_id: string | null;
  terminated_by: string | null;
  termination_reason: string | null;
}

export interface LeaseCreatePayload {
  application_id: string;
  duration_months?: number;
  start_date?: string;
  monthly_rent?: number;
  security_deposit?: number;
  advance_rent?: number;
  annual_increment_pct?: number;
  payment_due_day?: number;
  notice_period_days?: number;
}

export interface SignedLeaseUploadResponse {
  lease: LeaseDetail;
  rent_payments_generated: number;
  ai_ingestion_queued: boolean;
}

export interface NoticeGeneratePayload {
  notice_type: NoticeType;
  effective_date?: string | null;
  reason?: string | null;
  renewal_months?: number | null;
  proposed_increment_pct?: number | null;
  custom_notes?: string | null;
}

export interface NoticeGenerateResponse {
  document: VaultDocument;
  chat_message_id: string | null;
}

// ---------------------------------------------------------------------------
// Phase 5C: Smart Lease AI Workbench (Module 6)
// ---------------------------------------------------------------------------
export type AuditFindingStatus = "compliant" | "warning" | "violation";
export type OverallAuditStatus = "compliant" | "needs_review" | "high_risk";

export interface LeaseClause {
  id: string | null;
  clause_index: number;
  clause_heading: string | null;
  page_number: number | null;
  anonymized_text: string;
  similarity?: number | null;
}

export interface LeaseIngestResponse {
  lease_id: string;
  pages_processed: number;
  ocr_pages_count: number;
  clauses_stored: number;
  total_pii_redactions: number;
  redaction_breakdown: Record<string, number>;
}

export interface ThreePillarSummary {
  financials: string[];
  tenure_and_exit: string[];
  restrictions_and_repairs: string[];
  jurisdiction_note: string;
}

export interface LeaseSummaryResponse {
  lease_id: string;
  jurisdiction_applied: LegalJurisdiction | string;
  model_used: string;
  cached: boolean;
  summary: ThreePillarSummary;
}

export interface ClauseSearchResponse {
  lease_id: string;
  query: string;
  matches: LeaseClause[];
}

export interface QACitation {
  source_type: "lease_clause" | "statute";
  clause_index?: number | null;
  statute_name?: string | null;
  section_number?: string | null;
  excerpt?: string | null;
}

export interface LeaseQAMessage {
  id: string;
  lease_id: string;
  user_id: string;
  role: "user" | "assistant";
  content: string;
  citations: QACitation[];
  created_at: string | null;
}

export interface LeaseQAResponse {
  lease_id: string;
  jurisdiction_applied: LegalJurisdiction | string;
  model_used: string;
  answer: string;
  is_off_topic: boolean;
  citations: QACitation[];
  user_message_id: string | null;
  assistant_message_id: string | null;
}

export interface AuditFinding {
  clause_ref: string;
  clause_excerpt: string;
  statute_name: string;
  section_number: string;
  status: AuditFindingStatus;
  explanation: string;
  recommendation: string;
}

export interface LeaseComplianceAudit {
  health_score: number;
  overall_status: OverallAuditStatus;
  executive_summary: string;
  findings: AuditFinding[];
}

export interface LeaseAuditResponse {
  lease_id: string;
  jurisdiction_applied: LegalJurisdiction | string;
  model_used: string;
  cached: boolean;
  audit: LeaseComplianceAudit;
  retrieved_statutes_count: number;
}

export interface LeaseAIStateResponse {
  lease_id: string;
  jurisdiction: LegalJurisdiction | string;
  has_source_pdf: boolean;
  source_pdf_kind: "signed" | "draft" | null;
  ingested: boolean;
  clauses_count: number;
  clauses: LeaseClause[];
  cached_summary: LeaseSummaryResponse | null;
  cached_audit: LeaseAuditResponse | null;
  qa_history: LeaseQAMessage[];
}
