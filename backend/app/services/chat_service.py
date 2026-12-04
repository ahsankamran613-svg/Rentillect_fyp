"""
Rentillect — Context-Aware Chat & Chronological Evidence Hub Service (Phase 7 / Module 9)

Manages tenancy-anchored chat rooms, realtime message persistence with private
tagged attachments (`chat-attachments` bucket), PostgreSQL GIN full-text search
(`plainto_tsquery`), and ReportLab compilation of Chronological Tenancy & Dispute
Evidence PDF dossiers saved into `vault_documents`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid

from fastapi import HTTPException, status
from supabase import Client

from app.cache import get_cached_area_names, get_cached_city_names, run_parallel
from app.models.chat import (
    AttachmentTag,
    ChatMessageOut,
    ChatMessagesResponse,
    ChatParticipantSummary,
    ChatRoomCreateRequest,
    ChatRoomOut,
    ChatSearchResponse,
    EvidenceExportResponse,
)
from app.services.file_validation import PDF_AND_IMAGE_MIMES, validate_uploaded_file
from app.services.lease_service import _fetch_party_profile, _fetch_property_summary
from app.services.pdf_generator import generate_dispute_evidence_pdf
from app.services.vault_service import (
    VAULT_BUCKET,
    create_signed_storage_url,
    create_signed_storage_urls,
    ensure_lease_chat_room,
    post_lease_chat_event,
)

CHAT_ATTACHMENTS_BUCKET = "chat-attachments"
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_ATTACHMENT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
VALID_ATTACHMENT_TAGS: frozenset[str] = frozenset(
    {"payment_proof", "utility_bill", "repair_photo", "document"}
)


# ---------------------------------------------------------------------------
# Pure Validation Helpers (Directly Unit-Testable / Parameterized)
# ---------------------------------------------------------------------------
def validate_room_parties(landlord_id: str, tenant_id: str) -> None:
    """Block self-chat where landlord and tenant resolve to the same account."""
    if not landlord_id or not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Both landlord and tenant identities are required to open a chat room.",
        )
    if str(landlord_id) == str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot start a tenancy chat room with yourself.",
        )


def assert_room_participant(room: dict[str, Any], caller_id: str) -> None:
    """Ensure the authenticated caller is either the room's landlord or tenant."""
    if str(caller_id) not in (str(room.get("landlord_id")), str(room.get("tenant_id"))):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a participant in this tenancy chat room.",
        )


def _fetch_room_or_404(sb: Client, room_id: str) -> dict[str, Any]:
    rows = sb.table("chat_rooms").select("*").eq("id", room_id).limit(1).execute().data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat room not found.")
    return rows[0]


def _profile_name_map(sb: Client, user_ids: set[str]) -> dict[str, dict[str, Any]]:
    clean_ids = [uid for uid in user_ids if uid]
    if not clean_ids:
        return {}
    rows = (
        sb.table("profiles")
        .select("id,full_name,phone")
        .in_("id", clean_ids)
        .execute()
    ).data or []
    return {str(r["id"]): r for r in rows}


def _verify_lease_belongs_to_room(
    sb: Client,
    lease_id: str,
    *,
    property_id: str,
    landlord_id: str,
    tenant_id: str,
) -> dict[str, Any]:
    """Ensure `lease_id` exists and matches the exact `(property_id, landlord_id, tenant_id)`."""
    l_rows = sb.table("leases").select("*").eq("id", lease_id).limit(1).execute().data or []
    if not l_rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Specified lease was not found.",
        )
    lease = l_rows[0]
    if (
        str(lease.get("property_id")) != str(property_id)
        or str(lease.get("landlord_id")) != str(landlord_id)
        or str(lease.get("tenant_id")) != str(tenant_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Specified lease does not match this property and tenancy parties.",
        )
    return lease


def _hydrate_message(
    sb: Client,
    row: dict[str, Any],
    profiles_map: dict[str, dict[str, Any]],
    *,
    signed_urls: dict[str, str] | None = None,
) -> ChatMessageOut:
    sender_id = str(row["sender_id"])
    sender = profiles_map.get(sender_id) or {}
    att_path = row.get("attachment_path")
    att_url: str | None = None
    if att_path:
        path_str = str(att_path)
        att_url = (
            signed_urls.get(path_str)
            if signed_urls is not None
            else create_signed_storage_url(sb, CHAT_ATTACHMENTS_BUCKET, path_str)
        )
    return ChatMessageOut(
        id=str(row["id"]),
        room_id=str(row["room_id"]),
        sender_id=sender_id,
        sender_name=sender.get("full_name") or "Participant",
        message_type=row.get("message_type") or "text",
        content=row.get("content"),
        action_payload=row.get("action_payload"),
        attachment_path=str(att_path) if att_path else None,
        attachment_url=att_url,
        attachment_tag=row.get("attachment_tag"),
        is_read=bool(row.get("is_read", False)),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
    )


def _hydrate_rooms_batch(
    sb: Client,
    room_rows: list[dict[str, Any]],
    caller_id: str,
) -> list[ChatRoomOut]:
    """Batch-hydrate chat rooms in constant queries to avoid N+1 DB storms."""
    if not room_rows:
        return []

    room_ids = [str(r["id"]) for r in room_rows]
    prop_ids = list({str(r["property_id"]) for r in room_rows if r.get("property_id")})
    lease_ids = list({str(r["lease_id"]) for r in room_rows if r.get("lease_id")})
    cp_ids: set[str] = set()
    for r in room_rows:
        landlord_id = str(r["landlord_id"])
        tenant_id = str(r["tenant_id"])
        cp_ids.add(tenant_id if str(caller_id) == landlord_id else landlord_id)

    tasks: list[tuple[str, Any]] = [
        ("profiles", lambda: _profile_name_map(sb, cp_ids)),
        (
            "messages",
            lambda: (
                sb.table("chat_messages")
                .select("id,room_id,sender_id,message_type,content,attachment_tag,is_read,created_at")
                .in_("room_id", room_ids)
                .order("created_at", desc=True)
                .execute()
            ).data
            or [],
        ),
    ]
    if prop_ids:
        tasks.append(
            (
                "properties",
                lambda: (
                    sb.table("properties")
                    .select("id,title,city_id,area_id,jurisdiction,cities(name),areas(name)")
                    .in_("id", prop_ids)
                    .execute()
                ).data
                or [],
            )
        )
    if lease_ids:
        tasks.append(
            (
                "leases",
                lambda: (
                    sb.table("leases")
                    .select("id,status,jurisdiction")
                    .in_("id", lease_ids)
                    .execute()
                ).data
                or [],
            )
        )

    fetched = dict(
        zip(
            (k for k, _ in tasks),
            run_parallel(*(fn for _, fn in tasks)),
            strict=True,
        )
    )

    profiles_map = fetched["profiles"]

    props_map: dict[str, dict[str, Any]] = {}
    city_map: dict[int, str] = {}
    area_map: dict[int, str] = {}
    missing_city_ids: set[int] = set()
    missing_area_ids: set[int] = set()
    for p in fetched.get("properties", []):
        props_map[str(p["id"])] = p
        if p.get("city_id") is not None:
            cid = int(p["city_id"])
            if isinstance(p.get("cities"), dict) and p["cities"].get("name"):
                city_map[cid] = str(p["cities"]["name"])
            else:
                missing_city_ids.add(cid)
        if p.get("area_id") is not None:
            aid = int(p["area_id"])
            if isinstance(p.get("areas"), dict) and p["areas"].get("name"):
                area_map[aid] = str(p["areas"]["name"])
            else:
                missing_area_ids.add(aid)

    if missing_city_ids or missing_area_ids:
        loc_tasks: list[tuple[str, Any]] = []
        if missing_city_ids:
            loc_tasks.append(("cities", lambda: get_cached_city_names(sb, missing_city_ids)))
        if missing_area_ids:
            loc_tasks.append(("areas", lambda: get_cached_area_names(sb, missing_area_ids)))
        loc_res = dict(
            zip(
                (k for k, _ in loc_tasks),
                run_parallel(*(fn for _, fn in loc_tasks)),
                strict=True,
            )
        )
        if "cities" in loc_res:
            city_map.update(loc_res["cities"])
        if "areas" in loc_res:
            area_map.update(loc_res["areas"])

    leases_map: dict[str, dict[str, Any]] = {
        str(l["id"]): l for l in fetched.get("leases", [])
    }

    msgs_by_room: dict[str, list[dict[str, Any]]] = {}
    for m in fetched.get("messages", []):
        msgs_by_room.setdefault(str(m["room_id"]), []).append(m)

    hydrated: list[ChatRoomOut] = []
    for room in room_rows:
        room_id = str(room["id"])
        landlord_id = str(room["landlord_id"])
        tenant_id = str(room["tenant_id"])
        caller_is_landlord = str(caller_id) == landlord_id
        counterparty_id = tenant_id if caller_is_landlord else landlord_id
        counterparty_role: str = "tenant" if caller_is_landlord else "landlord"
        cp_profile = profiles_map.get(counterparty_id) or {}

        prop = props_map.get(str(room["property_id"])) or {}
        prop_title = str(prop["title"]) if prop.get("title") else None
        prop_city = city_map.get(int(prop["city_id"])) if prop.get("city_id") is not None else None
        prop_area = area_map.get(int(prop["area_id"])) if prop.get("area_id") is not None else None
        jurisdiction = str(prop["jurisdiction"]) if prop.get("jurisdiction") else None

        lease_id = str(room["lease_id"]) if room.get("lease_id") else None
        lease_row = leases_map.get(lease_id) if lease_id else None
        lease_status = str(lease_row.get("status") or "") if lease_row else None
        if not jurisdiction and lease_row and lease_row.get("jurisdiction"):
            jurisdiction = str(lease_row["jurisdiction"])

        msgs = msgs_by_room.get(room_id, [])
        last_preview: str | None = None
        last_type = None
        last_ts = str(room["last_message_at"]) if room.get("last_message_at") else None
        if msgs:
            latest = msgs[0]
            last_type = latest.get("message_type") or "text"
            raw_content = (latest.get("content") or "").strip()
            if raw_content:
                last_preview = raw_content[:140]
            elif latest.get("attachment_tag"):
                last_preview = f"Attachment: {str(latest['attachment_tag']).replace('_', ' ')}"
            if not last_ts and latest.get("created_at"):
                last_ts = str(latest["created_at"])

        unread_count = sum(
            1
            for m in msgs
            if str(m.get("sender_id")) != str(caller_id) and not bool(m.get("is_read", False))
        )

        hydrated.append(
            ChatRoomOut(
                id=room_id,
                property_id=str(room["property_id"]),
                property_title=prop_title,
                property_area=prop_area,
                property_city=prop_city,
                jurisdiction=jurisdiction,
                lease_id=lease_id,
                lease_status=lease_status,
                landlord_id=landlord_id,
                tenant_id=tenant_id,
                counterparty=ChatParticipantSummary(
                    id=counterparty_id,
                    full_name=str(cp_profile.get("full_name") or "Rentillect User"),
                    phone=cp_profile.get("phone"),
                    role=counterparty_role,  # type: ignore[arg-type]
                ),
                last_message_at=last_ts,
                last_message_preview=last_preview,
                last_message_type=last_type,
                unread_count=unread_count,
                created_at=str(room["created_at"]) if room.get("created_at") else None,
            )
        )
    return hydrated


def _hydrate_room(sb: Client, room: dict[str, Any], caller_id: str) -> ChatRoomOut:
    return _hydrate_rooms_batch(sb, [room], caller_id)[0]


# ---------------------------------------------------------------------------
# 1. Chat Rooms (List + Get-or-Create)
# ---------------------------------------------------------------------------
def list_chat_rooms(sb: Client, *, caller_id: str) -> list[ChatRoomOut]:
    """Return all tenancy-anchored rooms for the authenticated Landlord or Tenant."""
    as_landlord, as_tenant = run_parallel(
        lambda: (sb.table("chat_rooms").select("*").eq("landlord_id", caller_id).execute()).data or [],
        lambda: (sb.table("chat_rooms").select("*").eq("tenant_id", caller_id).execute()).data or [],
    )

    dedup: dict[str, dict[str, Any]] = {}
    for row in [*as_landlord, *as_tenant]:
        dedup[str(row["id"])] = row

    rooms = _hydrate_rooms_batch(sb, list(dedup.values()), caller_id)
    rooms.sort(
        key=lambda r: r.last_message_at or r.created_at or "",
        reverse=True,
    )
    return rooms


def get_or_create_chat_room(
    sb: Client,
    *,
    caller_id: str,
    payload: ChatRoomCreateRequest,
) -> ChatRoomOut:
    """Get or create a room anchored to `(property_id, landlord_id, tenant_id)`."""
    prop_rows = (
        sb.table("properties")
        .select("id,owner_id")
        .eq("id", payload.property_id)
        .limit(1)
        .execute()
    ).data or []
    if not prop_rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    landlord_id = str(prop_rows[0]["owner_id"])
    if payload.landlord_id and str(payload.landlord_id) != landlord_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Specified landlord does not own this property.",
        )

    if str(caller_id) == landlord_id:
        if not payload.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Landlords must specify `tenant_id` to open a property chat room.",
            )
        tenant_id = str(payload.tenant_id)
    else:
        tenant_id = str(caller_id)

    validate_room_parties(landlord_id, tenant_id)

    lease_id = payload.lease_id
    if lease_id:
        _verify_lease_belongs_to_room(
            sb,
            str(lease_id),
            property_id=str(payload.property_id),
            landlord_id=landlord_id,
            tenant_id=tenant_id,
        )
    else:
        # Auto-link an existing lease between these two parties on this property if present
        l_rows = (
            sb.table("leases")
            .select("id")
            .eq("property_id", payload.property_id)
            .eq("landlord_id", landlord_id)
            .eq("tenant_id", tenant_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        ).data or []
        if l_rows:
            lease_id = str(l_rows[0]["id"])

    existing = (
        sb.table("chat_rooms")
        .select("*")
        .eq("property_id", payload.property_id)
        .eq("landlord_id", landlord_id)
        .eq("tenant_id", tenant_id)
        .limit(1)
        .execute()
    ).data or []

    if existing:
        room = existing[0]
        if lease_id and str(room.get("lease_id") or "") != str(lease_id):
            sb.table("chat_rooms").update({"lease_id": lease_id}).eq("id", room["id"]).execute()
            room = {**room, "lease_id": lease_id}
        return _hydrate_room(sb, room, caller_id)

    inserted = (
        sb.table("chat_rooms")
        .insert(
            {
                "property_id": payload.property_id,
                "lease_id": lease_id,
                "landlord_id": landlord_id,
                "tenant_id": tenant_id,
            }
        )
        .execute()
    )
    row = (
        inserted.data
        or [
            {
                "id": str(uuid.uuid4()),
                "property_id": payload.property_id,
                "lease_id": lease_id,
                "landlord_id": landlord_id,
                "tenant_id": tenant_id,
            }
        ]
    )[0]
    return _hydrate_room(sb, row, caller_id)


# ---------------------------------------------------------------------------
# 2. Messages (List + Send with Private Tagged Attachments + FTS Search)
# ---------------------------------------------------------------------------
def list_room_messages(
    sb: Client,
    *,
    room_id: str,
    caller_id: str,
    limit: int = 100,
) -> ChatMessagesResponse:
    """Fetch paginated chronological messages and mark counterparty messages read."""
    room = _fetch_room_or_404(sb, room_id)
    assert_room_participant(room, caller_id)

    safe_limit = max(1, min(200, int(limit)))
    rows = (
        sb.table("chat_messages")
        .select("*")
        .eq("room_id", room_id)
        .order("created_at", desc=True)
        .limit(safe_limit + 1)
        .execute()
    ).data or []

    has_more = len(rows) > safe_limit
    page_rows = list(reversed(rows[:safe_limit]))

    # Mark incoming unread messages from counterparty as read
    unread_ids = [
        str(r["id"])
        for r in page_rows
        if str(r.get("sender_id")) != str(caller_id) and not bool(r.get("is_read", False))
    ]
    if unread_ids:
        sb.table("chat_messages").update({"is_read": True}).in_("id", unread_ids).execute()
        for r in page_rows:
            if str(r["id"]) in unread_ids:
                r["is_read"] = True

    sender_ids = {str(r["sender_id"]) for r in page_rows}
    profiles_map = _profile_name_map(sb, sender_ids)
    signed_urls = create_signed_storage_urls(
        sb,
        CHAT_ATTACHMENTS_BUCKET,
        [str(r["attachment_path"]) for r in page_rows if r.get("attachment_path")],
    )
    messages = [
        _hydrate_message(sb, r, profiles_map, signed_urls=signed_urls)
        for r in page_rows
    ]

    return ChatMessagesResponse(
        room_id=room_id,
        messages=messages,
        total=len(messages),
        has_more=has_more,
    )


def send_room_message(
    sb: Client,
    *,
    room_id: str,
    caller_id: str,
    content: str | None = None,
    attachment_tag: AttachmentTag | None = None,
    attachment_file: tuple[bytes, str, str | None] | None = None,
) -> ChatMessageOut:
    """Insert a text message and/or tagged private attachment (triggers Realtime INSERT)."""
    room = _fetch_room_or_404(sb, room_id)
    assert_room_participant(room, caller_id)

    clean_text = (content or "").strip() or None
    has_file = bool(attachment_file and attachment_file[0])
    if not clean_text and not has_file:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide a message or attach a file before sending.",
        )

    attachment_path: str | None = None
    resolved_tag: str | None = None
    if has_file and attachment_file is not None:
        file_bytes, filename, _content_type = attachment_file
        mime, ext = validate_uploaded_file(
            file_bytes,
            filename=filename,
            allowed_mimes=PDF_AND_IMAGE_MIMES,
            max_bytes=MAX_ATTACHMENT_BYTES,
            label="Chat attachment",
        )
        resolved_tag = attachment_tag if attachment_tag in VALID_ATTACHMENT_TAGS else "document"
        attachment_path = f"{room_id}/{resolved_tag}_{uuid.uuid4().hex[:10]}{ext}"
        sb.storage.from_(CHAT_ATTACHMENTS_BUCKET).upload(
            path=attachment_path,
            file=file_bytes,
            file_options={"content-type": mime, "upsert": "true"},
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    record: dict[str, Any] = {
        "room_id": room_id,
        "sender_id": caller_id,
        "message_type": "text",
        "content": clean_text,
        "attachment_path": attachment_path,
        "attachment_tag": resolved_tag,
        "is_read": False,
    }
    inserted = sb.table("chat_messages").insert(record).execute()
    row = (
        inserted.data
        or [{**record, "id": str(uuid.uuid4()), "created_at": now_iso}]
    )[0]

    sb.table("chat_rooms").update({"last_message_at": now_iso}).eq("id", room_id).execute()

    profiles_map = _profile_name_map(sb, {str(caller_id)})
    return _hydrate_message(sb, row, profiles_map)


def search_room_messages(
    sb: Client,
    *,
    room_id: str,
    caller_id: str,
    query: str,
) -> ChatSearchResponse:
    """Execute PostgreSQL GIN full-text search (`plainto_tsquery`) within a room."""
    room = _fetch_room_or_404(sb, room_id)
    assert_room_participant(room, caller_id)

    clean_q = (query or "").strip()
    if len(clean_q) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Enter at least 2 characters to search chat history.",
        )

    rows = (
        sb.table("chat_messages")
        .select("*")
        .eq("room_id", room_id)
        .text_search("content", clean_q, options={"config": "english", "type": "plain"})
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    ).data or []

    sender_ids = {str(r["sender_id"]) for r in rows}
    profiles_map = _profile_name_map(sb, sender_ids)
    signed_urls = create_signed_storage_urls(
        sb,
        CHAT_ATTACHMENTS_BUCKET,
        [str(r["attachment_path"]) for r in rows if r.get("attachment_path")],
    )
    matches = [_hydrate_message(sb, r, profiles_map, signed_urls=signed_urls) for r in rows]
    return ChatSearchResponse(
        room_id=room_id,
        query=clean_q,
        matches=matches,
        total=len(matches),
    )


# ---------------------------------------------------------------------------
# 3. Chronological Tenancy & Dispute Evidence PDF Compilation
# ---------------------------------------------------------------------------
def export_room_evidence_pdf(
    sb: Client,
    *,
    room_id: str,
    caller_id: str,
    post_chat_notice: bool = True,
) -> EvidenceExportResponse:
    """Compile Lease, Compliance, Rent, Maintenance & Chat records into one Evidence PDF."""
    room = _fetch_room_or_404(sb, room_id)
    assert_room_participant(room, caller_id)

    landlord = _fetch_party_profile(sb, str(room["landlord_id"]))
    tenant = _fetch_party_profile(sb, str(room["tenant_id"]))
    prop_raw, prop_summary = _fetch_property_summary(sb, str(room["property_id"]))

    lease: dict[str, Any] | None = None
    lease_id = str(room["lease_id"]) if room.get("lease_id") else None
    if lease_id:
        lease = _verify_lease_belongs_to_room(
            sb,
            lease_id,
            property_id=str(room["property_id"]),
            landlord_id=str(room["landlord_id"]),
            tenant_id=str(room["tenant_id"]),
        )
    else:
        l_rows = (
            sb.table("leases")
            .select("*")
            .eq("property_id", str(room["property_id"]))
            .eq("landlord_id", str(room["landlord_id"]))
            .eq("tenant_id", str(room["tenant_id"]))
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        ).data or []
        if l_rows:
            lease = l_rows[0]
            lease_id = str(lease["id"])

    jurisdiction = str(
        (lease.get("jurisdiction") if lease else None)
        or prop_raw.get("jurisdiction")
        or "islamabad"
    )

    compliance_steps: list[dict[str, Any]] = []
    rent_payments: list[dict[str, Any]] = []
    maintenance_tickets: list[dict[str, Any]] = []

    if lease_id:
        compliance_steps = (
            sb.table("compliance_checklists")
            .select("*")
            .eq("lease_id", lease_id)
            .execute()
        ).data or []
        rent_payments = (
            sb.table("rent_payments")
            .select("*")
            .eq("lease_id", lease_id)
            .order("period_year")
            .order("period_month")
            .execute()
        ).data or []
        maintenance_tickets = (
            sb.table("maintenance_tickets")
            .select("*")
            .eq("lease_id", lease_id)
            .order("created_at")
            .execute()
        ).data or []

    msg_rows = (
        sb.table("chat_messages")
        .select("*")
        .eq("room_id", room_id)
        .order("created_at")
        .execute()
    ).data or []

    sender_ids = {str(m["sender_id"]) for m in msg_rows}
    profiles_map = _profile_name_map(sb, sender_ids)
    enriched_msgs = [
        {
            **m,
            "sender_name": (profiles_map.get(str(m["sender_id"])) or {}).get("full_name")
            or "Participant",
        }
        for m in msg_rows
    ]

    compiled_at = datetime.now(timezone.utc).isoformat()
    pdf_bytes = generate_dispute_evidence_pdf(
        room_id=room_id,
        lease=lease,
        jurisdiction=jurisdiction,
        landlord=landlord,
        tenant=tenant,
        prop=prop_summary.model_dump(),
        compliance_steps=compliance_steps,
        rent_payments=rent_payments,
        maintenance_tickets=maintenance_tickets,
        chat_messages=enriched_msgs,
        compiled_at=compiled_at,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"tenancy_evidence_{room_id[:8]}_{stamp}.pdf"
    storage_prefix = lease_id if lease_id else f"rooms/{room_id}"
    storage_path = f"{storage_prefix}/evidence/{filename}"

    sb.storage.from_(VAULT_BUCKET).upload(
        path=storage_path,
        file=pdf_bytes,
        file_options={"content-type": "application/pdf", "upsert": "true"},
    )

    vault_doc_id: str | None = None
    if lease_id:
        v_res = (
            sb.table("vault_documents")
            .insert(
                {
                    "lease_id": lease_id,
                    "uploaded_by": caller_id,
                    "category": "other",
                    "title": f"Tenancy & Dispute Evidence Dossier ({stamp[:8]})",
                    "storage_path": storage_path,
                    "metadata": {
                        "evidence_dossier": True,
                        "room_id": room_id,
                        "messages_count": len(enriched_msgs),
                        "payments_count": len(rent_payments),
                        "tickets_count": len(maintenance_tickets),
                    },
                }
            )
            .execute()
        )
        if v_res.data:
            vault_doc_id = str(v_res.data[0]["id"])

    if post_chat_notice and lease:
        post_lease_chat_event(
            sb,
            lease=lease,
            sender_id=caller_id,
            message_type="system_event",
            content="Compiled Chronological Tenancy & Dispute Evidence Dossier PDF and archived it in the Vault.",
            action_payload={
                "lease_id": lease_id,
                "room_id": room_id,
                "vault_document_id": vault_doc_id,
                "storage_path": storage_path,
            },
        )
    elif post_chat_notice:
        ensure_lease_chat_room(
            sb,
            property_id=str(room["property_id"]),
            lease_id=lease_id or "",
            landlord_id=str(room["landlord_id"]),
            tenant_id=str(room["tenant_id"]),
        ) if lease_id else None

    sections = [
        "Tenancy & Contracting Parties Summary",
        f"Statutory Compliance Checklist ({len(compliance_steps)} steps)",
        f"Rent Payment Ledger ({len(rent_payments)} periods)",
        f"Maintenance & Repair Log ({len(maintenance_tickets)} tickets)",
        f"Timestamped Chat Archive ({len(enriched_msgs)} messages)",
    ]

    return EvidenceExportResponse(
        room_id=room_id,
        lease_id=lease_id,
        vault_document_id=vault_doc_id,
        storage_path=storage_path,
        signed_url=create_signed_storage_url(sb, VAULT_BUCKET, storage_path),
        filename=filename,
        compiled_at=compiled_at,
        sections_included=sections,
    )
