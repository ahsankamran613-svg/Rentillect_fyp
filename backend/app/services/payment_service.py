"""
Rentillect — Rent Ledger, Utility Handover, Renewal & Security Settlement Service
(Phase 6 / Module 7)

Implements the full operational tenancy financial lifecycle:
  1. Monthly Rent Ledger (`GET /leases/{id}/payments`), tenant IBFT / Raast /
     EasyPaisa / Crossed Cheque proof slip upload, and landlord verification with
     automated ReportLab Official Statutory Rent Receipt PDF generation.
  2. Joint `move_in` & `move_out` electricity/gas meter handovers with private
     meter photos and counter-party confirmation.
  3. Chained Lease Renewal (`parent_lease_id`) with configurable term and
     annual rent escalation.
  4. Automated Move-Out Security Deposit Settlement Calculator syncing unpaid
     rent, move-out utility dues, and Module 8 tenant-liable completed repairs,
     clamping `net_refundable` at PKR 0, generating a downloadable Settlement
     Statement PDF, and supporting Tenant acceptance / Dispute escalation /
     Landlord settlement completion.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import uuid

from dateutil.relativedelta import relativedelta
from fastapi import HTTPException, status
from supabase import Client

from app.models.lease import LeaseDetailOut
from app.models.payment import (
    HandoverType,
    LeaseHandoversResponse,
    LeasePaymentsResponse,
    LeaseRenewRequest,
    OtherDeductionItem,
    PaymentMethod,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
    RentPaymentOut,
    SecuritySettlementOut,
    SettlementCreateRequest,
    SettlementMaintenanceItem,
    SettlementPreviewOut,
    SettlementRespondRequest,
    UtilityHandoverOut,
)
from app.services.compliance_service import seed_compliance_checklist
from app.services.file_validation import (
    IMAGE_ONLY_MIMES,
    PDF_AND_IMAGE_MIMES,
    validate_uploaded_file,
)
from app.services.lease_service import (
    _fetch_party_profile,
    _fetch_property_summary,
    compute_duration_months,
    compute_lease_end_date,
    hydrate_lease_detail,
)
from app.services.pdf_generator import (
    generate_lease_draft_pdf,
    generate_rent_receipt_pdf,
    generate_security_settlement_pdf,
)
from app.services.vault_service import (
    LEASES_BUCKET,
    VAULT_BUCKET,
    _assert_lease_participant,
    create_signed_storage_url,
    create_signed_storage_urls,
    ensure_lease_chat_room,
    post_lease_chat_event,
)

MAX_PROOF_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_PROOF_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_PHOTO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


# ---------------------------------------------------------------------------
# Pure Domain Logic Helpers (Directly Unit-Testable / Parameterized)
# ---------------------------------------------------------------------------
def validate_payment_transition(current_status: str, action: str) -> str:
    """Validate rent payment state transitions and return the target status.

    Allowed transitions:
      - `submit_proof`: `unpaid` | `overdue` -> `pending_verification`
      - `approve`:      `pending_verification` -> `paid`
      - `reject`:       `pending_verification` -> `unpaid`
    """
    if action == "submit_proof":
        if current_status in ("unpaid", "overdue"):
            return "pending_verification"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit payment proof when payment status is '{current_status}'.",
        )
    if action == "approve":
        if current_status == "pending_verification":
            return "paid"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only payments awaiting verification can be approved (current: '{current_status}').",
        )
    if action == "reject":
        if current_status == "pending_verification":
            return "unpaid"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only payments awaiting verification can be rejected (current: '{current_status}').",
        )
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=f"Unsupported payment transition action '{action}'.",
    )


def compute_settlement_totals(
    *,
    held_deposit: float,
    unpaid_rent: float,
    utility_dues: float,
    maintenance_deduction: float,
    other_deductions: list[OtherDeductionItem] | list[dict[str, Any]],
) -> dict[str, float]:
    """Compute exact Security Deposit settlement figures with zero-floor clamping.

    Formula:
      `total_deductions = unpaid_rent + utility_dues + maintenance_deduction + sum(other)`
      `net_refundable   = MAX(0, held_deposit - total_deductions)`
      `shortfall_amount = MAX(0, total_deductions - held_deposit)`
    """
    held = max(0.0, round(float(held_deposit), 2))
    unpaid = max(0.0, round(float(unpaid_rent), 2))
    utilities = max(0.0, round(float(utility_dues), 2))
    maintenance = max(0.0, round(float(maintenance_deduction), 2))
    other_total = 0.0
    for item in other_deductions:
        amt = item.amount if isinstance(item, OtherDeductionItem) else float(item.get("amount", 0) or 0)
        other_total += max(0.0, float(amt))
    other_total = round(other_total, 2)

    total_deductions = round(unpaid + utilities + maintenance + other_total, 2)
    net_refundable = max(0.0, round(held - total_deductions, 2))
    shortfall_amount = max(0.0, round(total_deductions - held, 2))
    return {
        "held_deposit": held,
        "unpaid_rent_deduction": unpaid,
        "utility_dues_deduction": utilities,
        "maintenance_deduction": maintenance,
        "other_deductions_total": other_total,
        "total_deductions": total_deductions,
        "net_refundable": net_refundable,
        "shortfall_amount": shortfall_amount,
    }


def _period_label(period_month: int, period_year: int) -> str:
    month_name = calendar.month_name[max(1, min(12, int(period_month)))]
    return f"{month_name} {period_year}"


def _upload_private_file(
    sb: Client,
    *,
    bucket: str,
    storage_path_prefix: str,
    file_bytes: bytes,
    filename: str,
    allowed_exts: set[str],
    content_type: str | None = None,  # noqa: ARG001
) -> str:
    allowed_mimes = PDF_AND_IMAGE_MIMES if ".pdf" in allowed_exts else IMAGE_ONLY_MIMES
    mime, ext = validate_uploaded_file(
        file_bytes,
        filename=filename,
        allowed_mimes=allowed_mimes,
        max_bytes=MAX_PROOF_FILE_BYTES,
        label="Uploaded file",
    )
    storage_path = f"{storage_path_prefix}{ext}"
    sb.storage.from_(bucket).upload(
        path=storage_path,
        file=file_bytes,
        file_options={"content-type": mime, "upsert": "true"},
    )
    return storage_path


def _vault_doc_signed_url(sb: Client, doc_id: str | None) -> str | None:
    if not doc_id:
        return None
    rows = (
        sb.table("vault_documents")
        .select("storage_path")
        .eq("id", doc_id)
        .limit(1)
        .execute()
    ).data or []
    if not rows:
        return None
    return create_signed_storage_url(sb, VAULT_BUCKET, str(rows[0]["storage_path"]))


def _hydrate_payment(
    sb: Client,
    row: dict[str, Any],
    *,
    today: date,
    receipt_paths_by_doc_id: dict[str, str] | None = None,
    signed_urls: dict[str, str] | None = None,
) -> RentPaymentOut:
    due_str = str(row["due_date"])[:10]
    try:
        due_dt = date.fromisoformat(due_str)
    except ValueError:
        due_dt = today
    pay_status = str(row["status"])
    is_past_due = pay_status in ("unpaid", "overdue") and due_dt < today

    proof_path = row.get("proof_slip_path")
    receipt_doc_id = str(row["receipt_document_id"]) if row.get("receipt_document_id") else None

    if signed_urls is not None:
        proof_url = signed_urls.get(str(proof_path)) if proof_path else None
        receipt_path = (receipt_paths_by_doc_id or {}).get(receipt_doc_id or "")
        receipt_url = signed_urls.get(receipt_path) if receipt_path else None
    else:
        proof_url = create_signed_storage_url(sb, VAULT_BUCKET, proof_path)
        receipt_url = _vault_doc_signed_url(sb, receipt_doc_id)

    return RentPaymentOut(
        id=str(row["id"]),
        lease_id=str(row["lease_id"]),
        period_month=int(row["period_month"]),
        period_year=int(row["period_year"]),
        due_date=due_str,
        amount=float(row["amount"]),
        status=pay_status,  # type: ignore[arg-type]
        is_past_due=is_past_due,
        payment_method=row.get("payment_method"),
        transaction_ref=row.get("transaction_ref"),
        proof_slip_path=proof_path,
        proof_slip_url=proof_url,
        receipt_document_id=receipt_doc_id,
        receipt_pdf_url=receipt_url,
        submitted_at=str(row["submitted_at"]) if row.get("submitted_at") else None,
        verified_by=str(row["verified_by"]) if row.get("verified_by") else None,
        verified_at=str(row["verified_at"]) if row.get("verified_at") else None,
        notes=row.get("notes"),
    )


# ---------------------------------------------------------------------------
# 1. Rent Ledger, Slip Upload & Statutory Receipt Issuance
# ---------------------------------------------------------------------------
def list_lease_payments(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
) -> LeasePaymentsResponse:
    """Return full monthly rent ledger for an authorized landlord or tenant."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    rows = (
        sb.table("rent_payments")
        .select("*")
        .eq("lease_id", lease_id)
        .order("period_year")
        .order("period_month")
        .execute()
    ).data or []

    receipt_doc_ids = list(
        {str(r["receipt_document_id"]) for r in rows if r.get("receipt_document_id")}
    )
    receipt_paths_by_doc_id: dict[str, str] = {}
    if receipt_doc_ids:
        v_rows = (
            sb.table("vault_documents")
            .select("id,storage_path")
            .in_("id", receipt_doc_ids)
            .execute()
        ).data or []
        receipt_paths_by_doc_id = {
            str(v["id"]): str(v["storage_path"])
            for v in v_rows
            if v.get("storage_path")
        }

    all_paths: list[str | None] = [
        *[str(r["proof_slip_path"]) for r in rows if r.get("proof_slip_path")],
        *list(receipt_paths_by_doc_id.values()),
    ]
    signed_urls = create_signed_storage_urls(sb, VAULT_BUCKET, all_paths)

    today = date.today()
    payments = [
        _hydrate_payment(
            sb,
            r,
            today=today,
            receipt_paths_by_doc_id=receipt_paths_by_doc_id,
            signed_urls=signed_urls,
        )
        for r in rows
    ]

    total_expected = round(sum(p.amount for p in payments if p.status != "waived"), 2)
    total_paid = round(sum(p.amount for p in payments if p.status == "paid"), 2)
    total_pending = round(sum(p.amount for p in payments if p.status == "pending_verification"), 2)
    total_unpaid = round(sum(p.amount for p in payments if p.status in ("unpaid", "overdue")), 2)
    paid_count = sum(1 for p in payments if p.status == "paid")

    return LeasePaymentsResponse(
        lease_id=lease_id,
        monthly_rent=float(lease["monthly_rent"]),
        total_expected=total_expected,
        total_paid=total_paid,
        total_pending_verification=total_pending,
        total_unpaid=total_unpaid,
        paid_count=paid_count,
        total_count=len(payments),
        payments=payments,
    )


def submit_payment_proof(
    sb: Client,
    *,
    payment_id: str,
    tenant_id: str,
    payment_method: PaymentMethod,
    transaction_ref: str | None,
    file_bytes: bytes,
    filename: str,
    content_type: str | None = None,
    notes: str | None = None,
) -> RentPaymentOut:
    """Tenant uploads IBFT / Raast / EasyPaisa / Crossed Cheque proof slip."""
    p_res = sb.table("rent_payments").select("*").eq("id", payment_id).limit(1).execute()
    if not p_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rent payment record not found.")
    payment = p_res.data[0]
    lease_id = str(payment["lease_id"])
    lease = _assert_lease_participant(sb, lease_id, tenant_id)

    if str(lease["tenant_id"]) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease tenant can submit rent payment proof.",
        )

    next_status = validate_payment_transition(str(payment["status"]), "submit_proof")
    clean_ref = (transaction_ref or "").strip() or None
    if payment_method in ("ibft", "raast", "easypaisa_jazzcash", "crossed_cheque", "govt_treasury_direct") and not clean_ref:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Transaction, cheque, or AGPR/Treasury voucher reference number is required for non-cash payments.",
        )

    storage_path = _upload_private_file(
        sb,
        bucket=VAULT_BUCKET,
        storage_path_prefix=f"{lease_id}/slips/{payment_id}_{uuid.uuid4().hex[:8]}",
        file_bytes=file_bytes,
        filename=filename or "slip.jpg",
        allowed_exts=ALLOWED_PROOF_EXTENSIONS,
        content_type=content_type,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    updates = {
        "status": next_status,
        "payment_method": payment_method,
        "transaction_ref": clean_ref,
        "proof_slip_path": storage_path,
        "submitted_at": now_iso,
        "notes": (notes or "").strip() or None,
    }
    lock_res = (
        sb.table("rent_payments")
        .update(updates)
        .eq("id", payment_id)
        .eq("status", str(payment["status"]))
        .execute()
    )
    if not lock_res.data:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment status changed concurrently. Please reload and try again.",
        )
    updated_row = {**payment, **updates}

    label = _period_label(int(payment["period_month"]), int(payment["period_year"]))
    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=tenant_id,
        message_type="payment_card",
        content=f"Rent proof submitted for {label} ({payment_method.upper()}, Ref: {clean_ref or 'Slip attached'}).",
        action_payload={
            "payment_id": payment_id,
            "lease_id": lease_id,
            "period_label": label,
            "amount": float(payment["amount"]),
            "status": next_status,
            "payment_method": payment_method,
            "transaction_ref": clean_ref,
        },
    )

    return _hydrate_payment(sb, updated_row, today=date.today())


def verify_payment(
    sb: Client,
    *,
    payment_id: str,
    landlord_id: str,
    payload: PaymentVerifyRequest,
) -> PaymentVerifyResponse:
    """Landlord approves (generating Official Rent Receipt PDF) or rejects rent proof."""
    p_res = sb.table("rent_payments").select("*").eq("id", payment_id).limit(1).execute()
    if not p_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rent payment record not found.")
    payment = p_res.data[0]
    lease_id = str(payment["lease_id"])
    lease = _assert_lease_participant(sb, lease_id, landlord_id)

    if str(lease["landlord_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease landlord can verify rent payments.",
        )

    next_status = validate_payment_transition(str(payment["status"]), payload.action)
    now_iso = datetime.now(timezone.utc).isoformat()
    label = _period_label(int(payment["period_month"]), int(payment["period_year"]))
    clean_notes = (payload.notes or "").strip() or None

    receipt_doc_id: str | None = None
    receipt_pdf_url: str | None = None

    if payload.action == "approve":
        # Optimistic concurrency lock: claim `pending_verification -> paid` BEFORE generating PDF/chat
        updates: dict[str, Any] = {
            "status": next_status,
            "verified_by": landlord_id,
            "verified_at": now_iso,
            "notes": clean_notes,
        }
        lock_res = (
            sb.table("rent_payments")
            .update(updates)
            .eq("id", payment_id)
            .eq("status", "pending_verification")
            .execute()
        )
        if not lock_res.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This payment was already verified or modified concurrently.",
            )

        landlord_profile = _fetch_party_profile(sb, str(lease["landlord_id"]))
        tenant_profile = _fetch_party_profile(sb, str(lease["tenant_id"]))
        _, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))
        receipt_number = f"RCP-{lease_id[:6].upper()}-{payment['period_year']}{int(payment['period_month']):02d}"

        pdf_bytes = generate_rent_receipt_pdf(
            receipt_number=receipt_number,
            lease_id=lease_id,
            jurisdiction=str(lease["jurisdiction"]),
            period_label=label,
            due_date=str(payment["due_date"])[:10],
            amount=float(payment["amount"]),
            payment_method=payment.get("payment_method"),
            transaction_ref=payment.get("transaction_ref"),
            submitted_at=payment.get("submitted_at"),
            verified_at=now_iso,
            landlord=landlord_profile,
            tenant=tenant_profile,
            prop=prop_summary.model_dump(),
            notes=clean_notes,
        )

        receipt_path = f"{lease_id}/receipts/rent_receipt_{payment['period_year']}_{int(payment['period_month']):02d}.pdf"
        sb.storage.from_(VAULT_BUCKET).upload(
            path=receipt_path,
            file=pdf_bytes,
            file_options={"content-type": "application/pdf", "upsert": "true"},
        )

        vault_record = {
            "lease_id": lease_id,
            "uploaded_by": landlord_id,
            "category": "rent_receipt",
            "title": f"Official Rent Receipt — {label}",
            "storage_path": receipt_path,
            "metadata": {
                "receipt_number": receipt_number,
                "payment_id": payment_id,
                "amount": float(payment["amount"]),
                "transaction_ref": payment.get("transaction_ref"),
                "auto_generated": True,
            },
        }
        v_res = sb.table("vault_documents").insert(vault_record).execute()
        receipt_doc_id = str((v_res.data or [{"id": str(uuid.uuid4())}])[0]["id"])
        receipt_pdf_url = create_signed_storage_url(sb, VAULT_BUCKET, receipt_path)

        updates["receipt_document_id"] = receipt_doc_id
        sb.table("rent_payments").update({"receipt_document_id": receipt_doc_id}).eq("id", payment_id).execute()
        chat_content = (
            f"Rent payment verified for {label} ({receipt_number}). Official Statutory Rent Receipt issued."
        )
    else:
        if not clean_notes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Please provide a short reason when rejecting a payment slip.",
            )
        updates = {
            "status": next_status,
            "verified_by": None,
            "verified_at": None,
            "notes": clean_notes,
        }
        lock_res = (
            sb.table("rent_payments")
            .update(updates)
            .eq("id", payment_id)
            .eq("status", "pending_verification")
            .execute()
        )
        if not lock_res.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This payment was already verified or modified concurrently.",
            )
        chat_content = f"Rent slip for {label} returned as unpaid: {clean_notes}"

    updated_row = {**payment, **updates}

    chat_msg_id = post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=landlord_id,
        message_type="payment_card",
        content=chat_content,
        action_payload={
            "payment_id": payment_id,
            "lease_id": lease_id,
            "period_label": label,
            "amount": float(payment["amount"]),
            "status": next_status,
            "receipt_document_id": receipt_doc_id,
            "notes": clean_notes,
        },
    )

    hydrated = _hydrate_payment(sb, updated_row, today=date.today())
    if receipt_pdf_url and not hydrated.receipt_pdf_url:
        hydrated = hydrated.model_copy(update={"receipt_pdf_url": receipt_pdf_url})

    return PaymentVerifyResponse(
        payment=hydrated,
        receipt_document_id=receipt_doc_id,
        receipt_pdf_url=receipt_pdf_url or hydrated.receipt_pdf_url,
        chat_message_id=chat_msg_id,
    )


# ---------------------------------------------------------------------------
# 2. Utility Meter Handovers (`move_in` / `move_out`)
# ---------------------------------------------------------------------------
def _hydrate_handover(
    sb: Client,
    row: dict[str, Any],
    *,
    profiles_by_id: dict[str, dict[str, Any]] | None = None,
    signed_urls: dict[str, str] | None = None,
) -> UtilityHandoverOut:
    rec_id = str(row["recorded_by"])
    conf_id = str(row["confirmed_by"]) if row.get("confirmed_by") else None
    rec_profile = (
        profiles_by_id.get(rec_id, {"id": rec_id, "full_name": "Unknown User"})
        if profiles_by_id is not None
        else _fetch_party_profile(sb, rec_id)
    )
    conf_profile = (
        (
            profiles_by_id.get(conf_id)
            if profiles_by_id is not None
            else _fetch_party_profile(sb, conf_id)
        )
        if conf_id
        else None
    )
    elec_path = row.get("electricity_photo_path")
    gas_path = row.get("gas_photo_path")
    elec_url = (
        (signed_urls.get(str(elec_path)) if elec_path else None)
        if signed_urls is not None
        else create_signed_storage_url(sb, VAULT_BUCKET, elec_path)
    )
    gas_url = (
        (signed_urls.get(str(gas_path)) if gas_path else None)
        if signed_urls is not None
        else create_signed_storage_url(sb, VAULT_BUCKET, gas_path)
    )
    return UtilityHandoverOut(
        id=str(row["id"]),
        lease_id=str(row["lease_id"]),
        handover_type=row["handover_type"],
        electricity_meter_reading=(
            float(row["electricity_meter_reading"])
            if row.get("electricity_meter_reading") is not None
            else None
        ),
        electricity_photo_path=elec_path,
        electricity_photo_url=elec_url,
        gas_meter_reading=(
            float(row["gas_meter_reading"])
            if row.get("gas_meter_reading") is not None
            else None
        ),
        gas_photo_path=gas_path,
        gas_photo_url=gas_url,
        pending_utility_dues=float(row.get("pending_utility_dues") or 0),
        property_condition_notes=row.get("property_condition_notes"),
        recorded_by=rec_id,
        recorded_by_name=rec_profile.get("full_name"),
        confirmed_by=conf_id,
        confirmed_by_name=conf_profile.get("full_name") if conf_profile else None,
        confirmed_at=str(row["confirmed_at"]) if row.get("confirmed_at") else None,
        created_at=str(row["created_at"]) if row.get("created_at") else None,
    )


def list_utility_handovers(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
) -> LeaseHandoversResponse:
    """Return paired move-in and move-out meter records + consumption deltas."""
    from app.cache import run_parallel

    _assert_lease_participant(sb, lease_id, caller_id)
    rows = (
        sb.table("utility_handovers")
        .select("*")
        .eq("lease_id", lease_id)
        .execute()
    ).data or []

    user_ids = list(
        {
            uid
            for row in rows
            for uid in (str(row.get("recorded_by") or ""), str(row.get("confirmed_by") or ""))
            if uid
        }
    )
    photo_paths: list[str | None] = [
        p
        for row in rows
        for p in (row.get("electricity_photo_path"), row.get("gas_photo_path"))
        if p
    ]

    prof_rows, signed_urls = run_parallel(
        lambda: (
            sb.table("profiles")
            .select("id,full_name")
            .in_("id", user_ids)
            .execute()
            .data
            or []
        )
        if user_ids
        else [],
        lambda: create_signed_storage_urls(sb, VAULT_BUCKET, photo_paths) if photo_paths else {},
    )
    profiles_by_id = {str(p["id"]): dict(p) for p in prof_rows}

    move_in: UtilityHandoverOut | None = None
    move_out: UtilityHandoverOut | None = None
    for row in rows:
        hydrated = _hydrate_handover(
            sb,
            row,
            profiles_by_id=profiles_by_id,
            signed_urls=signed_urls,
        )
        if hydrated.handover_type == "move_in":
            move_in = hydrated
        elif hydrated.handover_type == "move_out":
            move_out = hydrated

    elec_delta = None
    if (
        move_in
        and move_out
        and move_in.electricity_meter_reading is not None
        and move_out.electricity_meter_reading is not None
    ):
        elec_delta = round(
            max(0.0, move_out.electricity_meter_reading - move_in.electricity_meter_reading), 2
        )

    gas_delta = None
    if (
        move_in
        and move_out
        and move_in.gas_meter_reading is not None
        and move_out.gas_meter_reading is not None
    ):
        gas_delta = round(max(0.0, move_out.gas_meter_reading - move_in.gas_meter_reading), 2)

    return LeaseHandoversResponse(
        lease_id=lease_id,
        move_in=move_in,
        move_out=move_out,
        electricity_units_consumed=elec_delta,
        gas_units_consumed=gas_delta,
    )


def record_utility_handover(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    handover_type: HandoverType,
    electricity_meter_reading: float | None,
    gas_meter_reading: float | None,
    pending_utility_dues: float,
    property_condition_notes: str | None,
    electricity_photo: tuple[bytes, str, str | None] | None = None,
    gas_photo: tuple[bytes, str, str | None] | None = None,
) -> UtilityHandoverOut:
    """Record or update a `move_in` or `move_out` electricity & gas meter handover."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)

    if electricity_meter_reading is None and gas_meter_reading is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Enter at least one electricity or gas meter reading.",
        )
    if (electricity_meter_reading is not None and electricity_meter_reading < 0) or (
        gas_meter_reading is not None and gas_meter_reading < 0
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Meter readings cannot be negative.",
        )
    if pending_utility_dues < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Pending utility dues cannot be negative.",
        )

    existing_rows = (
        sb.table("utility_handovers")
        .select("*")
        .eq("lease_id", lease_id)
        .eq("handover_type", handover_type)
        .limit(1)
        .execute()
    ).data or []
    existing = existing_rows[0] if existing_rows else None
    if existing and existing.get("confirmed_at"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"This {handover_type.replace('_', '-')} utility handover has already been "
                "confirmed by both parties and cannot be overwritten."
            ),
        )

    elec_path = existing.get("electricity_photo_path") if existing else None
    if electricity_photo and electricity_photo[0]:
        f_bytes, f_name, f_mime = electricity_photo
        elec_path = _upload_private_file(
            sb,
            bucket=VAULT_BUCKET,
            storage_path_prefix=f"{lease_id}/handovers/{handover_type}_electricity_{uuid.uuid4().hex[:8]}",
            file_bytes=f_bytes,
            filename=f_name or "electricity.jpg",
            allowed_exts=ALLOWED_PHOTO_EXTENSIONS,
            content_type=f_mime,
        )
        sb.table("vault_documents").insert(
            {
                "lease_id": lease_id,
                "uploaded_by": caller_id,
                "category": "utility_handover_photo",
                "title": f"{handover_type.replace('_', ' ').title()} Electricity Meter Photo",
                "storage_path": elec_path,
                "metadata": {"handover_type": handover_type, "meter": "electricity"},
            }
        ).execute()

    gas_path = existing.get("gas_photo_path") if existing else None
    if gas_photo and gas_photo[0]:
        f_bytes, f_name, f_mime = gas_photo
        gas_path = _upload_private_file(
            sb,
            bucket=VAULT_BUCKET,
            storage_path_prefix=f"{lease_id}/handovers/{handover_type}_gas_{uuid.uuid4().hex[:8]}",
            file_bytes=f_bytes,
            filename=f_name or "gas.jpg",
            allowed_exts=ALLOWED_PHOTO_EXTENSIONS,
            content_type=f_mime,
        )
        sb.table("vault_documents").insert(
            {
                "lease_id": lease_id,
                "uploaded_by": caller_id,
                "category": "utility_handover_photo",
                "title": f"{handover_type.replace('_', ' ').title()} Gas Meter Photo",
                "storage_path": gas_path,
                "metadata": {"handover_type": handover_type, "meter": "gas"},
            }
        ).execute()

    record: dict[str, Any] = {
        "lease_id": lease_id,
        "handover_type": handover_type,
        "electricity_meter_reading": electricity_meter_reading,
        "electricity_photo_path": elec_path,
        "gas_meter_reading": gas_meter_reading,
        "gas_photo_path": gas_path,
        "pending_utility_dues": round(float(pending_utility_dues), 2),
        "property_condition_notes": (property_condition_notes or "").strip() or None,
        "recorded_by": caller_id,
        "confirmed_by": None,
        "confirmed_at": None,
    }

    if existing:
        sb.table("utility_handovers").update(record).eq("id", existing["id"]).execute()
        saved_row = {**existing, **record}
    else:
        ins = sb.table("utility_handovers").insert(record).execute()
        saved_row = (ins.data or [{**record, "id": str(uuid.uuid4())}])[0]

    label = "Move-In" if handover_type == "move_in" else "Move-Out"
    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=caller_id,
        message_type="system_event",
        content=f"{label} utility meter readings recorded. Counter-party confirmation requested.",
        action_payload={
            "lease_id": lease_id,
            "handover_id": str(saved_row["id"]),
            "handover_type": handover_type,
        },
    )

    return _hydrate_handover(sb, saved_row)


def confirm_utility_handover(
    sb: Client,
    *,
    handover_id: str,
    caller_id: str,
) -> UtilityHandoverOut:
    """Allow the counter-party (non-recorder) to formally confirm meter readings."""
    h_res = sb.table("utility_handovers").select("*").eq("id", handover_id).limit(1).execute()
    if not h_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utility handover record not found.")
    handover = h_res.data[0]
    lease = _assert_lease_participant(sb, str(handover["lease_id"]), caller_id)

    if str(handover["recorded_by"]) == str(caller_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The party who recorded the meter readings cannot self-confirm them.",
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    updates = {"confirmed_by": caller_id, "confirmed_at": now_iso}
    sb.table("utility_handovers").update(updates).eq("id", handover_id).execute()
    updated_row = {**handover, **updates}

    # Auto-sync the statutory Move-In Meter Readings compliance step when confirmed
    if handover["handover_type"] == "move_in":
        try:
            meter_steps = (
                sb.table("compliance_checklists")
                .select("id,is_completed")
                .eq("lease_id", str(handover["lease_id"]))
                .eq("step_key", "move_in_meters")
                .execute()
            ).data or []
            for step in meter_steps:
                if not step.get("is_completed"):
                    sb.table("compliance_checklists").update(
                        {
                            "is_completed": True,
                            "completed_by": caller_id,
                            "completed_at": now_iso,
                        }
                    ).eq("id", step["id"]).execute()
        except Exception:
            pass

    label = "Move-In" if handover["handover_type"] == "move_in" else "Move-Out"
    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=caller_id,
        message_type="system_event",
        content=f"{label} utility meter readings jointly confirmed by both parties.",
        action_payload={
            "lease_id": str(handover["lease_id"]),
            "handover_id": handover_id,
            "handover_type": handover["handover_type"],
            "confirmed": True,
        },
    )

    return _hydrate_handover(sb, updated_row)


# ---------------------------------------------------------------------------
# 3. Chained Lease Renewal with Escalation
# ---------------------------------------------------------------------------
def renew_lease(
    sb: Client,
    *,
    lease_id: str,
    landlord_id: str,
    payload: LeaseRenewRequest,
) -> LeaseDetailOut:
    """Create a chained renewal draft lease (`parent_lease_id = old_lease.id`)."""
    old_lease = _assert_lease_participant(sb, lease_id, landlord_id)
    if str(old_lease["landlord_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease landlord can initiate a renewal lease.",
        )
    if str(old_lease["status"]) not in ("active", "expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only active or expired leases can be renewed (current status: '{old_lease['status']}').",
        )

    old_start = date.fromisoformat(str(old_lease["start_date"])[:10])
    old_end = date.fromisoformat(str(old_lease["end_date"])[:10])
    prior_duration = compute_duration_months(old_start, old_end)

    duration_months = payload.duration_months or prior_duration or 11
    raw_old_inc = old_lease.get("annual_increment_pct")
    increment_pct = (
        payload.annual_increment_pct
        if payload.annual_increment_pct is not None
        else (10.0 if raw_old_inc is None else float(raw_old_inc))
    )
    new_monthly_rent = round(float(old_lease["monthly_rent"]) * (1.0 + increment_pct / 100.0), 2)
    is_inclusive_term = (old_start + relativedelta(months=prior_duration)) == (
        old_end + timedelta(days=1)
    )
    default_new_start = (old_end + timedelta(days=1)) if is_inclusive_term else old_end
    new_start = payload.start_date or default_new_start
    raw_new_end = compute_lease_end_date(new_start, duration_months)
    new_end = (raw_new_end - timedelta(days=1)) if is_inclusive_term else raw_new_end
    due_day = payload.payment_due_day or int(old_lease.get("payment_due_day") or 5)
    notice_days = payload.notice_period_days or int(old_lease.get("notice_period_days") or 30)

    # Insert the child `draft` lease BEFORE marking parent `renewed` so any DB
    # failure never orphans the parent lease (`idx_one_active_lease_per_property`
    # only constrains `status = 'active'`).
    new_lease_record = {
        "property_id": str(old_lease["property_id"]),
        "application_id": None,  # `application_id` is UNIQUE on `leases`; renewals chain via `parent_lease_id`
        "landlord_id": str(old_lease["landlord_id"]),
        "tenant_id": str(old_lease["tenant_id"]),
        "parent_lease_id": lease_id,
        "jurisdiction": str(old_lease["jurisdiction"]),
        "status": "draft",
        "start_date": new_start.isoformat(),
        "end_date": new_end.isoformat(),
        "monthly_rent": new_monthly_rent,
        "security_deposit": float(old_lease["security_deposit"]),
        "advance_rent": 0.0,
        "annual_increment_pct": increment_pct,
        "payment_due_day": due_day,
        "notice_period_days": notice_days,
        "is_govt_hiring": bool(old_lease.get("is_govt_hiring")),
    }
    inserted = sb.table("leases").insert(new_lease_record).execute()
    new_lease_row = (inserted.data or [{**new_lease_record, "id": str(uuid.uuid4())}])[0]
    new_lease_id = str(new_lease_row["id"])

    parent_lock = (
        sb.table("leases")
        .update({"status": "renewed"})
        .eq("id", lease_id)
        .eq("status", str(old_lease["status"]))
        .execute()
    )
    if not parent_lock.data:
        # Roll back newly inserted draft if parent was renewed concurrently
        sb.table("leases").delete().eq("id", new_lease_id).execute()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This lease was already renewed or modified concurrently.",
        )

    # Seed jurisdiction compliance checklist for the renewed term
    seed_compliance_checklist(
        sb,
        lease_id=new_lease_id,
        jurisdiction=str(old_lease["jurisdiction"]),
        duration_months=duration_months,
        is_govt_hiring=bool(old_lease.get("is_govt_hiring")),
    )

    ensure_lease_chat_room(
        sb,
        property_id=str(old_lease["property_id"]),
        lease_id=new_lease_id,
        landlord_id=str(old_lease["landlord_id"]),
        tenant_id=str(old_lease["tenant_id"]),
    )

    # Carry over original witnesses if the parent lease originated from an application
    guarantors: list[dict[str, Any]] = []
    if old_lease.get("application_id"):
        app_rows = (
            sb.table("applications")
            .select("guarantors")
            .eq("id", old_lease["application_id"])
            .limit(1)
            .execute()
        ).data or []
        if app_rows and app_rows[0].get("guarantors"):
            guarantors = app_rows[0]["guarantors"]

    landlord_profile = _fetch_party_profile(sb, str(old_lease["landlord_id"]))
    tenant_profile = _fetch_party_profile(sb, str(old_lease["tenant_id"]))
    _, prop_summary = _fetch_property_summary(sb, str(old_lease["property_id"]))

    pdf_bytes = generate_lease_draft_pdf(
        lease_id=new_lease_id,
        jurisdiction=str(old_lease["jurisdiction"]),
        duration_months=duration_months,
        start_date=new_start,
        end_date=new_end,
        monthly_rent=new_monthly_rent,
        security_deposit=float(old_lease["security_deposit"]),
        advance_rent=0.0,
        annual_increment_pct=increment_pct,
        payment_due_day=due_day,
        notice_period_days=notice_days,
        landlord=landlord_profile,
        tenant=tenant_profile,
        prop=prop_summary.model_dump(),
        guarantors=guarantors,
    )

    draft_path = f"{new_lease_id}/draft_lease_{duration_months}m_renewal.pdf"
    sb.storage.from_(LEASES_BUCKET).upload(
        path=draft_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    sb.table("leases").update({"draft_pdf_path": draft_path}).eq("id", new_lease_id).execute()
    new_lease_row["draft_pdf_path"] = draft_path

    vault_path = f"{new_lease_id}/renewal_lease_draft_{duration_months}m.pdf"
    sb.storage.from_(VAULT_BUCKET).upload(
        path=vault_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    sb.table("vault_documents").insert(
        {
            "lease_id": new_lease_id,
            "uploaded_by": landlord_id,
            "category": "kiraya_nama_draft",
            "title": f"{duration_months}-Month Renewal Lease Draft (+{increment_pct:.1f}%)",
            "storage_path": vault_path,
            "metadata": {
                "parent_lease_id": lease_id,
                "duration_months": duration_months,
                "annual_increment_pct": increment_pct,
                "auto_generated": True,
            },
        }
    ).execute()

    post_lease_chat_event(
        sb,
        lease=new_lease_row,
        sender_id=landlord_id,
        message_type="system_event",
        content=(
            f"Renewal lease drafted for {duration_months} months at PKR {new_monthly_rent:,.0f}/mo "
            f"(+{increment_pct:.1f}% increment)."
        ),
        action_payload={
            "lease_id": new_lease_id,
            "parent_lease_id": lease_id,
            "monthly_rent": new_monthly_rent,
        },
    )

    return hydrate_lease_detail(sb, new_lease_row, caller_id=landlord_id)


# ---------------------------------------------------------------------------
# 4. Security Deposit Settlement Calculator + Live M8 Sync
# ---------------------------------------------------------------------------
def _collect_live_deductions(sb: Client, lease: dict[str, Any]) -> dict[str, Any]:
    """Read overdue/past-due unpaid rent, move-out utility dues, and tenant-liable completed repairs.

    Future scheduled rent months (`due_date > today`) and slips currently
    `pending_verification` are excluded so an active tenant in good standing
    is never shown fabricated debt for upcoming months.
    """
    lease_id = str(lease["id"])

    payment_rows = (
        sb.table("rent_payments")
        .select("amount,status,due_date")
        .eq("lease_id", lease_id)
        .execute()
    ).data or []
    today = date.today()
    unpaid_rows: list[dict[str, Any]] = []
    for r in payment_rows:
        st = str(r.get("status") or "")
        if st in ("paid", "waived", "pending_verification"):
            continue
        if st == "overdue":
            unpaid_rows.append(r)
            continue
        due_raw = r.get("due_date")
        if due_raw:
            try:
                due_dt = date.fromisoformat(str(due_raw)[:10])
            except ValueError:
                due_dt = today
            if due_dt <= today:
                unpaid_rows.append(r)
        else:
            unpaid_rows.append(r)
    unpaid_rent = round(sum(float(r.get("amount") or 0) for r in unpaid_rows), 2)

    handover_rows = (
        sb.table("utility_handovers")
        .select("handover_type,pending_utility_dues")
        .eq("lease_id", lease_id)
        .eq("handover_type", "move_out")
        .limit(1)
        .execute()
    ).data or []
    has_move_out = len(handover_rows) > 0
    utility_dues = (
        round(float(handover_rows[0].get("pending_utility_dues") or 0), 2) if has_move_out else 0.0
    )

    ticket_rows = (
        sb.table("maintenance_tickets")
        .select("id,description,category,actual_cost,status,deduct_from_security")
        .eq("lease_id", lease_id)
        .eq("status", "completed")
        .eq("deduct_from_security", True)
        .execute()
    ).data or []

    maintenance_items: list[SettlementMaintenanceItem] = []
    maintenance_total = 0.0
    for t in ticket_rows:
        cost = round(max(0.0, float(t.get("actual_cost") or 0)), 2)
        maintenance_total += cost
        maintenance_items.append(
            SettlementMaintenanceItem(
                ticket_id=str(t["id"]),
                description=str(t.get("description") or "Completed tenant-liable repair"),
                category=t.get("category"),
                actual_cost=cost,
            )
        )
    maintenance_total = round(maintenance_total, 2)

    return {
        "held_deposit": round(float(lease.get("security_deposit") or 0), 2),
        "unpaid_rent": unpaid_rent,
        "unpaid_periods_count": len(unpaid_rows),
        "utility_dues": utility_dues,
        "has_move_out": has_move_out,
        "maintenance_deduction": maintenance_total,
        "maintenance_items": maintenance_items,
    }


def _hydrate_settlement(
    sb: Client,
    row: dict[str, Any],
    *,
    maintenance_items: list[SettlementMaintenanceItem],
    dispute_id: str | None = None,
) -> SecuritySettlementOut:
    other_items = [
        OtherDeductionItem.model_validate(item) for item in (row.get("other_deductions") or [])
    ]
    totals = compute_settlement_totals(
        held_deposit=float(row["held_deposit"]),
        unpaid_rent=float(row.get("unpaid_rent_deduction") or 0),
        utility_dues=float(row.get("utility_dues_deduction") or 0),
        maintenance_deduction=float(row.get("maintenance_deduction") or 0),
        other_deductions=other_items,
    )
    pdf_doc_id = str(row["settlement_pdf_id"]) if row.get("settlement_pdf_id") else None
    return SecuritySettlementOut(
        id=str(row["id"]),
        lease_id=str(row["lease_id"]),
        held_deposit=totals["held_deposit"],
        unpaid_rent_deduction=totals["unpaid_rent_deduction"],
        utility_dues_deduction=totals["utility_dues_deduction"],
        maintenance_deduction=totals["maintenance_deduction"],
        other_deductions=other_items,
        total_deductions=totals["total_deductions"],
        net_refundable=float(row["net_refundable"]),
        shortfall_amount=totals["shortfall_amount"],
        status=row["status"],
        settlement_pdf_id=pdf_doc_id,
        settlement_pdf_url=_vault_doc_signed_url(sb, pdf_doc_id),
        settled_at=str(row["settled_at"]) if row.get("settled_at") else None,
        maintenance_items=maintenance_items,
        dispute_id=dispute_id,
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
    )


def sync_draft_settlement_maintenance(sb: Client, lease_id: str) -> None:
    """Keep an open (`draft`/`proposed`) settlement synced when an M8 repair completes."""
    rows = (
        sb.table("security_settlements")
        .select("*")
        .eq("lease_id", lease_id)
        .limit(1)
        .execute()
    ).data or []
    if not rows:
        return
    settlement = rows[0]
    if str(settlement.get("status")) not in ("draft", "proposed"):
        return

    lease_rows = sb.table("leases").select("*").eq("id", lease_id).limit(1).execute().data or []
    if not lease_rows:
        return
    live = _collect_live_deductions(sb, lease_rows[0])
    totals = compute_settlement_totals(
        held_deposit=live["held_deposit"],
        unpaid_rent=live["unpaid_rent"],
        utility_dues=live["utility_dues"],
        maintenance_deduction=live["maintenance_deduction"],
        other_deductions=settlement.get("other_deductions") or [],
    )
    sb.table("security_settlements").update(
        {
            "unpaid_rent_deduction": totals["unpaid_rent_deduction"],
            "utility_dues_deduction": totals["utility_dues_deduction"],
            "maintenance_deduction": totals["maintenance_deduction"],
            "net_refundable": totals["net_refundable"],
        }
    ).eq("id", settlement["id"]).execute()


def get_security_settlement_preview(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
) -> SettlementPreviewOut:
    """Return live deduction totals plus any existing security settlement record."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    live = _collect_live_deductions(sb, lease)
    preview_totals = compute_settlement_totals(
        held_deposit=live["held_deposit"],
        unpaid_rent=live["unpaid_rent"],
        utility_dues=live["utility_dues"],
        maintenance_deduction=live["maintenance_deduction"],
        other_deductions=[],
    )

    existing_rows = (
        sb.table("security_settlements")
        .select("*")
        .eq("lease_id", lease_id)
        .limit(1)
        .execute()
    ).data or []

    dispute_rows = (
        sb.table("disputes")
        .select("id")
        .eq("lease_id", lease_id)
        .eq("category", "security_deposit")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    ).data or []
    dispute_id = str(dispute_rows[0]["id"]) if dispute_rows else None

    settlement_out = (
        _hydrate_settlement(
            sb,
            existing_rows[0],
            maintenance_items=live["maintenance_items"],
            dispute_id=dispute_id,
        )
        if existing_rows
        else None
    )

    return SettlementPreviewOut(
        lease_id=lease_id,
        held_deposit=live["held_deposit"],
        unpaid_rent_deduction=live["unpaid_rent"],
        unpaid_periods_count=live["unpaid_periods_count"],
        utility_dues_deduction=live["utility_dues"],
        has_move_out_handover=live["has_move_out"],
        maintenance_deduction=live["maintenance_deduction"],
        maintenance_items=live["maintenance_items"],
        net_refundable_preview=preview_totals["net_refundable"],
        shortfall_preview=preview_totals["shortfall_amount"],
        settlement=settlement_out,
    )


def create_or_update_security_settlement(
    sb: Client,
    *,
    lease_id: str,
    landlord_id: str,
    payload: SettlementCreateRequest,
) -> SecuritySettlementOut:
    """Auto-compute Security Deposit settlement and generate Settlement Statement PDF."""
    lease = _assert_lease_participant(sb, lease_id, landlord_id)
    if str(lease["landlord_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease landlord can compute or propose a security deposit settlement.",
        )

    existing_rows = (
        sb.table("security_settlements")
        .select("*")
        .eq("lease_id", lease_id)
        .limit(1)
        .execute()
    ).data or []
    existing = existing_rows[0] if existing_rows else None
    if existing and str(existing.get("status")) in ("accepted", "settled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Security deposit settlement is already {existing['status']} and cannot be modified."
            ),
        )

    live = _collect_live_deductions(sb, lease)
    totals = compute_settlement_totals(
        held_deposit=live["held_deposit"],
        unpaid_rent=live["unpaid_rent"],
        utility_dues=live["utility_dues"],
        maintenance_deduction=live["maintenance_deduction"],
        other_deductions=payload.other_deductions,
    )

    other_serialized = [
        {"reason": item.reason.strip(), "amount": round(float(item.amount), 2)}
        for item in payload.other_deductions
    ]

    settlement_id = str(existing["id"]) if existing else str(uuid.uuid4())
    landlord_profile = _fetch_party_profile(sb, str(lease["landlord_id"]))
    tenant_profile = _fetch_party_profile(sb, str(lease["tenant_id"]))
    _, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))

    pdf_bytes = generate_security_settlement_pdf(
        settlement_id=settlement_id,
        lease_id=lease_id,
        jurisdiction=str(lease["jurisdiction"]),
        status_label=payload.status,
        held_deposit=totals["held_deposit"],
        unpaid_rent_deduction=totals["unpaid_rent_deduction"],
        utility_dues_deduction=totals["utility_dues_deduction"],
        maintenance_deduction=totals["maintenance_deduction"],
        maintenance_items=[m.model_dump() for m in live["maintenance_items"]],
        other_deductions=other_serialized,
        total_deductions=totals["total_deductions"],
        net_refundable=totals["net_refundable"],
        shortfall_amount=totals["shortfall_amount"],
        landlord=landlord_profile,
        tenant=tenant_profile,
        prop=prop_summary.model_dump(),
    )

    pdf_path = f"{lease_id}/settlements/security_settlement_{settlement_id[:8]}.pdf"
    sb.storage.from_(VAULT_BUCKET).upload(
        path=pdf_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    v_res = sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord_id,
            "category": "security_settlement_statement",
            "title": "Security Deposit Settlement Statement",
            "storage_path": pdf_path,
            "metadata": {
                "settlement_id": settlement_id,
                "net_refundable": totals["net_refundable"],
                "total_deductions": totals["total_deductions"],
                "auto_generated": True,
            },
        }
    ).execute()
    pdf_doc_id = str((v_res.data or [{"id": str(uuid.uuid4())}])[0]["id"])

    record = {
        "lease_id": lease_id,
        "held_deposit": totals["held_deposit"],
        "unpaid_rent_deduction": totals["unpaid_rent_deduction"],
        "utility_dues_deduction": totals["utility_dues_deduction"],
        "maintenance_deduction": totals["maintenance_deduction"],
        "other_deductions": other_serialized,
        "net_refundable": totals["net_refundable"],
        "status": payload.status,
        "settlement_pdf_id": pdf_doc_id,
    }

    if existing:
        sb.table("security_settlements").update(record).eq("id", settlement_id).execute()
        saved = {**existing, **record}
    else:
        ins = sb.table("security_settlements").insert({"id": settlement_id, **record}).execute()
        saved = (ins.data or [{"id": settlement_id, **record}])[0]

    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=landlord_id,
        message_type="payment_card",
        content=(
            f"Security Deposit Settlement statement {payload.status}: "
            f"Net refundable PKR {totals['net_refundable']:,.0f} "
            f"(Deductions: PKR {totals['total_deductions']:,.0f})."
        ),
        action_payload={
            "settlement_id": str(saved["id"]),
            "lease_id": lease_id,
            "net_refundable": totals["net_refundable"],
            "status": payload.status,
            "settlement_pdf_id": pdf_doc_id,
        },
    )

    return _hydrate_settlement(sb, saved, maintenance_items=live["maintenance_items"])


def respond_to_security_settlement(
    sb: Client,
    *,
    settlement_id: str,
    caller_id: str,
    payload: SettlementRespondRequest,
) -> SecuritySettlementOut:
    """Handle Tenant accept / escalate-to-dispute and Landlord final settle."""
    s_res = sb.table("security_settlements").select("*").eq("id", settlement_id).limit(1).execute()
    if not s_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Security deposit settlement not found.",
        )
    settlement = s_res.data[0]
    lease_id = str(settlement["lease_id"])
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    is_landlord = str(lease["landlord_id"]) == str(caller_id)
    is_tenant = str(lease["tenant_id"]) == str(caller_id)
    current_status = str(settlement["status"])
    dispute_id: str | None = None

    if payload.action == "accept":
        if not is_tenant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the tenant can accept a proposed security deposit settlement.",
            )
        if current_status != "proposed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Settlement must be in 'proposed' state to accept (current: '{current_status}').",
            )
        lock_res = (
            sb.table("security_settlements")
            .update({"status": "accepted"})
            .eq("id", settlement_id)
            .eq("status", "proposed")
            .execute()
        )
        if not lock_res.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Settlement status changed concurrently. Please refresh.",
            )
        settlement = {**settlement, "status": "accepted"}
        post_lease_chat_event(
            sb,
            lease=lease,
            sender_id=caller_id,
            message_type="payment_card",
            content="Tenant accepted the proposed Security Deposit Settlement statement.",
            action_payload={"settlement_id": settlement_id, "lease_id": lease_id, "status": "accepted"},
        )

    elif payload.action == "escalate":
        if not is_tenant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the tenant can escalate a proposed settlement to Admin mediation.",
            )
        if current_status == "settled":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A settled security deposit cannot be escalated.",
            )
        reason_text = (payload.reason or "").strip()
        if len(reason_text) < 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide a brief explanation (at least 10 characters) for escalating this settlement.",
            )

        pdf_path: str | None = None
        if settlement.get("settlement_pdf_id"):
            v_rows = (
                sb.table("vault_documents")
                .select("storage_path")
                .eq("id", settlement["settlement_pdf_id"])
                .limit(1)
                .execute()
            ).data or []
            if v_rows:
                pdf_path = str(v_rows[0]["storage_path"])

        dispute_record = {
            "lease_id": lease_id,
            "property_id": str(lease["property_id"]),
            "raised_by": caller_id,
            "against_user_id": str(lease["landlord_id"]),
            "category": "security_deposit",
            "description": reason_text,
            "evidence_pdf_path": pdf_path,
            "status": "open",
        }
        d_res = sb.table("disputes").insert(dispute_record).execute()
        dispute_id = str((d_res.data or [{"id": str(uuid.uuid4())}])[0]["id"])
        post_lease_chat_event(
            sb,
            lease=lease,
            sender_id=caller_id,
            message_type="system_event",
            content="Tenant escalated the Security Deposit Settlement to Admin Mediation.",
            action_payload={
                "settlement_id": settlement_id,
                "dispute_id": dispute_id,
                "lease_id": lease_id,
            },
        )

    elif payload.action == "settle":
        if not is_landlord:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the landlord can mark a security deposit settlement as settled.",
            )
        if current_status != "accepted":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Settlement must be accepted by the tenant before marking settled "
                    f"(current: '{current_status}')."
                ),
            )
        active_disputes = (
            sb.table("disputes")
            .select("id")
            .eq("lease_id", lease_id)
            .eq("category", "security_deposit")
            .in_("status", ["open", "under_mediation"])
            .limit(1)
            .execute()
        ).data or []
        if active_disputes:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot settle while a security deposit dispute is open or under mediation.",
            )
        now_iso = datetime.now(timezone.utc).isoformat()
        updates = {"status": "settled", "settled_at": now_iso}
        lock_res = (
            sb.table("security_settlements")
            .update(updates)
            .eq("id", settlement_id)
            .eq("status", "accepted")
            .execute()
        )
        if not lock_res.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Settlement status changed concurrently. Please refresh.",
            )
        settlement = {**settlement, **updates}
        post_lease_chat_event(
            sb,
            lease=lease,
            sender_id=caller_id,
            message_type="payment_card",
            content=(
                f"Security Deposit marked settled (Net refund: PKR {float(settlement['net_refundable']):,.0f})."
            ),
            action_payload={"settlement_id": settlement_id, "lease_id": lease_id, "status": "settled"},
        )

    live = _collect_live_deductions(sb, lease)
    return _hydrate_settlement(
        sb,
        settlement,
        maintenance_items=live["maintenance_items"],
        dispute_id=dispute_id,
    )
