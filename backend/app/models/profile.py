"""
Rentillect — Identity & Profile Models (Phase 1 / Module 1)

Defines Pydantic request/response schemas and Pakistani identity/banking
validation rules (13-digit CNIC, +92/03 mobile phone, and 24-char PK IBAN)
required for Kiraya Nama execution and PRPA 2009 Sec. 6 rent payouts.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

UserRole = Literal["landlord", "tenant", "admin"]
AccountStatus = Literal["active", "suspended"]

# Pakistani statutory identity & banking patterns
CNIC_REGEX = re.compile(r"^\d{5}-\d{7}-\d$")
PHONE_REGEX = re.compile(r"^(\+92|0)3\d{9}$")
IBAN_REGEX = re.compile(r"^PK\d{2}[A-Z0-9]{20}$")


class ProfileOut(BaseModel):
    """Serialized `profiles` table record returned to authenticated clients."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    father_or_husband_name: str | None = None
    phone: str | None = None
    cnic: str | None = None
    permanent_address: str | None = None
    avatar_url: str | None = None
    bank_name: str | None = None
    iban: str | None = None
    account_status: AccountStatus = "active"
    suspension_reason: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class DashboardSummary(BaseModel):
    """Lightweight role-agnostic activity counters for the authenticated shell."""

    properties_count: int = 0
    applications_count: int = 0
    active_leases_count: int = 0
    open_disputes_count: int = 0


class ProfileMeResponse(BaseModel):
    """Payload returned by `GET /api/v1/profiles/me`."""

    profile: ProfileOut
    roles: list[UserRole]
    email: str | None = None
    summary: DashboardSummary = Field(default_factory=DashboardSummary)


class ProfileUpdateRequest(BaseModel):
    """Validated payload for `PATCH /api/v1/profiles/me`.

    Validates Pakistani CNIC (`XXXXX-XXXXXXX-X`), mobile phone (`+923XXXXXXXXX`
    or `03XXXXXXXXX`), and optional PK IBAN (`PK` + 2 check digits + 20 alphanumeric).
    """

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    father_or_husband_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=20)
    cnic: str | None = Field(default=None, max_length=15)
    permanent_address: str | None = Field(default=None, max_length=500)
    avatar_url: str | None = Field(default=None, max_length=500)
    bank_name: str | None = Field(default=None, max_length=100)
    iban: str | None = Field(default=None, max_length=34)

    @field_validator(
        "full_name",
        "father_or_husband_name",
        "permanent_address",
        "avatar_url",
        "bank_name",
        mode="before",
    )
    @classmethod
    def strip_optional_text(cls, value: object) -> object:
        """Trim surrounding whitespace and convert blank strings to None."""
        if isinstance(value, str):
            trimmed = value.strip()
            return trimmed if trimmed else None
        return value

    @field_validator("cnic", mode="before")
    @classmethod
    def validate_cnic(cls, value: object) -> str | None:
        """Enforce hyphenated 13-digit NADRA CNIC format (`XXXXX-XXXXXXX-X`)."""
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("CNIC must be a string in XXXXX-XXXXXXX-X format.")
        cleaned = value.strip()
        if not cleaned:
            return None
        if not CNIC_REGEX.match(cleaned):
            raise ValueError("CNIC must match XXXXX-XXXXXXX-X (13 digits with hyphens).")
        return cleaned

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str | None:
        """Enforce Pakistani mobile format (`+923XXXXXXXXX` or `03XXXXXXXXX`)."""
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Phone number must be a string.")
        # Strip spaces and dashes users commonly type in mobile numbers
        normalized = re.sub(r"[\s-]+", "", value.strip())
        if not normalized:
            return None
        if not PHONE_REGEX.match(normalized):
            raise ValueError("Phone must be a valid Pakistani mobile (+923XXXXXXXXX or 03XXXXXXXXX).")
        return normalized

    @field_validator("iban", mode="before")
    @classmethod
    def validate_iban(cls, value: object) -> str | None:
        """Enforce 24-character Pakistani IBAN (`PK` + 2 digits + 20 uppercase alphanumerics)."""
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("IBAN must be a string.")
        normalized = re.sub(r"\s+", "", value.strip()).upper()
        if not normalized:
            return None
        if not IBAN_REGEX.match(normalized):
            raise ValueError("IBAN must match Pakistani format PKXX followed by 20 alphanumeric characters.")
        return normalized


class GrantRoleRequest(BaseModel):
    """Payload for `POST /api/v1/profiles/me/roles`.

    Accepts a raw string so the service layer can explicitly reject `'admin'`
    self-grant attempts with HTTP 403 Forbidden rather than a generic 422.
    """

    role: str = Field(..., min_length=1, max_length=32)

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> str:
        """Normalize role casing and whitespace."""
        if not isinstance(value, str):
            raise ValueError("Role must be a string.")
        return value.strip().lower()


class GrantRoleResponse(BaseModel):
    """Response returned after granting a secondary role (`landlord` or `tenant`)."""

    roles: list[UserRole]
    granted_role: UserRole


class AuthenticatedUser(BaseModel):
    """Resolved identity injected by `get_current_user` into protected routes."""

    id: str
    email: str | None = None
    profile: ProfileOut
    roles: list[UserRole]
    account_status: AccountStatus = "active"
    suspension_reason: str | None = None
