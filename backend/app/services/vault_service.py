"""
Rentillect — Private Lease Vault & Official Notices Service (Phase 4 / Module 5)

Manages private Supabase Storage (`vault`) document uploads, signed URLs,
deletions, and ReportLab generation of official Pakistani tenancy notices
(Police Registration Data Sheet, Notice to Vacate, Lease Renewal Offer) with
automatic `notice_card` insertion into the lease's chat room.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
import uuid

logger = logging.getLogger(__name__)

from fastapi import HTTPException, status
from supabase import Client

from app.models.lease import (
    NoticeGenerateRequest,
    NoticeGenerateResponse,
    VaultDocCategory,
    VaultDocumentOut,
)
from app.services.file_validation import PDF_AND_IMAGE_MIMES, validate_uploaded_file
from app.services.pdf_generator import (
    generate_notice_to_vacate_pdf,
    generate_police_registration_sheet_pdf,
    generate_renewal_offer_pdf,
)

VAULT_BUCKET = "vault"
LEASES_BUCKET = "leases"
SIGNED_URL_TTL_SECONDS = 300
MAX_VAULT_FILE_BYTES = 15 * 1024 * 1024  # 15 MB

ALLOWED_VAULT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}


def create_signed_storage_url(
    sb: Client,
    bucket: str,
    storage_path: str | None,
    ttl_seconds: int = SIGNED_URL_TTL_SECONDS,
) -> str | None:
    """Create a short-lived signed URL for a private Supabase Storage object."""
    if not storage_path:
        return None
    for attempt in range(2):
        try:
            res = sb.storage.from_(bucket).create_signed_url(storage_path, ttl_seconds)
            if isinstance(res, dict):
                url = res.get("signedURL") or res.get("signedUrl") or res.get("signed_url")
            else:
                url = getattr(res, "signed_url", None) or getattr(res, "signedURL", None)
            if url:
                return url
        except Exception as exc:
            if attempt == 1:
                logger.warning(
                    "Failed to create signed URL for %s/%s: %s",
                    bucket,
                    storage_path,
                    exc,
                )
    return None


def create_signed_storage_urls(
    sb: Client,
    bucket: str,
    storage_paths: list[str | None],
    ttl_seconds: int = SIGNED_URL_TTL_SECONDS,
) -> dict[str, str]:
    """Batch-create short-lived signed URLs for multiple private storage paths."""
    unique_paths = list(dict.fromkeys(str(p) for p in storage_paths if p))
    if not unique_paths:
        return {}

    bucket_client = sb.storage.from_(bucket)
    batch_fn = getattr(bucket_client, "create_signed_urls", None)
    if callable(batch_fn) and len(unique_paths) > 1:
        try:
            res = batch_fn(unique_paths, ttl_seconds)
            if isinstance(res, list):
                signed_map: dict[str, str] = {}
                for idx, item in enumerate(res):
                    if not isinstance(item, dict):
                        continue
                    url = (
                        item.get("signedURL")
                        or item.get("signedUrl")
                        or item.get("signed_url")
                    )
                    path_key = str(
                        item.get("path")
                        or (unique_paths[idx] if idx < len(unique_paths) else "")
                    )
                    if path_key and url:
                        signed_map[path_key] = str(url)
                if signed_map:
                    return signed_map
        except Exception as exc:
            logger.warning("Batch create_signed_urls fallback for %s: %s", bucket, exc)

    result: dict[str, str] = {}
    for p in unique_paths:
        url = create_signed_storage_url(sb, bucket, p, ttl_seconds=ttl_seconds)
        if url:
            result[p] = url
    return result


def _assert_lease_participant(
    sb: Client,
    lease_id: str,
    caller_id: str,
) -> dict[str, Any]:
    """Fetch lease row and enforce that caller is either landlord or tenant."""
    res = sb.table("leases").select("*").eq("id", lease_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lease not found.")
    lease = res.data[0]
    if str(caller_id) not in (str(lease["landlord_id"]), str(lease["tenant_id"])):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this lease.",
        )
    return lease


def _hydrate_vault_row(
    sb: Client,
    row: dict[str, Any],
    *,
    signed_urls: dict[str, str] | None = None,
) -> VaultDocumentOut:
    """Attach a 5-minute signed URL to a `vault_documents` DB row."""
    path = str(row["storage_path"])
    url = (
        signed_urls.get(path)
        if signed_urls is not None
        else create_signed_storage_url(sb, VAULT_BUCKET, path)
    )
    return VaultDocumentOut(
        id=str(row["id"]),
        lease_id=str(row["lease_id"]),
        uploaded_by=str(row["uploaded_by"]),
        category=row["category"],
        title=str(row["title"]),
        storage_path=path,
        metadata=row.get("metadata") or {},
        signed_url=url,
        created_at=str(row["created_at"]) if row.get("created_at") else None,
    )


def list_vault_documents(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    skip_auth_check: bool = False,
) -> list[VaultDocumentOut]:
    """Return all private vault documents for a lease with short-lived signed URLs."""
    if not skip_auth_check:
        _assert_lease_participant(sb, lease_id, caller_id)
    rows = (
        sb.table("vault_documents")
        .select("*")
        .eq("lease_id", lease_id)
        .order("created_at", desc=True)
        .execute()
    ).data or []
    signed_urls = create_signed_storage_urls(
        sb,
        VAULT_BUCKET,
        [str(r["storage_path"]) for r in rows if r.get("storage_path")],
    )
    return [_hydrate_vault_row(sb, row, signed_urls=signed_urls) for row in rows]


def upload_vault_document(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    category: VaultDocCategory,
    title: str,
    file_bytes: bytes,
    filename: str,
    content_type: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> VaultDocumentOut:
    """Upload a private PDF or image into the `vault` bucket and log in `vault_documents`."""
    _assert_lease_participant(sb, lease_id, caller_id)

    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Document title is required.",
        )
    mime, ext = validate_uploaded_file(
        file_bytes,
        filename=filename,
        allowed_mimes=PDF_AND_IMAGE_MIMES,
        max_bytes=MAX_VAULT_FILE_BYTES,
        label="Vault document",
    )
    storage_path = f"{lease_id}/{category}_{uuid.uuid4().hex[:10]}{ext}"

    sb.storage.from_(VAULT_BUCKET).upload(
        path=storage_path,
        file=file_bytes,
        file_options={"content-type": mime, "upsert": "true"},
    )

    record = {
        "lease_id": lease_id,
        "uploaded_by": caller_id,
        "category": category,
        "title": clean_title[:200],
        "storage_path": storage_path,
        "metadata": {**(metadata or {}), "original_filename": filename},
    }
    inserted = sb.table("vault_documents").insert(record).execute()
    row = (inserted.data or [{**record, "id": str(uuid.uuid4())}])[0]
    return _hydrate_vault_row(sb, row)


def delete_vault_document(
    sb: Client,
    *,
    lease_id: str,
    doc_id: str,
    caller_id: str,
) -> dict[str, Any]:
    """Delete a vault document from private storage and DB (uploader or landlord only)."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)

    doc_res = (
        sb.table("vault_documents")
        .select("*")
        .eq("id", doc_id)
        .eq("lease_id", lease_id)
        .limit(1)
        .execute()
    )
    if not doc_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vault document not found.",
        )
    doc = doc_res.data[0]

    is_landlord = str(lease["landlord_id"]) == str(caller_id)
    is_uploader = str(doc["uploaded_by"]) == str(caller_id)
    if not (is_landlord or is_uploader):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the uploader or the lease landlord can delete this document.",
        )

    try:
        sb.storage.from_(VAULT_BUCKET).remove([str(doc["storage_path"])])
    except Exception:
        # Proceed with DB cleanup even if storage object was already removed
        pass

    sb.table("vault_documents").delete().eq("id", doc_id).execute()
    return {"deleted": True, "id": doc_id}


def ensure_lease_chat_room(
    sb: Client,
    *,
    property_id: str,
    lease_id: str,
    landlord_id: str,
    tenant_id: str,
) -> str | None:
    """Create or link the `chat_rooms` row connecting Landlord and Tenant on a lease."""
    existing = (
        sb.table("chat_rooms")
        .select("id,lease_id")
        .eq("property_id", property_id)
        .eq("landlord_id", landlord_id)
        .eq("tenant_id", tenant_id)
        .limit(1)
        .execute()
    ).data

    if existing:
        room_id = str(existing[0]["id"])
        if str(existing[0].get("lease_id") or "") != str(lease_id):
            sb.table("chat_rooms").update({"lease_id": lease_id}).eq("id", room_id).execute()
        return room_id

    inserted = (
        sb.table("chat_rooms")
        .insert(
            {
                "property_id": property_id,
                "lease_id": lease_id,
                "landlord_id": landlord_id,
                "tenant_id": tenant_id,
            }
        )
        .execute()
    )
    if inserted.data:
        return str(inserted.data[0]["id"])
    return None


def post_lease_chat_event(
    sb: Client,
    *,
    lease: dict[str, Any],
    sender_id: str,
    message_type: str,
    content: str,
    action_payload: dict[str, Any],
) -> str | None:
    """Insert a structured `notice_card` or `system_event` into the lease chat room."""
    room_id = ensure_lease_chat_room(
        sb,
        property_id=str(lease["property_id"]),
        lease_id=str(lease["id"]),
        landlord_id=str(lease["landlord_id"]),
        tenant_id=str(lease["tenant_id"]),
    )
    if not room_id:
        return None

    now_iso = datetime.now(timezone.utc).isoformat()
    msg_res = (
        sb.table("chat_messages")
        .insert(
            {
                "room_id": room_id,
                "sender_id": sender_id,
                "message_type": message_type,
                "content": content,
                "action_payload": action_payload,
            }
        )
        .execute()
    )
    sb.table("chat_rooms").update({"last_message_at": now_iso}).eq("id", room_id).execute()
    if msg_res.data:
        return str(msg_res.data[0]["id"])
    return None


def generate_lease_notice(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    payload: NoticeGenerateRequest,
    landlord_profile: dict[str, Any],
    tenant_profile: dict[str, Any],
    prop_summary: dict[str, Any],
    guarantors: list[dict[str, Any]],
    duration_months: int,
) -> NoticeGenerateResponse:
    """Generate a ReportLab legal notice PDF, archive it in Vault, and post a `notice_card`."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    sender_role = "landlord" if str(lease["landlord_id"]) == str(caller_id) else "tenant"

    if payload.notice_type == "police_registration_sheet":
        pdf_bytes = generate_police_registration_sheet_pdf(
            lease_id=lease_id,
            jurisdiction=str(lease["jurisdiction"]),
            start_date=str(lease["start_date"]),
            end_date=str(lease["end_date"]),
            landlord=landlord_profile,
            tenant=tenant_profile,
            prop=prop_summary,
            guarantors=guarantors,
            custom_notes=payload.custom_notes,
        )
        category: VaultDocCategory = "police_verification_receipt"
        title = "Police Tenant Registration Data Sheet"
        filename = "police_registration_sheet.pdf"
        chat_summary = f"Generated {title} for statutory police verification."
        extra_meta: dict[str, Any] = {"notice_type": payload.notice_type}
    elif payload.notice_type == "notice_to_vacate":
        pdf_bytes = generate_notice_to_vacate_pdf(
            lease_id=lease_id,
            jurisdiction=str(lease["jurisdiction"]),
            start_date=str(lease["start_date"]),
            end_date=str(lease["end_date"]),
            notice_period_days=int(lease.get("notice_period_days") or 30),
            security_deposit=float(lease.get("security_deposit") or 0),
            sender_role=sender_role,
            landlord=landlord_profile,
            tenant=tenant_profile,
            prop=prop_summary,
            effective_date=payload.effective_date,
            reason=payload.reason,
            custom_notes=payload.custom_notes,
        )
        category = "notice_to_vacate"
        title = "Formal Notice to Vacate"
        filename = "notice_to_vacate.pdf"
        vacate_date = (payload.effective_date.isoformat() if payload.effective_date else str(lease["end_date"]))
        chat_summary = f"Served Formal Notice to Vacate (target handover: {vacate_date})."
        extra_meta = {
            "notice_type": payload.notice_type,
            "effective_date": vacate_date,
            "served_by_role": sender_role,
            "reason": payload.reason,
        }
    else:
        if sender_role != "landlord":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the lease landlord can issue a formal Lease Renewal Offer.",
            )
        renewal_months = payload.renewal_months or duration_months or 11
        raw_inc = lease.get("annual_increment_pct")
        increment_pct = (
            payload.proposed_increment_pct
            if payload.proposed_increment_pct is not None
            else (10.0 if raw_inc is None else float(raw_inc))
        )
        current_rent = float(lease.get("monthly_rent") or 0)
        proposed_rent = round(current_rent * (1.0 + increment_pct / 100.0), 2)

        pdf_bytes = generate_renewal_offer_pdf(
            lease_id=lease_id,
            jurisdiction=str(lease["jurisdiction"]),
            current_end_date=str(lease["end_date"]),
            current_rent=current_rent,
            renewal_months=renewal_months,
            increment_pct=increment_pct,
            landlord=landlord_profile,
            tenant=tenant_profile,
            prop=prop_summary,
            custom_notes=payload.custom_notes,
        )
        category = "renewal_notice"
        title = f"{renewal_months}-Month Lease Renewal Offer"
        filename = f"renewal_offer_{renewal_months}m.pdf"
        chat_summary = (
            f"Issued {renewal_months}-month Lease Renewal Offer "
            f"(+{increment_pct:.1f}% -> PKR {proposed_rent:,.0f}/mo)."
        )
        extra_meta = {
            "notice_type": payload.notice_type,
            "renewal_months": renewal_months,
            "proposed_increment_pct": increment_pct,
            "proposed_monthly_rent": proposed_rent,
            "generated_on": date.today().isoformat(),
        }

    vault_doc = upload_vault_document(
        sb,
        lease_id=lease_id,
        caller_id=caller_id,
        category=category,
        title=title,
        file_bytes=pdf_bytes,
        filename=filename,
        content_type="application/pdf",
        metadata=extra_meta,
    )

    chat_msg_id = post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=caller_id,
        message_type="notice_card",
        content=chat_summary,
        action_payload={
            "doc_id": vault_doc.id,
            "lease_id": lease_id,
            "category": category,
            "notice_type": payload.notice_type,
            "title": title,
        },
    )

    return NoticeGenerateResponse(document=vault_doc, chat_message_id=chat_msg_id)
