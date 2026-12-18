"""
Rentillect — Applicant Screening Models (Phase 3 / Module 3)

Defines Pydantic schemas for Pakistani tenancy applications, 2-guarantor/witness
validation (PRPA 2009 Sec. 6 & KP Rented Buildings Security Act 2014), Advisory
Low-Potency Fit Score breakdowns, and status transitions.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.profile import CNIC_REGEX, PHONE_REGEX
from app.models.verification import VerificationDocType, VerificationStatus

OccupancyType = Literal["family", "bachelors", "students", "individual"]
ApplicantGender = Literal["male", "female", "other"]
IncomeSource = Literal["salaried", "business", "freelancer", "student_sponsored"]
ApplicationStatus = Literal[
    "submitted",
    "verifying_docs",
    "shortlisted",
    "accepted",
    "rejected",
    "withdrawn",
]
MatchTier = Literal["Strong Match", "Good Match", "Review Recommended"]


class GuarantorInput(BaseModel):
    """Single Pakistani guarantor/witness reference reused in Kiraya Nama & Police filing."""

    name: str = Field(..., min_length=2, max_length=150)
    cnic: str = Field(..., max_length=15)
    phone: str = Field(..., max_length=20)
    relation: str = Field(..., min_length=2, max_length=80)

    @field_validator("name", "relation", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        """Trim surrounding whitespace on guarantor labels."""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("cnic", mode="before")
    @classmethod
    def validate_cnic(cls, value: object) -> str:
        """Enforce hyphenated 13-digit NADRA CNIC format (`XXXXX-XXXXXXX-X`)."""
        if not isinstance(value, str):
            raise ValueError("Guarantor CNIC must be in XXXXX-XXXXXXX-X format.")
        cleaned = value.strip()
        if not CNIC_REGEX.match(cleaned):
            raise ValueError("Guarantor CNIC must match XXXXX-XXXXXXX-X (13 digits with hyphens).")
        return cleaned

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str:
        """Enforce Pakistani mobile number format (`+923XXXXXXXXX` or `03XXXXXXXXX`)."""
        if not isinstance(value, str):
            raise ValueError("Guarantor phone number must be a string.")
        normalized = re.sub(r"[\s-]+", "", value.strip())
        if not PHONE_REGEX.match(normalized):
            raise ValueError(
                "Guarantor phone must be a valid Pakistani mobile (+923XXXXXXXXX or 03XXXXXXXXX)."
            )
        return normalized


class ApplicationCreateRequest(BaseModel):
    """Payload for `POST /api/v1/applications` (Module 3)."""

    property_id: str = Field(..., min_length=1, max_length=100)
    occupancy_type: OccupancyType = "family"
    applicant_gender: ApplicantGender | None = None
    household_size: int = Field(default=1, ge=1, le=30)
    income_source: IncomeSource
    occupation: str | None = Field(default=None, max_length=150)
    employer_or_institution: str | None = Field(default=None, max_length=150)
    monthly_income: float = Field(..., ge=0, le=1_000_000_000)
    move_in_date: date
    intended_months: int = Field(default=11, ge=1, le=60)
    guarantors: list[GuarantorInput] = Field(..., min_length=2, max_length=2)
    additional_notes: str | None = Field(default=None, max_length=1000)
    is_govt_hiring: bool = False
    govt_bps_grade: int | None = Field(default=None, ge=1, le=22)
    govt_department: str | None = Field(default=None, max_length=180)
    govt_entitlement_ceiling: float | None = Field(default=None, ge=0, le=10_000_000)

    @field_validator("occupation", "employer_or_institution", "additional_notes", "govt_department", mode="before")
    @classmethod
    def strip_optional(cls, value: object) -> object:
        """Trim surrounding whitespace and convert blank strings to None."""
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed if trimmed else None
        return value

    @model_validator(mode="after")
    def validate_distinct_guarantors(self) -> ApplicationCreateRequest:
        """Ensure the two statutory witnesses/guarantors have distinct NADRA CNICs."""
        cnics = [g.cnic for g in self.guarantors]
        if len(set(cnics)) != len(cnics):
            raise ValueError("The two guarantors must have distinct CNIC numbers.")
        return self


class ApplicationStatusUpdateRequest(BaseModel):
    """Payload for `PATCH /api/v1/applications/{id}/status`."""

    status: Literal["shortlisted", "accepted", "rejected", "withdrawn"]
    review_notes: str | None = Field(default=None, max_length=1000)
    confirm_mismatch: bool = False

    @field_validator("review_notes", mode="before")
    @classmethod
    def strip_notes(cls, value: object) -> object:
        """Normalize optional review notes."""
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed if trimmed else None
        return value


class ScoreBreakdown(BaseModel):
    """Transparent Advisory Low-Potency Fit Score breakdown stored in `score_breakdown`."""

    affordability: int = Field(..., ge=0, le=35)
    affordability_ratio: float | None = None
    affordability_context: str = ""
    verification: int = Field(..., ge=0, le=25)
    verification_label: str = "Pending Upload"
    refs_proof: int = Field(..., ge=0, le=20)
    occupancy_fit: int = Field(..., ge=0, le=20)
    occupancy_note: str | None = None
    hard_mismatch: bool = False
    mismatch_reason: str | None = None
    score_cap_applied: int | None = None
    match_tier: MatchTier = "Good Match"
    advisory_notes: list[str] = Field(default_factory=list)


class ApplicationPropertySummary(BaseModel):
    """Compact property context attached to application cards."""

    id: str
    title: str
    property_type: str
    rent_amount: float
    city_name: str | None = None
    area_name: str | None = None
    jurisdiction: str
    occupancy_preference: str = "any"
    govt_hiring_mode: str = "not_eligible"
    cover_image_url: str | None = None


class ApplicantProfileSummary(BaseModel):
    """Applicant identity fields shown to the landlord for CNIC cross-checking."""

    id: str
    full_name: str
    father_or_husband_name: str | None = None
    phone: str | None = None
    cnic: str | None = None
    permanent_address: str | None = None


class VerificationSummaryOut(BaseModel):
    """Compact verification state embedded inside application listings."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    document_type: VerificationDocType
    status: VerificationStatus
    quality_passed: bool = False
    is_cnic_expired: bool = False
    extraction_confidence: float | None = None
    cross_ref_scores: dict[str, Any] = Field(default_factory=dict)
    review_notes: str | None = None
    updated_at: str | None = None


class ApplicationOut(BaseModel):
    """Hydrated `applications` record returned to tenants and landlords."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    property_id: str
    applicant_id: str
    status: ApplicationStatus

    occupancy_type: OccupancyType
    applicant_gender: ApplicantGender | None = None
    household_size: int
    income_source: IncomeSource
    occupation: str | None = None
    employer_or_institution: str | None = None
    monthly_income: float
    move_in_date: str
    intended_months: int = 11
    is_govt_hiring: bool = False
    govt_bps_grade: int | None = None
    govt_department: str | None = None
    govt_entitlement_ceiling: float | None = None

    guarantors: list[dict[str, Any]] = Field(default_factory=list)
    additional_notes: str | None = None

    match_score: int | None = None
    score_breakdown: dict[str, Any] = Field(default_factory=dict)
    review_notes: str | None = None

    property: ApplicationPropertySummary | None = None
    applicant: ApplicantProfileSummary | None = None
    verifications: list[VerificationSummaryOut] = Field(default_factory=list)
    lease_id: str | None = None
    lease_status: str | None = None

    created_at: str | None = None
    updated_at: str | None = None


class LandlordPendingActionItem(BaseModel):
    """Lightweight pending action card for the Landlord Dashboard queue."""

    id: str
    kind: Literal["application", "payment", "repair"]
    title: str
    subtitle: str
    href: str
    cta: str


class LandlordPendingActionsResponse(BaseModel):
    """Single-request response for the Landlord Dashboard pending action queue."""

    items: list[LandlordPendingActionItem] = Field(default_factory=list)
    total: int = 0
