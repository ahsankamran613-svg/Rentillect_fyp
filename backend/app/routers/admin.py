"""
Rentillect — Admin Console Router (Phase 1 RBAC Guard / Expanded in Phase 7)

Provides the admin-only route guard verified at Milestone M1 so non-admin
Landlord/Tenant tokens calling `/api/v1/admin/*` receive HTTP 403 Forbidden.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import require_role
from app.models.profile import AuthenticatedUser

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
def admin_overview(
    current_user: AuthenticatedUser = Depends(require_role("admin")),
) -> dict[str, object]:
    """Verify Admin RBAC access and return basic console identity."""
    return {
        "status": "authorized",
        "admin_id": current_user.id,
        "roles": current_user.roles,
    }
