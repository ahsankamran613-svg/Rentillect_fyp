"""
Rentillect — Autonomous Maintenance & Repair Agent Schemas (Phase 6 / Module 8)

Pydantic schemas for:
  - Forced-JSON Gemini maintenance triage (`MaintenanceTriageResult`)
  - Sector-aware Pakistani technician catalog (`VendorOut`)
  - Hydrated repair tickets with lease clause + statute citations
  - Landlord human-in-the-loop approval, work progression, completion & M7 sync
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MaintenanceCategory = Literal[
    "plumbing",
    "electrical",
    "hvac_ac",
    "structural_seepage",
    "gas_geyser",
    "carpentry",
    "general",
]
UrgencyLevel = Literal["low", "medium", "high", "emergency"]
RepairResponsibility = Literal["landlord", "tenant", "shared"]
TicketStatus = Literal[
    "triaging",
    "awaiting_approval",
    "approved",
    "in_progress",
    "completed",
    "rejected",
]


class MaintenanceTriageResult(BaseModel):
    """Strict structured JSON schema returned by Gemini for repair triage."""

    category: MaintenanceCategory
    urgency: UrgencyLevel
    responsibility: RepairResponsibility
    responsibility_reasoning: str = Field(..., min_length=15, max_length=1200)
    estimated_cost_min: float = Field(..., ge=0)
    estimated_cost_max: float = Field(..., ge=0)
    approval_draft: str = Field(..., min_length=15, max_length=1500)


class VendorOut(BaseModel):
    """Verified Pakistani technician record with area match indicator."""

    id: str
    name: str
    phone: str
    specialty: MaintenanceCategory
    city_id: int
    service_areas: list[str] = Field(default_factory=list)
    visit_fee_pkr: float
    rating: float
    is_available: bool = True
    serves_property_area: bool = False


class CitedRepairClause(BaseModel):
    """Lease clause excerpt retrieved via `match_lease_clauses` during triage."""

    clause_index: int
    clause_heading: str | None = None
    excerpt: str


class CitedRepairStatute(BaseModel):
    """Jurisdiction-filtered Pakistani statutory provision cited during triage."""

    statute_name: str
    section_number: str
    title: str


class MaintenanceTicketOut(BaseModel):
    """Complete repair ticket hydrated with photos, vendors, and legal rationale."""

    id: str
    lease_id: str
    property_id: str
    reported_by: str
    reported_by_name: str | None = None
    description: str
    photo_paths: list[str] = Field(default_factory=list)
    photo_urls: list[str] = Field(default_factory=list)

    category: MaintenanceCategory | None = None
    urgency: UrgencyLevel | None = None
    responsibility: RepairResponsibility | None = None
    responsibility_reasoning: str | None = None
    estimated_cost_min: float | None = None
    estimated_cost_max: float | None = None

    recommended_vendor_id: str | None = None
    assigned_vendor_id: str | None = None
    recommended_vendor: VendorOut | None = None
    assigned_vendor: VendorOut | None = None
    matched_vendors: list[VendorOut] = Field(default_factory=list)

    approval_draft: str | None = None
    status: TicketStatus
    approved_by: str | None = None
    approved_at: str | None = None
    actual_cost: float | None = None
    deduct_from_security: bool = False

    cited_clauses: list[CitedRepairClause] = Field(default_factory=list)
    cited_statutes: list[CitedRepairStatute] = Field(default_factory=list)

    created_at: str | None = None
    updated_at: str | None = None


class TicketDecisionRequest(BaseModel):
    """Landlord human-in-the-loop decision & lifecycle update on a repair ticket."""

    action: Literal["approve", "reject", "start_work", "complete"]
    assigned_vendor_id: str | None = None
    actual_cost: float | None = Field(default=None, ge=0, le=50_000_000)
    deduct_from_security: bool | None = None
    notes: str | None = Field(default=None, max_length=600)
