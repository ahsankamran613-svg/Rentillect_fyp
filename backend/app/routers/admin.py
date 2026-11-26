"""
Rentillect — Lean Admin Mediation & Catalog Router (Phase 1 RBAC / Phase 7 Full Console)

Every route is strictly protected by `require_role("admin")` (Landlords & Tenants
receive HTTP 403 Forbidden):
  - GET    /api/v1/admin/overview
  - GET    /api/v1/admin/disputes
  - PATCH  /api/v1/admin/disputes/{dispute_id}
  - GET    /api/v1/admin/users
  - PATCH  /api/v1/admin/users/{user_id}/status
  - GET    /api/v1/admin/properties
  - PATCH  /api/v1/admin/properties/{property_id}/delist
  - GET    /api/v1/admin/vendors
  - POST   /api/v1/admin/vendors
  - PATCH  /api/v1/admin/vendors/{vendor_id}
  - DELETE /api/v1/admin/vendors/{vendor_id}
  - GET    /api/v1/admin/laws
  - POST   /api/v1/admin/laws          (auto-embeds via Modal `/embed`)
  - PATCH  /api/v1/admin/laws/{law_id} (re-embeds via Modal `/embed` on text edit)
  - DELETE /api/v1/admin/laws/{law_id}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db import get_supabase_admin
from app.dependencies import require_role
from app.models.admin import (
    AdminDisputeUpdateRequest,
    AdminLawCreateRequest,
    AdminLawOut,
    AdminLawUpdateRequest,
    AdminOverviewStats,
    AdminPropertyDelistRequest,
    AdminPropertyOut,
    AdminUserOut,
    AdminUserStatusUpdateRequest,
    AdminVendorCreateRequest,
    AdminVendorOut,
    AdminVendorUpdateRequest,
)
from app.models.chat import DisputeOut
from app.models.profile import AuthenticatedUser
from app.services.admin_service import (
    create_admin_law,
    create_admin_vendor,
    delete_admin_law,
    delete_admin_vendor,
    delist_admin_property,
    get_admin_overview,
    list_admin_disputes,
    list_admin_laws,
    list_admin_properties,
    list_admin_users,
    list_admin_vendors,
    update_admin_dispute,
    update_admin_law,
    update_admin_vendor,
    update_user_account_status,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.get("/overview", response_model=AdminOverviewStats)
def admin_overview(
    current_user: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminOverviewStats:
    """Verify Admin RBAC access and return live console governance metrics."""
    sb = _require_db()
    return get_admin_overview(sb, admin_id=current_user.id, roles=list(current_user.roles))


# ---------------------------------------------------------------------------
# Screen 1: Escalated Disputes Mediation Queue
# ---------------------------------------------------------------------------
@router.get("/disputes", response_model=list[DisputeOut])
def get_admin_disputes(
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> list[DisputeOut]:
    """List escalated tenancy disputes with signed Evidence PDF URLs."""
    sb = _require_db()
    return list_admin_disputes(sb, status_filter=status_filter)


@router.patch("/disputes/{dispute_id}", response_model=DisputeOut)
def patch_admin_dispute(
    dispute_id: str,
    payload: AdminDisputeUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
) -> DisputeOut:
    """Transition a dispute to `under_mediation`, `resolved`, or `dismissed`."""
    sb = _require_db()
    return update_admin_dispute(
        sb,
        dispute_id=dispute_id,
        admin_id=current_user.id,
        payload=payload,
    )


# ---------------------------------------------------------------------------
# Screen 2: User Account & Property Listing Moderation
# ---------------------------------------------------------------------------
@router.get("/users", response_model=list[AdminUserOut])
def get_admin_users(
    search: str | None = Query(default=None),
    account_status: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> list[AdminUserOut]:
    """List platform users with roles and activity counts."""
    sb = _require_db()
    return list_admin_users(sb, search=search, account_status=account_status)


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
def patch_admin_user_status(
    user_id: str,
    payload: AdminUserStatusUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminUserOut:
    """Suspend or reinstate a user account."""
    sb = _require_db()
    return update_user_account_status(
        sb,
        target_user_id=user_id,
        admin_id=current_user.id,
        payload=payload,
    )


@router.get("/properties", response_model=list[AdminPropertyOut])
def get_admin_properties(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> list[AdminPropertyOut]:
    """List property listings for Admin trust moderation."""
    sb = _require_db()
    return list_admin_properties(sb, status_filter=status_filter, search=search)


@router.patch("/properties/{property_id}/delist", response_model=AdminPropertyOut)
def patch_admin_delist_property(
    property_id: str,
    payload: AdminPropertyDelistRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminPropertyOut:
    """Delist a fraudulent or reported property listing."""
    sb = _require_db()
    return delist_admin_property(
        sb,
        property_id=property_id,
        admin_id=current_user.id,
        payload=payload,
    )


# ---------------------------------------------------------------------------
# Screen 3: Master Data Catalog — Verified Vendors & Rental Law Provisions
# ---------------------------------------------------------------------------
@router.get("/vendors", response_model=list[AdminVendorOut])
def get_admin_vendors(
    city_id: int | None = Query(default=None),
    specialty: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> list[AdminVendorOut]:
    """List verified local Pakistani technicians."""
    sb = _require_db()
    return list_admin_vendors(sb, city_id=city_id, specialty=specialty)


@router.post("/vendors", response_model=AdminVendorOut, status_code=status.HTTP_201_CREATED)
def post_admin_vendor(
    payload: AdminVendorCreateRequest,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminVendorOut:
    """Add a verified Pakistani technician (immediately available in Module 8)."""
    sb = _require_db()
    return create_admin_vendor(sb, payload=payload)


@router.patch("/vendors/{vendor_id}", response_model=AdminVendorOut)
def patch_admin_vendor(
    vendor_id: str,
    payload: AdminVendorUpdateRequest,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminVendorOut:
    """Update a verified technician's specialty, service areas, fee, or availability."""
    sb = _require_db()
    return update_admin_vendor(sb, vendor_id=vendor_id, payload=payload)


@router.delete("/vendors/{vendor_id}")
def remove_admin_vendor(
    vendor_id: str,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict[str, object]:
    """Delete a technician from the verified vendors catalog."""
    sb = _require_db()
    return delete_admin_vendor(sb, vendor_id=vendor_id)


@router.get("/laws", response_model=list[AdminLawOut])
def get_admin_laws(
    jurisdiction: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> list[AdminLawOut]:
    """List statutory Pakistani rental law provisions in `rental_law_provisions`."""
    sb = _require_db()
    return list_admin_laws(
        sb,
        jurisdiction=jurisdiction,
        category=category,
        search=search,
    )


@router.post("/laws", response_model=AdminLawOut, status_code=status.HTTP_201_CREATED)
def post_admin_law(
    payload: AdminLawCreateRequest,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminLawOut:
    """Add a statutory law provision and automatically embed it via Modal `/embed`."""
    sb = _require_db()
    return create_admin_law(sb, payload=payload)


@router.patch("/laws/{law_id}", response_model=AdminLawOut)
def patch_admin_law(
    law_id: int,
    payload: AdminLawUpdateRequest,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> AdminLawOut:
    """Update a statutory law provision (re-embeds via Modal `/embed` on text edits)."""
    sb = _require_db()
    return update_admin_law(sb, law_id=law_id, payload=payload)


@router.delete("/laws/{law_id}")
def remove_admin_law(
    law_id: int,
    _admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict[str, object]:
    """Delete a statutory law provision from `rental_law_provisions`."""
    sb = _require_db()
    return delete_admin_law(sb, law_id=law_id)
