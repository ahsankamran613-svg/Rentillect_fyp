"""
Rentillect — Autonomous Maintenance & Repair Agent Router (Phase 6 / Module 8)

Exposes:
  - `GET   /api/v1/leases/{lease_id}/tickets` (Landlord / Tenant)
  - `POST  /api/v1/leases/{lease_id}/tickets` (Tenant — executes 4-step AI Triage Agent)
  - `GET   /api/v1/leases/{lease_id}/vendors` (Landlord / Tenant — sector-ranked catalog)
  - `PATCH /api/v1/tickets/{ticket_id}/decision` (Landlord — approve/reject/progress/complete)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.maintenance import (
    MaintenanceCategory,
    MaintenanceTicketOut,
    TicketDecisionRequest,
    VendorOut,
)
from app.models.profile import AuthenticatedUser
from app.services.maintenance_agent import (
    create_maintenance_ticket,
    decide_maintenance_ticket,
    list_lease_city_vendors,
    list_lease_tickets,
)

router = APIRouter(tags=["Autonomous Maintenance Agent"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.get("/leases/{lease_id}/tickets", response_model=list[MaintenanceTicketOut])
def get_lease_tickets(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[MaintenanceTicketOut]:
    """List all maintenance tickets for a lease hydrated with vendors and photos."""
    sb = _require_db()
    return list_lease_tickets(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post(
    "/leases/{lease_id}/tickets",
    response_model=MaintenanceTicketOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_lease_ticket(
    lease_id: str,
    description: str = Form(...),
    photos: list[UploadFile] | None = File(default=None),
    current_user: AuthenticatedUser = Depends(require_role("tenant")),
) -> MaintenanceTicketOut:
    """Submit a repair complaint (English or Roman Urdu) and run Autonomous AI Triage."""
    sb = _require_db()
    photo_tuples: list[tuple[bytes, str, str | None]] = []
    for photo in photos or []:
        if photo.filename:
            raw = await photo.read()
            if raw:
                photo_tuples.append((raw, photo.filename, photo.content_type))

    return create_maintenance_ticket(
        sb,
        lease_id=lease_id,
        tenant_id=current_user.id,
        description=description,
        photos=photo_tuples,
    )


@router.get("/leases/{lease_id}/vendors", response_model=list[VendorOut])
def get_lease_vendors(
    lease_id: str,
    specialty: MaintenanceCategory | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[VendorOut]:
    """List verified local technicians in the property's city, ranked for its sector."""
    sb = _require_db()
    return list_lease_city_vendors(
        sb,
        lease_id=lease_id,
        caller_id=current_user.id,
        specialty=specialty,
    )


@router.patch("/tickets/{ticket_id}/decision", response_model=MaintenanceTicketOut)
def patch_ticket_decision(
    ticket_id: str,
    payload: TicketDecisionRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> MaintenanceTicketOut:
    """Landlord approves, assigns vendor, progresses, completes, or rejects a repair ticket."""
    sb = _require_db()
    return decide_maintenance_ticket(
        sb,
        ticket_id=ticket_id,
        landlord_id=current_user.id,
        payload=payload,
    )
