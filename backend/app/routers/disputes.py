"""
Rentillect — Escalated Disputes Router (Phase 7 / Module 9 -> Admin Mediation)

Endpoints:
  - POST /api/v1/disputes      — Escalate a lease/tenancy dispute with auto-attached Evidence PDF
  - GET  /api/v1/disputes/mine — List authenticated user's open and resolved disputes
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.db import get_supabase_admin
from app.dependencies import require_role
from app.models.chat import DisputeCreateRequest, DisputeOut
from app.models.profile import AuthenticatedUser
from app.services.admin_service import create_dispute, list_my_disputes

router = APIRouter(prefix="/disputes", tags=["disputes"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.post("", response_model=DisputeOut, status_code=status.HTTP_201_CREATED)
def escalate_dispute(
    payload: DisputeCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> DisputeOut:
    """Escalate an unresolved tenancy issue to Admin Mediation with Evidence PDF."""
    sb = _require_db()
    return create_dispute(sb, caller_id=current_user.id, payload=payload)


@router.get("/mine", response_model=list[DisputeOut])
def get_my_disputes(
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> list[DisputeOut]:
    """List disputes raised by or filed against the authenticated Landlord or Tenant."""
    sb = _require_db()
    return list_my_disputes(sb, caller_id=current_user.id)
