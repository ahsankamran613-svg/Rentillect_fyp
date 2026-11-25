"""
Rentillect — AI CNIC & Document Verification Models (Phase 3 / Module 4)

Defines Pydantic schemas for the OpenCV Quality Gate, Gemini Vision structured
extraction (`CNICExtractionResult`, `IncomeProofExtractionResult`), RapidFuzz
cross-reference scores, landlord manual overrides, and API responses.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

VerificationDocType = Literal["cnic_front", "cnic_back", "income_proof"]
VerificationStatus = Literal["pending", "verified", "flagged", "rejected"]


class QualityGateResult(BaseModel):
    """Output of the OpenCV pre-OCR quality check (`quality_gate.py`)."""

    passed: bool
    blur_score: float
    glare_score: float
    width: int
    height: int
    quality_issues: list[str] = Field(default_factory=list)


class CNICExtractionResult(BaseModel):
    """Strict Gemini Vision structured output schema for NADRA Smart CNIC images."""

    full_name: str | None = Field(
        default=None,
        description="Full name printed on the CNIC in English, if visible.",
    )
    father_or_husband_name: str | None = Field(
        default=None,
        description="Father's or husband's name printed on the CNIC, if visible.",
    )
    cnic_number: str | None = Field(
        default=None,
        description="13-digit Pakistani CNIC number formatted as XXXXX-XXXXXXX-X.",
    )
    date_of_birth: str | None = Field(
        default=None,
        description="Date of birth printed on the CNIC (YYYY-MM-DD or DD.MM.YYYY).",
    )
    date_of_expiry: str | None = Field(
        default=None,
        description="Date of expiry printed on the CNIC (YYYY-MM-DD, DD.MM.YYYY, or Lifetime).",
    )
    permanent_address: str | None = Field(
        default=None,
        description="Permanent address printed on the back of the CNIC, if visible.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Model confidence score between 0.0 and 1.0.",
    )


class IncomeProofExtractionResult(BaseModel):
    """Strict Gemini Vision structured output schema for salary slips / bank statements."""

    holder_name: str | None = Field(
        default=None,
        description="Account holder or employee full name shown on the document.",
    )
    employer_or_issuer: str | None = Field(
        default=None,
        description="Employer, company, or bank name issuing the income document.",
    )
    document_kind: str | None = Field(
        default=None,
        description="Type of document, e.g. salary_slip, bank_statement, employment_letter.",
    )
    monthly_income_pkr: float | None = Field(
        default=None,
        description="Net monthly income or average monthly inflow in PKR, if visible.",
    )
    statement_period: str | None = Field(
        default=None,
        description="Month or date range covered by the document.",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Model confidence score between 0.0 and 1.0.",
    )


class CrossRefScores(BaseModel):
    """RapidFuzz cross-reference telemetry comparing extracted OCR vs user profile."""

    name_ratio: float | None = None
    cnic_exact: int | None = None
    father_name_ratio: float | None = None
    overall: float | None = None
    reason: str | None = None


class VerificationOverrideRequest(BaseModel):
    """Payload for `PATCH /api/v1/verifications/{id}/override` by the property owner."""

    status: Literal["verified", "rejected"]
    review_notes: str | None = Field(default=None, max_length=1000)

    @field_validator("review_notes", mode="before")
    @classmethod
    def strip_notes(cls, value: object) -> object:
        """Trim optional landlord override notes."""
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed if trimmed else None
        return value


class TenantVerificationOut(BaseModel):
    """Serialized `tenant_verifications` row with optional short-lived signed image URL."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    application_id: str
    tenant_id: str
    document_type: VerificationDocType
    storage_path: str

    quality_passed: bool = False
    blur_score: float | None = None
    glare_score: float | None = None
    quality_issues: list[str] = Field(default_factory=list)

    ocr_engine: str | None = None
    extracted_data: dict[str, Any] = Field(default_factory=dict)
    is_cnic_expired: bool = False
    extraction_confidence: float | None = None

    cross_ref_scores: dict[str, Any] = Field(default_factory=dict)
    status: VerificationStatus = "pending"
    reviewed_by: str | None = None
    review_notes: str | None = None

    signed_url: str | None = None
    application_match_score: int | None = None
    application_status: str | None = None

    created_at: str | None = None
    updated_at: str | None = None
