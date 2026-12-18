"""
Rentillect — Flexible-Term Lease & Vault Pydantic Models (Phase 4 / Module 5)

Defines schemas for creating dynamic-term leases (1–60 months), uploading
signed E-Stamp lease PDFs, generating formal Pakistani legal notices, and
managing private lease vault documents.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.application import GuarantorInput
from app.models.compliance import ComplianceStepOut
from app.models.property import LegalJurisdiction

LeaseStatus = Literal[
    "draft",
    "pending_signatures",
    "active",
    "renewed",
    "expired",
    "terminated",
]

# Matches PostgreSQL `vault_doc_category` enum values verbatim; UI labels use
# "Lease Draft" for `kiraya_nama_draft`.
VaultDocCategory = Literal[
    "kiraya_nama_draft",
    "signed_estamp_lease",
    "police_verification_receipt",
    "notice_to_vacate",
    "renewal_notice",
    "security_settlement_statement",
    "rent_receipt",
    "utility_handover_photo",
    "cnic_copy",
    "other",
]

NoticeType = Literal[
    "police_registration_sheet",
    "notice_to_vacate",
    "renewal_offer",
]


class LeaseCreateRequest(BaseModel):
    """Landlord payload to convert an applicant into a dynamic-term draft lease."""

    application_id: str = Field(..., min_length=1)
    duration_months: int | None = Field(default=None, ge=1, le=60)
    start_date: date | None = None
    monthly_rent: float | None = Field(default=None, gt=0)
    security_deposit: float | None = Field(default=None, ge=0)
    advance_rent: float | None = Field(default=None, ge=0)
    annual_increment_pct: float = Field(default=10.0, ge=0, le=50)
    payment_due_day: int = Field(default=5, ge=1, le=28)
    notice_period_days: int | None = Field(default=None, ge=7, le=180)


class NoticeGenerateRequest(BaseModel):
    """Request to generate an official Pakistani tenancy notice or registration packet."""

    notice_type: NoticeType
    effective_date: date | None = None
    reason: str | None = Field(default=None, max_length=600)
    renewal_months: int | None = Field(default=None, ge=1, le=60)
    proposed_increment_pct: float | None = Field(default=None, ge=0, le=50)
    custom_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("reason", "custom_notes", mode="before")
    @classmethod
    def _strip_optional(cls, v: Any) -> Any:
        if isinstance(v, str):
            stripped = v.strip()
            return stripped or None
        return v


class LeasePartySummary(BaseModel):
    """Landlord or tenant legal details hydrated onto a lease view."""

    id: str
    full_name: str
    father_or_husband_name: str | None = None
    phone: str | None = None
    cnic: str | None = None
    permanent_address: str | None = None
    bank_name: str | None = None
    iban: str | None = None


class LeasePropertySummary(BaseModel):
    """Property details embedded in lease list and workspace responses."""

    id: str
    title: str
    property_type: str
    status: str
    city_name: str | None = None
    area_name: str | None = None
    street_address: str | None = None
    area_size: float | None = None
    area_unit: str | None = None
    electricity_meter: str | None = None
    gas_meter: str | None = None
    society_maintenance_fee: float = 0.0
    cover_image_url: str | None = None


class VaultDocumentOut(BaseModel):
    """Private vault document record returned with a short-lived signed URL."""

    id: str
    lease_id: str
    uploaded_by: str
    category: VaultDocCategory
    title: str
    storage_path: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    signed_url: str | None = None
    created_at: str | None = None


class LeaseSummaryOut(BaseModel):
    """Compact lease card returned by `GET /api/v1/leases`."""

    id: str
    property_id: str
    application_id: str | None = None
    landlord_id: str
    tenant_id: str
    parent_lease_id: str | None = None
    jurisdiction: LegalJurisdiction
    status: LeaseStatus

    start_date: str
    end_date: str
    duration_months: int
    monthly_rent: float
    security_deposit: float
    advance_rent: float
    annual_increment_pct: float
    payment_due_day: int
    notice_period_days: int

    draft_pdf_path: str | None = None
    signed_pdf_path: str | None = None
    signed_at: str | None = None

    property: LeasePropertySummary | None = None
    landlord: LeasePartySummary | None = None
    tenant: LeasePartySummary | None = None

    compliance_total: int = 0
    compliance_completed: int = 0
    requires_sub_registrar: bool = False
    is_govt_hiring: bool = False
    payments_count: int = 0

    created_at: str | None = None
    updated_at: str | None = None


class LeaseDetailOut(LeaseSummaryOut):
    """Full lease workspace payload including signed PDF URLs, checklist, and vault."""

    draft_pdf_url: str | None = None
    signed_pdf_url: str | None = None
    guarantors: list[GuarantorInput] = Field(default_factory=list)
    compliance_checklist: list[ComplianceStepOut] = Field(default_factory=list)
    vault_documents: list[VaultDocumentOut] = Field(default_factory=list)
    chat_room_id: str | None = None
    terminated_by: str | None = None
    termination_reason: str | None = None


class SignedLeaseUploadResponse(BaseModel):
    """Response returned after activating a lease via signed E-Stamp PDF upload."""

    lease: LeaseDetailOut
    rent_payments_generated: int
    ai_ingestion_queued: bool = True


class NoticeGenerateResponse(BaseModel):
    """Response returned when generating an official tenancy notice PDF."""

    document: VaultDocumentOut
    chat_message_id: str | None = None
