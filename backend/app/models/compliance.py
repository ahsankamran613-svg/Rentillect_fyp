"""
Rentillect — Compliance Checklist Pydantic Models (Phase 4 / Module 5)

Defines typed request and response schemas for dynamic Pakistani statutory
compliance steps (`compliance_checklists`) across all 6 legal jurisdictions.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ComplianceProofSummary(BaseModel):
    """Lightweight summary of a vault document attached as compliance proof."""

    id: str
    title: str
    category: str
    signed_url: str | None = None


class ComplianceStepOut(BaseModel):
    """Hydrated compliance checklist step returned inside lease workspace views."""

    id: str
    lease_id: str
    step_key: str
    title: str
    legal_reference: str | None = None
    deadline_days: int | None = None
    due_date: str | None = None
    is_mandatory: bool = True
    is_completed: bool = False
    completed_by: str | None = None
    completed_at: str | None = None
    proof_document_id: str | None = None
    proof_document: ComplianceProofSummary | None = None


class ComplianceStepUpdateRequest(BaseModel):
    """JSON payload for toggling compliance step completion or linking a proof doc."""

    is_completed: bool = Field(default=True)
    proof_document_id: str | None = None
