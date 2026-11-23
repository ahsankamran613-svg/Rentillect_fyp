"""
Rentillect — Profiles & Dual-Role Router (Phase 1 / Module 1)

Exposes `/api/v1/profiles/me` (read & update Pakistani identity/banking info)
and `/api/v1/profiles/me/roles` (self-service Landlord/Tenant dual-role unlock).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.profile import (
    AuthenticatedUser,
    GrantRoleRequest,
    GrantRoleResponse,
    ProfileMeResponse,
    ProfileOut,
    ProfileUpdateRequest,
    UserRole,
)
from app.services.profile_service import (
    get_dashboard_summary,
    grant_secondary_role,
    update_profile,
)

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me", response_model=ProfileMeResponse)
def get_my_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ProfileMeResponse:
    """Return the authenticated user's profile, roles, and dashboard summary counts."""
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )

    summary = get_dashboard_summary(sb, current_user.id, current_user.roles)
    return ProfileMeResponse(
        profile=current_user.profile,
        roles=current_user.roles,
        email=current_user.email,
        summary=summary,
    )


@router.patch("/me", response_model=ProfileOut)
def patch_my_profile(
    payload: ProfileUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ProfileOut:
    """Update the authenticated user's Pakistani identity and banking fields."""
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )

    return update_profile(sb, current_user.id, payload)


@router.post("/me/roles", response_model=GrantRoleResponse)
def grant_my_role(
    payload: GrantRoleRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> GrantRoleResponse:
    """Grant the caller's secondary role (`landlord` or `tenant`).

    Strictly rejects `role='admin'` with HTTP 403 Forbidden.
    """
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )

    updated_roles = grant_secondary_role(
        sb,
        current_user.id,
        current_user.roles,
        payload.role,
    )
    granted: UserRole = payload.role  # type: ignore[assignment]
    return GrantRoleResponse(roles=updated_roles, granted_role=granted)
