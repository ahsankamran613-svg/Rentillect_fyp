"""
Rentillect — Rent Ledger, Utility Handover, Renewal & Security Settlement Router
(Phase 6 / Module 7)

Exposes:
  - `GET  /api/v1/leases/{lease_id}/payments` (Landlord / Tenant)
  - `POST /api/v1/payments/{payment_id}/submit-proof` (Tenant)
  - `POST /api/v1/payments/{payment_id}/verify` (Landlord)
  - `GET  /api/v1/leases/{lease_id}/handovers` (Landlord / Tenant)
  - `POST /api/v1/leases/{lease_id}/handovers` (Landlord / Tenant)
  - `PATCH /api/v1/handovers/{handover_id}/confirm` (Counter-party)
  - `POST /api/v1/leases/{lease_id}/renew` (Landlord)
  - `GET  /api/v1/leases/{lease_id}/settlement` (Landlord / Tenant)
  - `POST /api/v1/leases/{lease_id}/settlement` (Landlord)
  - `PATCH /api/v1/settlements/{settlement_id}/respond` (Tenant / Landlord)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.lease import LeaseDetailOut
from app.models.payment import (
    HandoverType,
    LeaseHandoversResponse,
    LeasePaymentsResponse,
    LeaseRenewRequest,
    PaymentMethod,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
    RentPaymentOut,
    SecuritySettlementOut,
    SettlementCreateRequest,
    SettlementPreviewOut,
    SettlementRespondRequest,
    UtilityHandoverOut,
)
from app.models.profile import AuthenticatedUser
from app.services.payment_service import (
    confirm_utility_handover,
    create_or_update_security_settlement,
    get_security_settlement_preview,
    list_lease_payments,
    list_utility_handovers,
    record_utility_handover,
    renew_lease,
    respond_to_security_settlement,
    submit_payment_proof,
    verify_payment,
)

router = APIRouter(tags=["Rent Ledger, Handover & Security Settlement"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.get("/leases/{lease_id}/payments", response_model=LeasePaymentsResponse)
def get_lease_payments(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeasePaymentsResponse:
    """Return full monthly rent ledger with slip & statutory receipt signed URLs."""
    sb = _require_db()
    return list_lease_payments(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post("/payments/{payment_id}/submit-proof", response_model=RentPaymentOut)
async def post_submit_payment_proof(
    payment_id: str,
    payment_method: PaymentMethod = Form(...),
    transaction_ref: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(require_role("tenant")),
) -> RentPaymentOut:
    """Tenant uploads IBFT / Raast / EasyPaisa / Crossed Cheque proof slip."""
    sb = _require_db()
    file_bytes = await file.read()
    return submit_payment_proof(
        sb,
        payment_id=payment_id,
        tenant_id=current_user.id,
        payment_method=payment_method,
        transaction_ref=transaction_ref,
        file_bytes=file_bytes,
        filename=file.filename or "payment_slip.jpg",
        content_type=file.content_type,
        notes=notes,
    )


@router.post("/payments/{payment_id}/verify", response_model=PaymentVerifyResponse)
def post_verify_payment(
    payment_id: str,
    payload: PaymentVerifyRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> PaymentVerifyResponse:
    """Landlord approves payment (issuing Official Rent Receipt PDF) or rejects slip."""
    sb = _require_db()
    return verify_payment(
        sb,
        payment_id=payment_id,
        landlord_id=current_user.id,
        payload=payload,
    )


@router.get("/leases/{lease_id}/handovers", response_model=LeaseHandoversResponse)
def get_lease_handovers(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseHandoversResponse:
    """List move-in and move-out utility meter handovers for a lease."""
    sb = _require_db()
    return list_utility_handovers(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post(
    "/leases/{lease_id}/handovers",
    response_model=UtilityHandoverOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_lease_handover(
    lease_id: str,
    handover_type: HandoverType = Form(...),
    electricity_meter_reading: float | None = Form(default=None),
    gas_meter_reading: float | None = Form(default=None),
    pending_utility_dues: float = Form(default=0.0),
    property_condition_notes: str | None = Form(default=None),
    electricity_photo: UploadFile | None = File(default=None),
    gas_photo: UploadFile | None = File(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UtilityHandoverOut:
    """Record or update move-in / move-out electricity & gas meter readings and photos."""
    sb = _require_db()
    elec_tuple = None
    if electricity_photo is not None and electricity_photo.filename:
        elec_bytes = await electricity_photo.read()
        if elec_bytes:
            elec_tuple = (elec_bytes, electricity_photo.filename, electricity_photo.content_type)

    gas_tuple = None
    if gas_photo is not None and gas_photo.filename:
        gas_bytes = await gas_photo.read()
        if gas_bytes:
            gas_tuple = (gas_bytes, gas_photo.filename, gas_photo.content_type)

    return record_utility_handover(
        sb,
        lease_id=lease_id,
        caller_id=current_user.id,
        handover_type=handover_type,
        electricity_meter_reading=electricity_meter_reading,
        gas_meter_reading=gas_meter_reading,
        pending_utility_dues=pending_utility_dues,
        property_condition_notes=property_condition_notes,
        electricity_photo=elec_tuple,
        gas_photo=gas_tuple,
    )


@router.patch("/handovers/{handover_id}/confirm", response_model=UtilityHandoverOut)
def patch_confirm_handover(
    handover_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UtilityHandoverOut:
    """Counter-party confirms recorded utility meter readings."""
    sb = _require_db()
    return confirm_utility_handover(sb, handover_id=handover_id, caller_id=current_user.id)


@router.post(
    "/leases/{lease_id}/renew",
    response_model=LeaseDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def post_renew_lease(
    lease_id: str,
    payload: LeaseRenewRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> LeaseDetailOut:
    """Create a chained renewal lease draft with escalated rent."""
    sb = _require_db()
    return renew_lease(sb, lease_id=lease_id, landlord_id=current_user.id, payload=payload)


@router.get("/leases/{lease_id}/settlement", response_model=SettlementPreviewOut)
def get_lease_settlement(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SettlementPreviewOut:
    """Fetch live auto-computed deduction breakdown and any proposed settlement statement."""
    sb = _require_db()
    return get_security_settlement_preview(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post(
    "/leases/{lease_id}/settlement",
    response_model=SecuritySettlementOut,
    status_code=status.HTTP_201_CREATED,
)
def post_lease_settlement(
    lease_id: str,
    payload: SettlementCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> SecuritySettlementOut:
    """Compute security deposit settlement and generate downloadable Statement PDF."""
    sb = _require_db()
    return create_or_update_security_settlement(
        sb,
        lease_id=lease_id,
        landlord_id=current_user.id,
        payload=payload,
    )


@router.patch("/settlements/{settlement_id}/respond", response_model=SecuritySettlementOut)
def patch_respond_settlement(
    settlement_id: str,
    payload: SettlementRespondRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SecuritySettlementOut:
    """Tenant accepts/escalates a proposed settlement; Landlord marks it settled."""
    sb = _require_db()
    return respond_to_security_settlement(
        sb,
        settlement_id=settlement_id,
        caller_id=current_user.id,
        payload=payload,
    )
