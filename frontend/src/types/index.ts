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
export type FurnishingStatus = "unfurnished" | "semi_furnished" | "furnished";
export type GovtHiringMode = "not_eligible" | "accepted" | "only";
export type OccupancyPreference =
  | "any"
  | "family_only"
  | "bachelors_only"
  | "female_only";
export type ElectricityMeterType = "separate" | "shared" | "none";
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
  furnishing_status?: FurnishingStatus;
  govt_hiring_mode?: GovtHiringMode;
  govt_hiring_bps_min?: number | null;
  govt_hiring_bps_max?: number | null;
  govt_hiring_notes?: string | null;
  occupancy_preference: OccupancyPreference;
  electricity_meter: ElectricityMeterType;
  gas_meter: MeterType;
  amenities: string[];
  available_from: string | null;

  view_count?: number;
  review_count?: number;
  average_rating?: number | null;

  cover_image_url: string | null;
  images_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface PropertyDetail extends PropertySummary {
  images: PropertyImage[];
  owner: PropertyOwnerSummary | null;
  area_total_views?: number;
}

export interface PropertyViewResponse {
  property_id: string;
  view_count: number;
}

export interface PropertyReview {
  id: string;
  property_id: string;
  reviewer_id: string;
  reviewer_name: string;
  rating: number;
  title: string | null;
  comment: string;
  condition_match: boolean;
  visited_at: string | null;
  is_verified: boolean;
  verification_basis: "lease" | "application" | "chat" | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface PropertyReviewsResponse {
  property_id: string;
  reviews: PropertyReview[];
  average_rating: number | null;
  review_count: number;
  verified_count: number;
  condition_match_pct: number | null;
}

export interface PropertyReviewPayload {
  rating: number;
  title?: string | null;
  comment: string;
  condition_match?: boolean;
  visited_at?: string | null;
}

export interface PropertyMapPin {
  id: string;
  latitude: number;
  longitude: number;
  rent_amount: number;
}

export interface PropertyListResponse {
  items: PropertySummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PropertySearchFilters {
  search?: string;
  city_id?: number;
  area_id?: number;
  jurisdiction?: LegalJurisdiction;
  property_type?: PropertyType;
  occupancy_preference?: OccupancyPreference;
  electricity_meter?: ElectricityMeterType;
  min_rent?: number;
  max_rent?: number;
  bedrooms?: number;
  is_furnished?: boolean;
  furnishing_status?: FurnishingStatus;
  govt_hiring_eligible?: boolean;
  govt_hiring_mode?: GovtHiringMode;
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
  furnishing_status?: FurnishingStatus;
  govt_hiring_mode?: GovtHiringMode;
  govt_hiring_bps_min?: number | null;
  govt_hiring_bps_max?: number | null;
  govt_hiring_notes?: string | null;
  occupancy_preference: OccupancyPreference;
  electricity_meter: ElectricityMeterType;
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

export interface CloudinaryUploadSignature {
  cloud_name: string;
  api_key: string;
  timestamp: number;
  signature: string;
  folder: string;
  upload_url: string;
}

// ---------------------------------------------------------------------------
// Phase 3: Applicant Screening & AI CNIC Verification (Modules 3 & 4)
// ---------------------------------------------------------------------------
export type OccupancyType = "family" | "bachelors" | "students" | "individual";
export type ApplicantGender = "male" | "female" | "other";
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
  hard_mismatch?: boolean;
  mismatch_reason?: string | null;
  score_cap_applied?: number | null;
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
  govt_hiring_mode?: GovtHiringMode | string;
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

export interface LandlordPendingActionItem {
  id: string;
  kind: "application" | "payment" | "repair";
  title: string;
  subtitle: string;
  href: string;
  cta: string;
}

export interface LandlordPendingActionsResponse {
  items: LandlordPendingActionItem[];
  total: number;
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
  applicant_gender?: ApplicantGender | null;
  household_size: number;
  income_source: IncomeSource;
  occupation: string | null;
  employer_or_institution: string | null;
  monthly_income: number;
  move_in_date: string;
  intended_months: number;
  is_govt_hiring?: boolean;
  govt_bps_grade?: number | null;
  govt_department?: string | null;
  govt_entitlement_ceiling?: number | null;

  guarantors: Guarantor[];
  additional_notes: string | null;

  match_score: number | null;
  score_breakdown: ScoreBreakdown;
  review_notes: string | null;

  property: ApplicationPropertySummary | null;
  applicant: ApplicantProfileSummary | null;
  verifications: VerificationSummary[];
  lease_id?: string | null;
  lease_status?: string | null;

  created_at: string | null;
  updated_at: string | null;
}

export interface ApplicationCreatePayload {
  property_id: string;
  occupancy_type: OccupancyType;
  applicant_gender?: ApplicantGender | null;
  household_size: number;
  income_source: IncomeSource;
  occupation?: string | null;
  employer_or_institution?: string | null;
  monthly_income: number;
  move_in_date: string;
  intended_months: number;
  guarantors: Guarantor[];
  additional_notes?: string | null;
  is_govt_hiring?: boolean;
  govt_bps_grade?: number | null;
  govt_department?: string | null;
  govt_entitlement_ceiling?: number | null;
}

export interface ApplicationStatusUpdatePayload {
  status: "shortlisted" | "accepted" | "rejected" | "withdrawn";
  review_notes?: string | null;
  confirm_mismatch?: boolean;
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
  is_govt_hiring?: boolean;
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

// ---------------------------------------------------------------------------
// Phase 6: Rent Ledger, Handover, Security Settlement & Maintenance (M7 & M8)
// ---------------------------------------------------------------------------
export type PaymentStatus =
  | "unpaid"
  | "pending_verification"
  | "paid"
  | "overdue"
  | "waived";

export type PaymentMethod =
  | "ibft"
  | "raast"
  | "easypaisa_jazzcash"
  | "crossed_cheque"
  | "cash"
  | "govt_treasury_direct";

export type HandoverType = "move_in" | "move_out";
export type SettlementStatus = "draft" | "proposed" | "accepted" | "settled";

export interface RentPayment {
  id: string;
  lease_id: string;
  period_month: number;
  period_year: number;
  due_date: string;
  amount: number;
  status: PaymentStatus;
  is_past_due: boolean;
  payment_method: PaymentMethod | null;
  transaction_ref: string | null;
  proof_slip_path: string | null;
  proof_slip_url: string | null;
  receipt_document_id: string | null;
  receipt_pdf_url: string | null;
  submitted_at: string | null;
  verified_by: string | null;
  verified_at: string | null;
  notes: string | null;
}

export interface LeasePaymentsResponse {
  lease_id: string;
  monthly_rent: number;
  total_expected: number;
  total_paid: number;
  total_pending_verification: number;
  total_unpaid: number;
  paid_count: number;
  total_count: number;
  payments: RentPayment[];
}

export interface PaymentVerifyResponse {
  payment: RentPayment;
  receipt_document_id: string | null;
  receipt_pdf_url: string | null;
  chat_message_id: string | null;
}

export interface UtilityHandover {
  id: string;
  lease_id: string;
  handover_type: HandoverType;
  electricity_meter_reading: number | null;
  electricity_photo_path: string | null;
  electricity_photo_url: string | null;
  gas_meter_reading: number | null;
  gas_photo_path: string | null;
  gas_photo_url: string | null;
  pending_utility_dues: number;
  property_condition_notes: string | null;
  recorded_by: string;
  recorded_by_name: string | null;
  confirmed_by: string | null;
  confirmed_by_name: string | null;
  confirmed_at: string | null;
  created_at: string | null;
}

export interface LeaseHandoversResponse {
  lease_id: string;
  move_in: UtilityHandover | null;
  move_out: UtilityHandover | null;
  electricity_units_consumed: number | null;
  gas_units_consumed: number | null;
}

export interface OtherDeductionItem {
  reason: string;
  amount: number;
}

export interface SettlementMaintenanceItem {
  ticket_id: string;
  description: string;
  category: string | null;
  actual_cost: number;
}

export interface SecuritySettlement {
  id: string;
  lease_id: string;
  held_deposit: number;
  unpaid_rent_deduction: number;
  utility_dues_deduction: number;
  maintenance_deduction: number;
  other_deductions: OtherDeductionItem[];
  total_deductions: number;
  net_refundable: number;
  shortfall_amount: number;
  status: SettlementStatus;
  settlement_pdf_id: string | null;
  settlement_pdf_url: string | null;
  settled_at: string | null;
  maintenance_items: SettlementMaintenanceItem[];
  dispute_id: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface SettlementPreview {
  lease_id: string;
  held_deposit: number;
  unpaid_rent_deduction: number;
  unpaid_periods_count: number;
  utility_dues_deduction: number;
  has_move_out_handover: boolean;
  maintenance_deduction: number;
  maintenance_items: SettlementMaintenanceItem[];
  net_refundable_preview: number;
  shortfall_preview: number;
  settlement: SecuritySettlement | null;
}

export interface LeaseRenewPayload {
  duration_months?: number;
  annual_increment_pct?: number;
  start_date?: string;
  payment_due_day?: number;
  notice_period_days?: number;
}

export type MaintenanceCategory =
  | "plumbing"
  | "electrical"
  | "hvac_ac"
  | "structural_seepage"
  | "gas_geyser"
  | "carpentry"
  | "general";

export type UrgencyLevel = "low" | "medium" | "high" | "emergency";
export type RepairResponsibility = "landlord" | "tenant" | "shared";
export type TicketStatus =
  | "triaging"
  | "awaiting_approval"
  | "approved"
  | "in_progress"
  | "completed"
  | "rejected";

export interface Vendor {
  id: string;
  name: string;
  phone: string;
  specialty: MaintenanceCategory;
  city_id: number;
  service_areas: string[];
  visit_fee_pkr: number;
  rating: number;
  is_available: boolean;
  serves_property_area: boolean;
}

export interface CitedRepairClause {
  clause_index: number;
  clause_heading: string | null;
  excerpt: string;
}

export interface CitedRepairStatute {
  statute_name: string;
  section_number: string;
  title: string;
}

export interface MaintenanceTicket {
  id: string;
  lease_id: string;
  property_id: string;
  reported_by: string;
  reported_by_name: string | null;
  description: string;
  photo_paths: string[];
  photo_urls: string[];
  category: MaintenanceCategory | null;
  urgency: UrgencyLevel | null;
  responsibility: RepairResponsibility | null;
  responsibility_reasoning: string | null;
  estimated_cost_min: number | null;
  estimated_cost_max: number | null;
  recommended_vendor_id: string | null;
  assigned_vendor_id: string | null;
  recommended_vendor: Vendor | null;
  assigned_vendor: Vendor | null;
  matched_vendors: Vendor[];
  approval_draft: string | null;
  status: TicketStatus;
  approved_by: string | null;
  approved_at: string | null;
  actual_cost: number | null;
  deduct_from_security: boolean;
  cited_clauses: CitedRepairClause[];
  cited_statutes: CitedRepairStatute[];
  created_at: string | null;
  updated_at: string | null;
}

export interface TicketDecisionPayload {
  action: "approve" | "reject" | "start_work" | "complete";
  assigned_vendor_id?: string | null;
  actual_cost?: number | null;
  deduct_from_security?: boolean | null;
  notes?: string | null;
}

// ---------------------------------------------------------------------------
// Phase 7: Context-Aware Chat, Evidence Export, Disputes & Admin (M9 + Admin)
// ---------------------------------------------------------------------------
export type ChatMessageType =
  | "text"
  | "payment_card"
  | "maintenance_card"
  | "notice_card"
  | "system_event";

export type AttachmentTag =
  | "payment_proof"
  | "utility_bill"
  | "repair_photo"
  | "document";

export type DisputeCategory =
  | "security_deposit"
  | "rent_payment"
  | "maintenance_liability"
  | "illegal_eviction_or_utility_cut"
  | "fraudulent_listing_or_id"
  | "other";

export type DisputeStatus =
  | "open"
  | "under_mediation"
  | "resolved"
  | "dismissed";

export type LawCategory =
  | "rent_increase"
  | "eviction"
  | "security_deposit"
  | "maintenance"
  | "utilities"
  | "registration_stamp"
  | "police_verification"
  | "rent_receipts"
  | "subletting"
  | "dispute_resolution";

export interface ChatParticipantSummary {
  id: string;
  full_name: string;
  phone: string | null;
  role: "landlord" | "tenant";
}

export interface ChatRoom {
  id: string;
  property_id: string;
  property_title: string | null;
  property_area: string | null;
  property_city: string | null;
  jurisdiction: LegalJurisdiction | string | null;
  lease_id: string | null;
  lease_status: LeaseStatus | string | null;
  landlord_id: string;
  tenant_id: string;
  counterparty: ChatParticipantSummary;
  last_message_at: string | null;
  last_message_preview: string | null;
  last_message_type: ChatMessageType | null;
  unread_count: number;
  created_at: string | null;
}

export interface ChatMessage {
  id: string;
  room_id: string;
  sender_id: string;
  sender_name: string | null;
  message_type: ChatMessageType;
  content: string | null;
  action_payload: Record<string, unknown> | null;
  attachment_path: string | null;
  attachment_url: string | null;
  attachment_tag: AttachmentTag | string | null;
  is_read: boolean;
  created_at: string | null;
}

export interface ChatMessagesResponse {
  room_id: string;
  messages: ChatMessage[];
  total: number;
  has_more: boolean;
}

export interface ChatSearchResponse {
  room_id: string;
  query: string;
  matches: ChatMessage[];
  total: number;
}

export interface EvidenceExportResponse {
  room_id: string;
  lease_id: string | null;
  vault_document_id: string | null;
  storage_path: string;
  signed_url: string | null;
  filename: string;
  compiled_at: string;
  sections_included: string[];
}

export interface DisputeCreatePayload {
  lease_id?: string | null;
  room_id?: string | null;
  property_id?: string | null;
  against_user_id?: string | null;
  category: DisputeCategory;
  description: string;
  attach_evidence_pdf?: boolean;
}

export interface Dispute {
  id: string;
  lease_id: string | null;
  property_id: string | null;
  property_title: string | null;
  jurisdiction: LegalJurisdiction | string | null;
  raised_by: string;
  raised_by_name: string | null;
  against_user_id: string;
  against_user_name: string | null;
  category: DisputeCategory;
  description: string;
  evidence_pdf_path: string | null;
  evidence_pdf_url: string | null;
  status: DisputeStatus;
  assigned_admin_id: string | null;
  assigned_admin_name: string | null;
  resolution_notes: string | null;
  resolved_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface AdminOverviewStats {
  status: string;
  admin_id: string;
  roles: string[];
  open_disputes_count: number;
  under_mediation_count: number;
  suspended_users_count: number;
  vendors_count: number;
  laws_count: number;
}

export interface AdminUser {
  id: string;
  full_name: string;
  cnic: string | null;
  phone: string | null;
  account_status: AccountStatus;
  suspension_reason: string | null;
  roles: string[];
  properties_count: number;
  active_leases_count: number;
  disputes_count: number;
  created_at: string | null;
}

export interface AdminProperty {
  id: string;
  owner_id: string;
  owner_name: string | null;
  title: string;
  property_type: string;
  status: string;
  city_name: string | null;
  area_name: string | null;
  jurisdiction: string;
  rent_amount: number;
  created_at: string | null;
}

export interface AdminVendor {
  id: string;
  name: string;
  phone: string;
  specialty: MaintenanceCategory;
  city_id: number;
  city_name: string | null;
  service_areas: string[];
  visit_fee_pkr: number;
  rating: number;
  is_available: boolean;
  created_at: string | null;
}

export interface AdminVendorPayload {
  name: string;
  phone: string;
  specialty: MaintenanceCategory;
  city_id: number;
  service_areas: string[];
  visit_fee_pkr: number;
  rating: number;
  is_available: boolean;
}

export interface AdminLawProvision {
  id: number;
  jurisdiction: LegalJurisdiction;
  statute_name: string;
  section_number: string;
  title: string;
  category: LawCategory;
  content: string;
  is_precedent: boolean;
  has_embedding: boolean;
}

export interface AdminLawPayload {
  jurisdiction: LegalJurisdiction;
  statute_name: string;
  section_number: string;
  title: string;
  category: LawCategory;
  content: string;
  is_precedent: boolean;
}
