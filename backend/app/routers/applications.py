"""
Rentillect — Applicant Screening API Router (Phase 3 / Module 3)

Exposes tenant application submission (with self-dealing guard), tenant
application tracking, landlord applicant review sorted by Advisory Fit Score,
and applicant/owner status transitions.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.application import (
    ApplicationCreateRequest,
    ApplicationOut,
    ApplicationStatusUpdateRequest,
    LandlordPendingActionsResponse,
)
from app.models.profile import AuthenticatedUser
from app.services.application_service import (
    create_application,
    get_landlord_pending_actions,
    list_landlord_applications,
    list_my_applications,
    update_application_status,
)

router = APIRouter(prefix="/applications", tags=["applications"])
landlord_router = APIRouter(prefix="/landlord", tags=["applications"])


def _require_db():
    """Return configured Supabase admin client or raise HTTP 503."""
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def post_application(
    payload: ApplicationCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("tenant")),
) -> ApplicationOut:
    """Submit a Pakistani tenancy application with 2 guarantors and Advisory Fit Score."""
    return create_application(_require_db(), current_user.id, payload)


@router.get("/mine", response_model=list[ApplicationOut])
def get_my_applications(
    current_user: AuthenticatedUser = Depends(require_role("tenant")),
) -> list[ApplicationOut]:
    """List the authenticated tenant's applications with attached verification statuses."""
    return list_my_applications(_require_db(), current_user.id)


@landlord_router.get("/applications", response_model=list[ApplicationOut])
def get_landlord_applications(
    property_id: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> list[ApplicationOut]:
    """List applications across the landlord's properties, sorted by match_score DESC."""
    return list_landlord_applications(_require_db(), current_user.id, property_id=property_id)


@landlord_router.get("/pending-actions", response_model=LandlordPendingActionsResponse)
def get_landlord_pending_queue(
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> LandlordPendingActionsResponse:
    """Return lightweight pending applications, rent slips, and repair approvals in 1 request."""
    return get_landlord_pending_actions(_require_db(), current_user.id)


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def patch_application_status(
    application_id: str,
    payload: ApplicationStatusUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ApplicationOut:
    """Update application status (tenant may withdraw; landlord may shortlist/accept/reject)."""
    return update_application_status(_require_db(), application_id, current_user.id, payload)
