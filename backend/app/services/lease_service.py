"""
Rentillect — Flexible-Term Lease Lifecycle Service (Phase 4 / Module 5)

Handles converting accepted tenancy applications into dynamic-term Leases
(1–60 months, default 11 months), pre-filling verified OCR identity details,
auto-rejecting competing open applications, seeding jurisdiction compliance
checklists, activating signed E-Stamp PDFs, and generating exact N-month
`rent_payments` schedules via `python-dateutil.relativedelta`.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
import logging
from typing import Any

from dateutil.relativedelta import relativedelta
from fastapi import BackgroundTasks, HTTPException, status
from supabase import Client

from app.config import get_settings
from app.models.application import GuarantorInput
from app.models.lease import (
    LeaseCreateRequest,
    LeaseDetailOut,
    LeasePartySummary,
    LeasePropertySummary,
    LeaseSummaryOut,
    NoticeGenerateRequest,
    NoticeGenerateResponse,
    SignedLeaseUploadResponse,
)
from app.services.application_service import OPEN_APPLICATION_STATUSES
from app.services.compliance_service import (
    hydrate_compliance_steps,
    seed_compliance_checklist,
)
from app.services.pdf_generator import generate_lease_draft_pdf
from app.services.vault_service import (
    LEASES_BUCKET,
    VAULT_BUCKET,
    create_signed_storage_url,
    ensure_lease_chat_room,
    generate_lease_notice,
    list_vault_documents,
    post_lease_chat_event,
)

logger = logging.getLogger(__name__)

MAX_SIGNED_PDF_BYTES = 15 * 1024 * 1024  # 15 MB


def compute_lease_end_date(start_date: date, duration_months: int) -> date:
    """Compute exact lease end date using `relativedelta(months=duration_months)`."""
    if duration_months < 1 or duration_months > 60:
        raise ValueError("duration_months must be between 1 and 60.")
    return start_date + relativedelta(months=duration_months)


def compute_duration_months(start_date: date, end_date: date) -> int:
    """Recover exact lease duration in whole months, accounting for month-end dates."""
    if end_date <= start_date:
        return 1
    months = (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month)
    if months < 1:
        return 1
    # Check whether end_date falls before the month anniversary (handling Jan 31 -> Feb 28/29)
    anniversary = start_date + relativedelta(months=months)
    if end_date < anniversary and (anniversary - end_date).days > 1:
        months = max(1, months - 1)
    return min(60, months)


def generate_rent_schedule(
    *,
    lease_id: str,
    start_date: date,
    duration_months: int,
    monthly_rent: float,
    payment_due_day: int,
) -> list[dict[str, Any]]:
    """Build exact `duration_months` monthly `rent_payments` rows via `relativedelta`.

    Guarantees unique `(period_year, period_month)` tuples and safely clamps
    `payment_due_day` on short months (e.g., Feb 28 / Feb 29 leap years).
    """
    rows: list[dict[str, Any]] = []
    clamped_requested_day = max(1, min(28, int(payment_due_day)))
    rent_value = round(float(monthly_rent), 2)

    for offset in range(duration_months):
        period_anchor = start_date + relativedelta(months=offset)
        year = period_anchor.year
        month = period_anchor.month
        max_day = calendar.monthrange(year, month)[1]
        due_day = min(clamped_requested_day, max_day)
        due_date = date(year, month, due_day)

        rows.append(
            {
                "lease_id": lease_id,
                "period_month": month,
                "period_year": year,
                "due_date": due_date.isoformat(),
                "amount": rent_value,
                "status": "unpaid",
            }
        )
    return rows


def should_queue_ai_background(*, env: str, defer_ai: bool = False) -> bool:
    """Return True when signed-lease AI ingestion may run in FastAPI BackgroundTasks.

    On Vercel Serverless (`ENV=production`), post-response in-memory BackgroundTasks
    can be frozen or terminated as soon as the HTTP response finishes. Production
    therefore skips background execution and returns `ai_ingestion_queued=False` so
    the frontend drives `POST /api/v1/leases/{id}/ai/ingest` explicitly. Callers can
    also pass `defer_ai=True` in any environment to avoid duplicate indexing runs.
    """
    if defer_ai:
        return False
    return env.strip().lower() != "production"


def trigger_lease_ai_ingestion_hook(lease_id: str) -> None:
    """Background hook invoked on signed lease upload (Phase 5 Smart Lease AI)."""
    from app.services.lease_analyzer import ingest_lease_document

    try:
        res = ingest_lease_document(lease_id=lease_id, user_id="", user_roles=["admin"])
        logger.info(
            "Smart Lease AI ingestion complete for lease %s (%d clauses, %d PII redacted)",
            lease_id,
            res.clauses_stored,
            res.total_pii_redactions,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Background Smart Lease AI ingestion deferred for lease %s: %s",
            lease_id,
            exc,
        )


def _enrich_tenant_from_ocr(
    sb: Client,
    tenant_profile: dict[str, Any],
    application_id: str | None,
) -> dict[str, Any]:
    """Backfill father's name, CNIC, and address from verified M4 OCR if absent on profile."""
    enriched = dict(tenant_profile)
    if not application_id:
        return enriched

    verifs = (
        sb.table("tenant_verifications")
        .select("document_type,status,extracted_data")
        .eq("application_id", application_id)
        .execute()
    ).data or []

    # Prioritize verified CNIC front, then verified back, then any non-rejected extraction
    priority = {"verified": 0, "flagged": 1, "pending": 2, "rejected": 3}
    verifs.sort(key=lambda v: priority.get(str(v.get("status")), 4))

    for v in verifs:
        if v.get("status") == "rejected":
            continue
        data = v.get("extracted_data") or {}
        if not enriched.get("father_or_husband_name") and data.get("father_or_husband_name"):
            enriched["father_or_husband_name"] = data["father_or_husband_name"]
        if not enriched.get("permanent_address") and data.get("permanent_address"):
            enriched["permanent_address"] = data["permanent_address"]
        if not enriched.get("cnic") and data.get("cnic_number"):
            enriched["cnic"] = data["cnic_number"]
    return enriched


def _fetch_property_summary(sb: Client, property_id: str) -> tuple[dict[str, Any], LeasePropertySummary]:
    """Load property row plus city/area names and cover photo for lease hydration."""
    p_res = sb.table("properties").select("*").eq("id", property_id).limit(1).execute()
    if not p_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    prop = p_res.data[0]

    city_name = None
    if prop.get("city_id") is not None:
        c_rows = sb.table("cities").select("name").eq("id", prop["city_id"]).limit(1).execute().data
        if c_rows:
            city_name = str(c_rows[0]["name"])

    area_name = None
    if prop.get("area_id") is not None:
        a_rows = sb.table("areas").select("name").eq("id", prop["area_id"]).limit(1).execute().data
        if a_rows:
            area_name = str(a_rows[0]["name"])

    cover_url = None
    imgs = (
        sb.table("property_images")
        .select("cloudinary_url,is_cover,display_order")
        .eq("property_id", property_id)
        .order("is_cover", desc=True)
        .order("display_order")
        .limit(1)
        .execute()
    ).data
    if imgs:
        cover_url = str(imgs[0]["cloudinary_url"])

    summary_dict = {
        "id": str(prop["id"]),
        "title": str(prop["title"]),
        "property_type": str(prop["property_type"]),
        "status": str(prop["status"]),
        "city_name": city_name,
        "area_name": area_name,
        "street_address": prop.get("street_address"),
        "area_size": float(prop["area_size"]) if prop.get("area_size") is not None else None,
        "area_unit": prop.get("area_unit"),
        "electricity_meter": prop.get("electricity_meter"),
        "gas_meter": prop.get("gas_meter"),
        "society_maintenance_fee": float(prop.get("society_maintenance_fee") or 0),
        "cover_image_url": cover_url,
    }
    return prop, LeasePropertySummary.model_validate(summary_dict)


def _fetch_party_profile(sb: Client, user_id: str) -> dict[str, Any]:
    rows = (
        sb.table("profiles")
        .select("id,full_name,father_or_husband_name,phone,cnic,permanent_address,bank_name,iban")
        .eq("id", user_id)
        .limit(1)
        .execute()
    ).data
    if not rows:
        return {"id": user_id, "full_name": "Unknown User"}
    return dict(rows[0])


def _hydrate_lease_summary(sb: Client, row: dict[str, Any]) -> LeaseSummaryOut:
    """Hydrate a single lease row into a summary card with checklist & payment counts."""
    start = date.fromisoformat(str(row["start_date"])[:10])
    end = date.fromisoformat(str(row["end_date"])[:10])
    duration = compute_duration_months(start, end)

    _, prop_summary = _fetch_property_summary(sb, str(row["property_id"]))
    landlord_raw = _fetch_party_profile(sb, str(row["landlord_id"]))
    tenant_raw = _enrich_tenant_from_ocr(
        sb,
        _fetch_party_profile(sb, str(row["tenant_id"])),
        str(row["application_id"]) if row.get("application_id") else None,
    )

    steps = (
        sb.table("compliance_checklists")
        .select("id,is_completed")
        .eq("lease_id", str(row["id"]))
        .execute()
    ).data or []
    payments = (
        sb.table("rent_payments")
        .select("id")
        .eq("lease_id", str(row["id"]))
        .execute()
    ).data or []

    return LeaseSummaryOut(
        id=str(row["id"]),
        property_id=str(row["property_id"]),
        application_id=str(row["application_id"]) if row.get("application_id") else None,
        landlord_id=str(row["landlord_id"]),
        tenant_id=str(row["tenant_id"]),
        parent_lease_id=str(row["parent_lease_id"]) if row.get("parent_lease_id") else None,
        jurisdiction=row["jurisdiction"],
        status=row["status"],
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        duration_months=duration,
        monthly_rent=float(row["monthly_rent"]),
        security_deposit=float(row["security_deposit"]),
        advance_rent=float(row.get("advance_rent") or 0),
        annual_increment_pct=float(row.get("annual_increment_pct") or 10.0),
        payment_due_day=int(row.get("payment_due_day") or 5),
        notice_period_days=int(row.get("notice_period_days") or 30),
        draft_pdf_path=row.get("draft_pdf_path"),
        signed_pdf_path=row.get("signed_pdf_path"),
        signed_at=str(row["signed_at"]) if row.get("signed_at") else None,
        property=prop_summary,
        landlord=LeasePartySummary.model_validate(landlord_raw),
        tenant=LeasePartySummary.model_validate(tenant_raw),
        compliance_total=len(steps),
        compliance_completed=sum(1 for s in steps if s.get("is_completed")),
        requires_sub_registrar=duration >= 12,
        payments_count=len(payments),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
    )


def hydrate_lease_detail(
    sb: Client,
    row: dict[str, Any],
    *,
    caller_id: str,
) -> LeaseDetailOut:
    """Hydrate complete lease workspace payload (PDF signed URLs, checklist, vault, witnesses)."""
    summary = _hydrate_lease_summary(sb, row)
    lease_id = str(row["id"])
    start = date.fromisoformat(summary.start_date)

    vault_docs = list_vault_documents(sb, lease_id=lease_id, caller_id=caller_id)
    vault_map = {
        d.id: {
            "id": d.id,
            "title": d.title,
            "category": d.category,
            "storage_path": d.storage_path,
            "signed_url": d.signed_url,
        }
        for d in vault_docs
    }

    step_rows = (
        sb.table("compliance_checklists")
        .select("*")
        .eq("lease_id", lease_id)
        .execute()
    ).data or []
    checklist = hydrate_compliance_steps(
        sb,
        step_rows,
        anchor_date=start,
        vault_docs_by_id=vault_map,
    )

    guarantors: list[GuarantorInput] = []
    if row.get("application_id"):
        app_rows = (
            sb.table("applications")
            .select("guarantors")
            .eq("id", row["application_id"])
            .limit(1)
            .execute()
        ).data
        if app_rows and app_rows[0].get("guarantors"):
            guarantors = [GuarantorInput.model_validate(g) for g in app_rows[0]["guarantors"]]

    chat_rooms = (
        sb.table("chat_rooms")
        .select("id")
        .eq("lease_id", lease_id)
        .limit(1)
        .execute()
    ).data or []
    chat_room_id = str(chat_rooms[0]["id"]) if chat_rooms else None

    return LeaseDetailOut(
        **summary.model_dump(),
        draft_pdf_url=create_signed_storage_url(sb, LEASES_BUCKET, row.get("draft_pdf_path")),
        signed_pdf_url=create_signed_storage_url(sb, LEASES_BUCKET, row.get("signed_pdf_path")),
        guarantors=guarantors,
        compliance_checklist=checklist,
        vault_documents=vault_docs,
        chat_room_id=chat_room_id,
        terminated_by=str(row["terminated_by"]) if row.get("terminated_by") else None,
        termination_reason=row.get("termination_reason"),
    )


def create_lease_from_application(
    sb: Client,
    *,
    landlord_id: str,
    payload: LeaseCreateRequest,
) -> LeaseDetailOut:
    """Convert an application into a dynamic-term draft Lease with checklist & PDF."""
    app_res = (
        sb.table("applications").select("*").eq("id", payload.application_id).limit(1).execute()
    )
    if not app_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )
    app_row = app_res.data[0]
    if app_row.get("status") in ("rejected", "withdrawn"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot draft a lease from a {app_row['status']} application.",
        )

    prop, prop_summary = _fetch_property_summary(sb, str(app_row["property_id"]))
    if str(prop["owner_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the property owner can draft a lease for this application.",
        )

    # Guard against duplicate lease for same application
    existing_app_lease = (
        sb.table("leases")
        .select("id")
        .eq("application_id", payload.application_id)
        .limit(1)
        .execute()
    ).data
    if existing_app_lease:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A lease already exists for this application.",
        )

    # Guard against drafting on a property that already has an active lease
    existing_active = (
        sb.table("leases")
        .select("id")
        .eq("property_id", str(prop["id"]))
        .eq("status", "active")
        .limit(1)
        .execute()
    ).data
    if existing_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This property already has an active lease.",
        )

    duration_months = payload.duration_months or int(app_row.get("intended_months") or 11)
    duration_months = max(1, min(60, duration_months))

    start_dt = payload.start_date or date.fromisoformat(str(app_row["move_in_date"])[:10])
    end_dt = compute_lease_end_date(start_dt, duration_months)

    monthly_rent = float(payload.monthly_rent or prop["rent_amount"])
    security_deposit = (
        float(payload.security_deposit)
        if payload.security_deposit is not None
        else round(monthly_rent * int(prop.get("security_deposit_months") or 2), 2)
    )
    advance_rent = (
        float(payload.advance_rent)
        if payload.advance_rent is not None
        else round(monthly_rent * int(prop.get("advance_rent_months") or 1), 2)
    )

    # Default 30-day notice period, capped cleanly at 15 days for very short 1-2 month stays
    if payload.notice_period_days is not None:
        notice_days = int(payload.notice_period_days)
    else:
        notice_days = 15 if duration_months <= 2 else 30

    tenant_id = str(app_row["applicant_id"])
    jurisdiction = str(prop["jurisdiction"])

    # Accept the chosen application and auto-reject competing open applications on this property
    if app_row.get("status") != "accepted":
        sb.table("applications").update({"status": "accepted"}).eq(
            "id", payload.application_id
        ).execute()

    other_apps = (
        sb.table("applications")
        .select("id,status")
        .eq("property_id", str(prop["id"]))
        .execute()
    ).data or []
    for other in other_apps:
        if str(other["id"]) != str(payload.application_id) and other.get("status") in OPEN_APPLICATION_STATUSES:
            sb.table("applications").update(
                {
                    "status": "rejected",
                    "review_notes": "Property leased to another accepted applicant.",
                }
            ).eq("id", other["id"]).execute()

    lease_record = {
        "property_id": str(prop["id"]),
        "application_id": payload.application_id,
        "landlord_id": landlord_id,
        "tenant_id": tenant_id,
        "jurisdiction": jurisdiction,
        "status": "draft",
        "start_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat(),
        "monthly_rent": monthly_rent,
        "security_deposit": security_deposit,
        "advance_rent": advance_rent,
        "annual_increment_pct": payload.annual_increment_pct,
        "payment_due_day": payload.payment_due_day,
        "notice_period_days": notice_days,
    }
    inserted = sb.table("leases").insert(lease_record).execute()
    if not inserted.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create lease record.",
        )
    lease_row = inserted.data[0]
    lease_id = str(lease_row["id"])

    # Seed dynamic jurisdiction compliance checklist (+ Registration Act Sec. 17 if >= 12 months)
    seed_compliance_checklist(
        sb,
        lease_id=lease_id,
        jurisdiction=jurisdiction,
        duration_months=duration_months,
    )

    # Create or link the Lease's chat room
    ensure_lease_chat_room(
        sb,
        property_id=str(prop["id"]),
        lease_id=lease_id,
        landlord_id=landlord_id,
        tenant_id=tenant_id,
    )

    # Generate Dynamic-Term Lease Draft PDF with OCR-enriched tenant fields & 2 witnesses
    landlord_profile = _fetch_party_profile(sb, landlord_id)
    tenant_profile = _enrich_tenant_from_ocr(
        sb,
        _fetch_party_profile(sb, tenant_id),
        payload.application_id,
    )
    guarantors = app_row.get("guarantors") or []

    pdf_bytes = generate_lease_draft_pdf(
        lease_id=lease_id,
        jurisdiction=jurisdiction,
        duration_months=duration_months,
        start_date=start_dt,
        end_date=end_dt,
        monthly_rent=monthly_rent,
        security_deposit=security_deposit,
        advance_rent=advance_rent,
        annual_increment_pct=payload.annual_increment_pct,
        payment_due_day=payload.payment_due_day,
        notice_period_days=notice_days,
        landlord=landlord_profile,
        tenant=tenant_profile,
        prop=prop_summary.model_dump(),
        guarantors=guarantors,
    )

    draft_storage_path = f"{lease_id}/draft_lease_{duration_months}m.pdf"
    sb.storage.from_(LEASES_BUCKET).upload(
        path=draft_storage_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    sb.table("leases").update({"draft_pdf_path": draft_storage_path}).eq("id", lease_id).execute()
    lease_row["draft_pdf_path"] = draft_storage_path

    # Store an archive copy inside the private `vault` bucket as well
    vault_draft_path = f"{lease_id}/lease_draft_{duration_months}m.pdf"
    sb.storage.from_(VAULT_BUCKET).upload(
        path=vault_draft_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord_id,
            "category": "kiraya_nama_draft",
            "title": f"{duration_months}-Month Lease Draft",
            "storage_path": vault_draft_path,
            "metadata": {
                "duration_months": duration_months,
                "jurisdiction": jurisdiction,
                "auto_generated": True,
            },
        }
    ).execute()

    return hydrate_lease_detail(sb, lease_row, caller_id=landlord_id)


def upload_signed_lease_pdf(
    sb: Client,
    *,
    lease_id: str,
    landlord_id: str,
    file_bytes: bytes,
    filename: str,
    background_tasks: BackgroundTasks | None = None,
    defer_ai: bool = False,
) -> SignedLeaseUploadResponse:
    """Activate a lease upon signed E-Stamp PDF upload and schedule N monthly rent rows."""
    res = sb.table("leases").select("*").eq("id", lease_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lease not found.")
    lease = res.data[0]

    if str(lease["landlord_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease landlord can upload the signed lease PDF.",
        )

    if lease.get("status") in ("terminated", "expired"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot activate a lease that is already {lease['status']}.",
        )

    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded signed lease file is empty.",
        )
    if len(file_bytes) > MAX_SIGNED_PDF_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Signed lease PDF exceeds the 15 MB size limit.",
        )
    is_pdf = file_bytes[:4] == b"%PDF" or filename.lower().endswith(".pdf")
    if not is_pdf:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Signed lease agreement must be uploaded as a PDF document.",
        )

    # Guard partial unique index `idx_one_active_lease_per_property`
    other_active = (
        sb.table("leases")
        .select("id")
        .eq("property_id", str(lease["property_id"]))
        .eq("status", "active")
        .execute()
    ).data or []
    if any(str(r["id"]) != lease_id for r in other_active):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another lease is already active for this property.",
        )

    signed_storage_path = f"{lease_id}/signed_lease.pdf"
    sb.storage.from_(LEASES_BUCKET).upload(
        path=signed_storage_path,
        file=file_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    updated_lease_fields = {
        "status": "active",
        "signed_pdf_path": signed_storage_path,
        "signed_at": now_iso,
    }
    sb.table("leases").update(updated_lease_fields).eq("id", lease_id).execute()
    lease = {**lease, **updated_lease_fields}

    # Mark property occupied immediately on lease activation
    sb.table("properties").update({"status": "occupied"}).eq(
        "id", str(lease["property_id"])
    ).execute()

    # Save copy in private `vault` bucket + `vault_documents`
    vault_signed_path = f"{lease_id}/signed_estamp_lease.pdf"
    sb.storage.from_(VAULT_BUCKET).upload(
        path=vault_signed_path,
        file=file_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )
    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord_id,
            "category": "signed_estamp_lease",
            "title": "Signed E-Stamp Lease Agreement",
            "storage_path": vault_signed_path,
            "metadata": {"original_filename": filename, "signed_at": now_iso},
        }
    ).execute()

    # Generate all N monthly `rent_payments` rows cleanly via `relativedelta` (idempotent)
    start_dt = date.fromisoformat(str(lease["start_date"])[:10])
    end_dt = date.fromisoformat(str(lease["end_date"])[:10])
    duration_months = compute_duration_months(start_dt, end_dt)

    existing_payments = (
        sb.table("rent_payments")
        .select("id")
        .eq("lease_id", lease_id)
        .execute()
    ).data or []

    generated_count = 0
    if not existing_payments:
        schedule = generate_rent_schedule(
            lease_id=lease_id,
            start_date=start_dt,
            duration_months=duration_months,
            monthly_rent=float(lease["monthly_rent"]),
            payment_due_day=int(lease.get("payment_due_day") or 5),
        )
        for payment_row in schedule:
            sb.table("rent_payments").insert(payment_row).execute()
        generated_count = len(schedule)
    else:
        generated_count = len(existing_payments)

    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=landlord_id,
        message_type="system_event",
        content=(
            f"Signed E-Stamp Lease uploaded and activated ({duration_months} monthly rent "
            f"entries scheduled)."
        ),
        action_payload={
            "lease_id": lease_id,
            "event": "lease_activated",
            "rent_payments_generated": generated_count,
        },
    )

    settings = get_settings()
    ai_ingestion_queued = False
    if should_queue_ai_background(env=settings.env, defer_ai=defer_ai) and background_tasks is not None:
        background_tasks.add_task(trigger_lease_ai_ingestion_hook, lease_id)
        ai_ingestion_queued = True

    detail = hydrate_lease_detail(sb, lease, caller_id=landlord_id)
    return SignedLeaseUploadResponse(
        lease=detail,
        rent_payments_generated=generated_count,
        ai_ingestion_queued=ai_ingestion_queued,
    )


def list_user_leases(
    sb: Client,
    *,
    caller_id: str,
    role_filter: str | None = None,
) -> list[LeaseSummaryOut]:
    """List leases where the authenticated user is landlord or tenant (newest first)."""
    if role_filter == "landlord":
        rows = (
            sb.table("leases")
            .select("*")
            .eq("landlord_id", caller_id)
            .order("created_at", desc=True)
            .execute()
        ).data or []
    elif role_filter == "tenant":
        rows = (
            sb.table("leases")
            .select("*")
            .eq("tenant_id", caller_id)
            .order("created_at", desc=True)
            .execute()
        ).data or []
    else:
        as_landlord = (
            sb.table("leases").select("*").eq("landlord_id", caller_id).execute()
        ).data or []
        as_tenant = (
            sb.table("leases").select("*").eq("tenant_id", caller_id).execute()
        ).data or []
        seen: dict[str, dict[str, Any]] = {}
        for r in [*as_landlord, *as_tenant]:
            seen[str(r["id"])] = r
        rows = sorted(
            seen.values(),
            key=lambda r: str(r.get("created_at") or ""),
            reverse=True,
        )

    return [_hydrate_lease_summary(sb, r) for r in rows]


def get_lease_detail_for_user(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
) -> LeaseDetailOut:
    """Retrieve full lease workspace payload for an authorized landlord or tenant."""
    res = sb.table("leases").select("*").eq("id", lease_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lease not found.")
    lease = res.data[0]
    if str(caller_id) not in (str(lease["landlord_id"]), str(lease["tenant_id"])):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this lease.",
        )
    return hydrate_lease_detail(sb, lease, caller_id=caller_id)


def create_notice_for_lease(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    payload: NoticeGenerateRequest,
) -> NoticeGenerateResponse:
    """Assemble party/property context and delegate notice PDF generation to `vault_service`."""
    detail = get_lease_detail_for_user(sb, lease_id=lease_id, caller_id=caller_id)
    return generate_lease_notice(
        sb,
        lease_id=lease_id,
        caller_id=caller_id,
        payload=payload,
        landlord_profile=detail.landlord.model_dump() if detail.landlord else {},
        tenant_profile=detail.tenant.model_dump() if detail.tenant else {},
        prop_summary=detail.property.model_dump() if detail.property else {},
        guarantors=[g.model_dump() for g in detail.guarantors],
        duration_months=detail.duration_months,
    )
