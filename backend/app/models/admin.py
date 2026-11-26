"""
Rentillect — Lean Admin Console Schemas (Phase 7 / Governance & Master Data)

Pydantic models powering the 3-screen Admin Console:
  1. `/admin/disputes`   — Mediation queue & resolution updates
  2. `/admin/moderation` — User account suspension/reinstatement & listing delisting
  3. `/admin/catalog`    — Verified Pakistani Vendors & Rental Law Provisions (with live Modal embeddings)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.chat import DisputeStatus
from app.models.maintenance import MaintenanceCategory

LegalJurisdiction = Literal[
    "punjab",
    "sindh",
    "islamabad",
    "kpk",
    "balochistan",
    "cantonment",
    "federal",
]

LawCategory = Literal[
    "rent_increase",
    "eviction",
    "security_deposit",
    "maintenance",
    "utilities",
    "registration_stamp",
    "police_verification",
    "rent_receipts",
    "subletting",
    "dispute_resolution",
]


class AdminDisputeUpdateRequest(BaseModel):
    """Admin mediation status transition and official resolution note."""

    status: Literal["under_mediation", "resolved", "dismissed"]
    resolution_notes: str | None = Field(default=None, max_length=4000)


class AdminUserOut(BaseModel):
    """User account summary displayed in Admin Moderation."""

    id: str
    full_name: str
    cnic: str | None = None
    phone: str | None = None
    account_status: Literal["active", "suspended"]
    suspension_reason: str | None = None
    roles: list[str] = Field(default_factory=list)
    properties_count: int = 0
    active_leases_count: int = 0
    disputes_count: int = 0
    created_at: str | None = None


class AdminUserStatusUpdateRequest(BaseModel):
    """Suspend or reinstate a user account."""

    account_status: Literal["active", "suspended"]
    suspension_reason: str | None = Field(default=None, max_length=1000)


class AdminPropertyOut(BaseModel):
    """Property listing summary for Admin moderation and delisting."""

    id: str
    owner_id: str
    owner_name: str | None = None
    title: str
    property_type: str
    status: str
    city_name: str | None = None
    area_name: str | None = None
    jurisdiction: str
    rent_amount: float
    created_at: str | None = None


class AdminPropertyDelistRequest(BaseModel):
    """Optional moderation note when delisting a fraudulent or reported listing."""

    reason: str | None = Field(default=None, max_length=1000)


class AdminVendorCreateRequest(BaseModel):
    """Create a verified Pakistani maintenance technician in `vendors`."""

    name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(..., min_length=7, max_length=20)
    specialty: MaintenanceCategory
    city_id: int = Field(..., ge=1)
    service_areas: list[str] = Field(default_factory=list)
    visit_fee_pkr: float = Field(default=1000.0, ge=0, le=500000)
    rating: float = Field(default=4.5, ge=1.0, le=5.0)
    is_available: bool = True


class AdminVendorUpdateRequest(BaseModel):
    """Partial update for an existing verified Pakistani technician."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    specialty: MaintenanceCategory | None = None
    city_id: int | None = Field(default=None, ge=1)
    service_areas: list[str] | None = None
    visit_fee_pkr: float | None = Field(default=None, ge=0, le=500000)
    rating: float | None = Field(default=None, ge=1.0, le=5.0)
    is_available: bool | None = None


class AdminVendorOut(BaseModel):
    """Verified technician record returned to the Admin Catalog screen."""

    id: str
    name: str
    phone: str
    specialty: MaintenanceCategory
    city_id: int
    city_name: str | None = None
    service_areas: list[str] = Field(default_factory=list)
    visit_fee_pkr: float
    rating: float
    is_available: bool
    created_at: str | None = None


class AdminLawCreateRequest(BaseModel):
    """Create a statutory provision in `rental_law_provisions` (auto-embedded via Modal)."""

    jurisdiction: LegalJurisdiction
    statute_name: str = Field(..., min_length=3, max_length=200)
    section_number: str = Field(..., min_length=1, max_length=60)
    title: str = Field(..., min_length=3, max_length=255)
    category: LawCategory
    content: str = Field(..., min_length=20, max_length=12000)
    is_precedent: bool = False


class AdminLawUpdateRequest(BaseModel):
    """Update a statutory provision; re-embeds automatically when text fields change."""

    jurisdiction: LegalJurisdiction | None = None
    statute_name: str | None = Field(default=None, min_length=3, max_length=200)
    section_number: str | None = Field(default=None, min_length=1, max_length=60)
    title: str | None = Field(default=None, min_length=3, max_length=255)
    category: LawCategory | None = None
    content: str | None = Field(default=None, min_length=20, max_length=12000)
    is_precedent: bool | None = None


class AdminLawOut(BaseModel):
    """Statutory law provision returned to Admin Catalog."""

    id: int
    jurisdiction: LegalJurisdiction
    statute_name: str
    section_number: str
    title: str
    category: LawCategory
    content: str
    is_precedent: bool = False
    has_embedding: bool = False


class AdminOverviewStats(BaseModel):
    """Summary counters for the Admin Console."""

    status: str = "authorized"
    admin_id: str
    roles: list[str]
    open_disputes_count: int = 0
    under_mediation_count: int = 0
    suspended_users_count: int = 0
    vendors_count: int = 0
    laws_count: int = 0


__all__ = [
    "AdminDisputeUpdateRequest",
    "AdminLawCreateRequest",
    "AdminLawOut",
    "AdminLawUpdateRequest",
    "AdminOverviewStats",
    "AdminPropertyDelistRequest",
    "AdminPropertyOut",
    "AdminUserOut",
    "AdminUserStatusUpdateRequest",
    "AdminVendorCreateRequest",
    "AdminVendorOut",
    "AdminVendorUpdateRequest",
    "DisputeStatus",
    "LawCategory",
    "LegalJurisdiction",
]
