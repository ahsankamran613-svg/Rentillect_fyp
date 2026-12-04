"""
Rentillect — Escalated Disputes & Lean Admin Console Service (Phase 7)

Implements:
  - Tenant / Landlord dispute escalation (`POST /disputes`, `GET /disputes/mine`)
    with automatic Chronological Evidence PDF attachment.
  - Admin-only mediation queue (`GET/PATCH /admin/disputes`).
  - Admin-only user account moderation (`GET/PATCH /admin/users`) and fraudulent
    listing delisting (`GET /admin/properties`, `PATCH /admin/properties/{id}/delist`).
  - Admin-only master catalog CRUD for verified local Pakistani technicians
    (`vendors`) and statutory `rental_law_provisions` with automatic live
    `pgvector` embedding sync via Modal `/embed`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import HTTPException, status
from supabase import Client

from app.cache import (
    get_cached_area_names,
    get_cached_city_names,
    invalidate_user_auth_cache,
    run_parallel,
)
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
from app.models.chat import DisputeCreateRequest, DisputeOut
from app.services.chat_service import assert_room_participant, export_room_evidence_pdf
from app.services.modal_client import ModalMLUnavailableError, embed_texts
from app.services.vault_service import (
    VAULT_BUCKET,
    _assert_lease_participant,
    create_signed_storage_url,
    create_signed_storage_urls,
    ensure_lease_chat_room,
    post_lease_chat_event,
)


# ---------------------------------------------------------------------------
# Pure Helpers
# ---------------------------------------------------------------------------
def format_law_embedding_passage(
    *,
    jurisdiction: str,
    statute_name: str,
    section_number: str,
    title: str,
    content: str,
) -> str:
    """Format a statutory provision identically to the corpus seeding pipeline."""
    return (
        f"[{jurisdiction.upper()}] {statute_name} — Section {section_number}: "
        f"{title}\n{content.strip()}"
    )


def _format_vector_literal(vec: list[float]) -> str:
    """Serialize a 768-dim float embedding for Supabase pgvector insertion."""
    return "[" + ",".join(f"{float(v):.8f}" for v in vec) + "]"


def _hydrate_disputes(sb: Client, rows: list[dict[str, Any]]) -> list[DisputeOut]:
    if not rows:
        return []

    user_ids: set[str] = set()
    prop_ids: set[str] = set()
    lease_ids: set[str] = set()
    for r in rows:
        if r.get("raised_by"):
            user_ids.add(str(r["raised_by"]))
        if r.get("against_user_id"):
            user_ids.add(str(r["against_user_id"]))
        if r.get("assigned_admin_id"):
            user_ids.add(str(r["assigned_admin_id"]))
        if r.get("property_id"):
            prop_ids.add(str(r["property_id"]))
        if r.get("lease_id"):
            lease_ids.add(str(r["lease_id"]))

    ev_paths = [str(r["evidence_pdf_path"]) for r in rows if r.get("evidence_pdf_path")]
    tasks: list[tuple[str, Any]] = []
    if user_ids:
        tasks.append(
            (
                "profiles",
                lambda: (
                    sb.table("profiles").select("id,full_name").in_("id", list(user_ids)).execute()
                ).data
                or [],
            )
        )
    if prop_ids:
        tasks.append(
            (
                "properties",
                lambda: (
                    sb.table("properties")
                    .select("id,title,jurisdiction")
                    .in_("id", list(prop_ids))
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
                    sb.table("leases").select("id,jurisdiction").in_("id", list(lease_ids)).execute()
                ).data
                or [],
            )
        )
    if ev_paths:
        tasks.append(
            ("signed_urls", lambda: create_signed_storage_urls(sb, VAULT_BUCKET, ev_paths))
        )

    fetched = (
        dict(
            zip(
                (k for k, _ in tasks),
                run_parallel(*(fn for _, fn in tasks)),
                strict=True,
            )
        )
        if tasks
        else {}
    )

    profiles_map = {
        str(p["id"]): str(p.get("full_name") or "User") for p in fetched.get("profiles", [])
    }
    props_map = {str(p["id"]): p for p in fetched.get("properties", [])}
    leases_map = {str(l["id"]): l for l in fetched.get("leases", [])}
    signed_urls: dict[str, str] = fetched.get("signed_urls", {})

    result: list[DisputeOut] = []
    for r in rows:
        prop = props_map.get(str(r.get("property_id") or "")) or {}
        lease = leases_map.get(str(r.get("lease_id") or "")) or {}
        ev_path = str(r["evidence_pdf_path"]) if r.get("evidence_pdf_path") else None
        result.append(
            DisputeOut(
                id=str(r["id"]),
                lease_id=str(r["lease_id"]) if r.get("lease_id") else None,
                property_id=str(r["property_id"]) if r.get("property_id") else None,
                property_title=prop.get("title"),
                jurisdiction=lease.get("jurisdiction") or prop.get("jurisdiction"),
                raised_by=str(r["raised_by"]),
                raised_by_name=profiles_map.get(str(r["raised_by"])),
                against_user_id=str(r["against_user_id"]),
                against_user_name=profiles_map.get(str(r["against_user_id"])),
                category=r["category"],
                description=str(r["description"]),
                evidence_pdf_path=ev_path,
                evidence_pdf_url=signed_urls.get(ev_path) if ev_path else None,
                status=r.get("status") or "open",
                assigned_admin_id=str(r["assigned_admin_id"])
                if r.get("assigned_admin_id")
                else None,
                assigned_admin_name=profiles_map.get(str(r.get("assigned_admin_id") or "")),
                resolution_notes=r.get("resolution_notes"),
                resolved_at=str(r["resolved_at"]) if r.get("resolved_at") else None,
                created_at=str(r["created_at"]) if r.get("created_at") else None,
                updated_at=str(r["updated_at"]) if r.get("updated_at") else None,
            )
        )
    return result


def _has_dispute_relationship(
    sb: Client,
    *,
    caller_id: str,
    against_user_id: str,
    property_id: str | None = None,
) -> bool:
    """Verify `caller_id` and `against_user_id` share a lease, room, application, or reported listing."""
    if property_id:
        p_rows = (
            sb.table("properties")
            .select("id,owner_id")
            .eq("id", property_id)
            .limit(1)
            .execute()
        ).data or []
        if p_rows and str(p_rows[0].get("owner_id")) == str(against_user_id):
            return True

    for landlord_col, tenant_col in (
        (caller_id, against_user_id),
        (against_user_id, caller_id),
    ):
        l_rows = (
            sb.table("leases")
            .select("id")
            .eq("landlord_id", landlord_col)
            .eq("tenant_id", tenant_col)
            .limit(1)
            .execute()
        ).data or []
        if l_rows:
            return True
        r_rows = (
            sb.table("chat_rooms")
            .select("id")
            .eq("landlord_id", landlord_col)
            .eq("tenant_id", tenant_col)
            .limit(1)
            .execute()
        ).data or []
        if r_rows:
            return True

    # Check if either party applied to a property owned by the other
    for owner_uid, applicant_uid in (
        (caller_id, against_user_id),
        (against_user_id, caller_id),
    ):
        owned = (
            sb.table("properties").select("id").eq("owner_id", owner_uid).execute()
        ).data or []
        owned_ids = [str(p["id"]) for p in owned]
        if owned_ids:
            apps = (
                sb.table("applications")
                .select("id")
                .eq("applicant_id", applicant_uid)
                .in_("property_id", owned_ids)
                .limit(1)
                .execute()
            ).data or []
            if apps:
                return True

    return False


# ---------------------------------------------------------------------------
# 1. User Disputes (Landlord / Tenant)
# ---------------------------------------------------------------------------
def create_dispute(
    sb: Client,
    *,
    caller_id: str,
    payload: DisputeCreateRequest,
) -> DisputeOut:
    """Escalate a tenancy dispute and auto-compile/attach the M9 Evidence PDF."""
    lease: dict[str, Any] | None = None
    room_id: str | None = payload.room_id
    property_id: str | None = payload.property_id
    against_user_id: str | None = payload.against_user_id

    if payload.lease_id:
        lease = _assert_lease_participant(sb, payload.lease_id, caller_id)
        property_id = str(lease["property_id"])
        against_user_id = (
            str(lease["tenant_id"])
            if str(lease["landlord_id"]) == str(caller_id)
            else str(lease["landlord_id"])
        )
        if not room_id:
            room_id = ensure_lease_chat_room(
                sb,
                property_id=property_id,
                lease_id=str(lease["id"]),
                landlord_id=str(lease["landlord_id"]),
                tenant_id=str(lease["tenant_id"]),
            )
    elif payload.room_id:
        r_rows = (
            sb.table("chat_rooms").select("*").eq("id", payload.room_id).limit(1).execute()
        ).data or []
        if not r_rows:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat room not found.")
        room = r_rows[0]
        assert_room_participant(room, caller_id)
        property_id = str(room["property_id"])
        against_user_id = (
            str(room["tenant_id"])
            if str(room["landlord_id"]) == str(caller_id)
            else str(room["landlord_id"])
        )
        if room.get("lease_id"):
            l_rows = (
                sb.table("leases").select("*").eq("id", room["lease_id"]).limit(1).execute()
            ).data or []
            if l_rows:
                candidate_lease = l_rows[0]
                if (
                    str(candidate_lease.get("property_id")) == str(room["property_id"])
                    and str(candidate_lease.get("landlord_id")) == str(room["landlord_id"])
                    and str(candidate_lease.get("tenant_id")) == str(room["tenant_id"])
                ):
                    lease = candidate_lease
    else:
        if not against_user_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide a `lease_id`, `room_id`, or `against_user_id` to escalate a dispute.",
            )
        target_profile = (
            sb.table("profiles")
            .select("id")
            .eq("id", against_user_id)
            .limit(1)
            .execute()
        ).data or []
        if not target_profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target user for this dispute does not exist.",
            )
        if not _has_dispute_relationship(
            sb,
            caller_id=caller_id,
            against_user_id=str(against_user_id),
            property_id=property_id,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Disputes can only be filed against a user linked to your lease, "
                    "chat room, tenancy application, or a reported property listing."
                ),
            )

    if str(against_user_id) == str(caller_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot open a dispute against yourself.",
        )

    evidence_pdf_path: str | None = None
    if payload.attach_evidence_pdf and room_id:
        exported = export_room_evidence_pdf(
            sb,
            room_id=room_id,
            caller_id=caller_id,
            post_chat_notice=False,
        )
        evidence_pdf_path = exported.storage_path

    record = {
        "lease_id": str(lease["id"]) if lease else None,
        "property_id": property_id,
        "raised_by": caller_id,
        "against_user_id": against_user_id,
        "category": payload.category,
        "description": payload.description.strip(),
        "evidence_pdf_path": evidence_pdf_path,
        "status": "open",
    }
    inserted = sb.table("disputes").insert(record).execute()
    row = (inserted.data or [{**record, "id": str(uuid.uuid4())}])[0]

    if lease:
        post_lease_chat_event(
            sb,
            lease=lease,
            sender_id=caller_id,
            message_type="system_event",
            content=(
                f"Escalated a '{payload.category.replace('_', ' ')}' dispute to Rentillect Admin Mediation "
                f"(Ref: {str(row['id'])[:8].upper()})."
            ),
            action_payload={
                "dispute_id": str(row["id"]),
                "lease_id": str(lease["id"]),
                "category": payload.category,
                "evidence_pdf_path": evidence_pdf_path,
            },
        )

    return _hydrate_disputes(sb, [row])[0]


def list_my_disputes(sb: Client, *, caller_id: str) -> list[DisputeOut]:
    """Return disputes raised by or filed against the authenticated user."""
    raised, against = run_parallel(
        lambda: (sb.table("disputes").select("*").eq("raised_by", caller_id).execute()).data or [],
        lambda: (sb.table("disputes").select("*").eq("against_user_id", caller_id).execute()).data or [],
    )
    dedup = {str(r["id"]): r for r in [*raised, *against]}
    ordered = sorted(
        dedup.values(),
        key=lambda r: str(r.get("created_at") or ""),
        reverse=True,
    )
    return _hydrate_disputes(sb, ordered)


# ---------------------------------------------------------------------------
# 2. Admin Console Overview & Dispute Mediation
# ---------------------------------------------------------------------------
def get_admin_overview(
    sb: Client,
    *,
    admin_id: str,
    roles: list[str],
) -> AdminOverviewStats:
    """Compute live moderation & mediation counts for the Admin Console in parallel."""
    disputes, users, vendors, laws = run_parallel(
        lambda: sb.table("disputes").select("id,status").execute().data or [],
        lambda: sb.table("profiles").select("id,account_status").execute().data or [],
        lambda: sb.table("vendors").select("id").execute().data or [],
        lambda: sb.table("rental_law_provisions").select("id").execute().data or [],
    )

    return AdminOverviewStats(
        status="authorized",
        admin_id=admin_id,
        roles=list(roles),
        open_disputes_count=sum(1 for d in disputes if d.get("status") == "open"),
        under_mediation_count=sum(1 for d in disputes if d.get("status") == "under_mediation"),
        suspended_users_count=sum(1 for u in users if u.get("account_status") == "suspended"),
        vendors_count=len(vendors),
        laws_count=len(laws),
    )


def list_admin_disputes(
    sb: Client,
    *,
    status_filter: str | None = None,
) -> list[DisputeOut]:
    """List escalated platform disputes for Admin mediation."""
    query = sb.table("disputes").select("*")
    if status_filter and status_filter != "all":
        query = query.eq("status", status_filter)
    rows = query.order("created_at", desc=True).execute().data or []
    return _hydrate_disputes(sb, rows)


def update_admin_dispute(
    sb: Client,
    *,
    dispute_id: str,
    admin_id: str,
    payload: AdminDisputeUpdateRequest,
) -> DisputeOut:
    """Update a dispute's mediation status and record Admin resolution notes."""
    rows = sb.table("disputes").select("*").eq("id", dispute_id).limit(1).execute().data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")
    existing = rows[0]

    clean_notes = (payload.resolution_notes or "").strip() or None
    if payload.status in ("resolved", "dismissed") and (not clean_notes or len(clean_notes) < 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide resolution notes (at least 5 characters) when closing a dispute.",
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    updates: dict[str, Any] = {
        "status": payload.status,
        "assigned_admin_id": admin_id,
        "resolution_notes": clean_notes if clean_notes is not None else existing.get("resolution_notes"),
        "resolved_at": now_iso if payload.status in ("resolved", "dismissed") else None,
    }
    sb.table("disputes").update(updates).eq("id", dispute_id).execute()
    updated = {**existing, **updates}

    if existing.get("lease_id"):
        l_rows = (
            sb.table("leases").select("*").eq("id", existing["lease_id"]).limit(1).execute()
        ).data or []
        if l_rows:
            post_lease_chat_event(
                sb,
                lease=l_rows[0],
                sender_id=admin_id,
                message_type="system_event",
                content=(
                    f"Admin mediation update (Dispute {dispute_id[:8].upper()}): "
                    f"status changed to {payload.status.replace('_', ' ')}."
                ),
                action_payload={
                    "dispute_id": dispute_id,
                    "lease_id": str(existing["lease_id"]),
                    "status": payload.status,
                },
            )

    return _hydrate_disputes(sb, [updated])[0]


# ---------------------------------------------------------------------------
# 3. Admin Moderation (Users & Property Listings)
# ---------------------------------------------------------------------------
def list_admin_users(
    sb: Client,
    *,
    search: str | None = None,
    account_status: str | None = None,
) -> list[AdminUserOut]:
    """List platform accounts with roles and activity counts in parallel."""
    def _fetch_profiles() -> list[dict[str, Any]]:
        query = sb.table("profiles").select("*")
        if account_status in ("active", "suspended"):
            query = query.eq("account_status", account_status)
        return query.order("created_at", desc=True).execute().data or []

    profiles, roles_rows, props, leases, disputes = run_parallel(
        _fetch_profiles,
        lambda: sb.table("user_roles").select("user_id,role").execute().data or [],
        lambda: sb.table("properties").select("id,owner_id").execute().data or [],
        lambda: sb.table("leases").select("id,landlord_id,tenant_id,status").execute().data or [],
        lambda: sb.table("disputes").select("id,raised_by,against_user_id").execute().data or [],
    )
    roles_by_user: dict[str, list[str]] = {}
    for rr in roles_rows:
        uid = str(rr["user_id"])
        roles_by_user.setdefault(uid, []).append(str(rr["role"]))

    needle = (search or "").strip().lower()
    out: list[AdminUserOut] = []
    for p in profiles:
        uid = str(p["id"])
        full_name = str(p.get("full_name") or "Rentillect User")
        cnic = p.get("cnic")
        phone = p.get("phone")
        if needle and needle not in f"{full_name} {cnic or ''} {phone or ''}".lower():
            continue

        props_count = sum(1 for pr in props if str(pr.get("owner_id")) == uid)
        active_leases_count = sum(
            1
            for l in leases
            if l.get("status") == "active"
            and (str(l.get("landlord_id")) == uid or str(l.get("tenant_id")) == uid)
        )
        disputes_count = sum(
            1
            for d in disputes
            if str(d.get("raised_by")) == uid or str(d.get("against_user_id")) == uid
        )

        out.append(
            AdminUserOut(
                id=uid,
                full_name=full_name,
                cnic=cnic,
                phone=phone,
                account_status=p.get("account_status") or "active",
                suspension_reason=p.get("suspension_reason"),
                roles=sorted(set(roles_by_user.get(uid, []))),
                properties_count=props_count,
                active_leases_count=active_leases_count,
                disputes_count=disputes_count,
                created_at=str(p["created_at"]) if p.get("created_at") else None,
            )
        )
    return out


def update_user_account_status(
    sb: Client,
    *,
    target_user_id: str,
    admin_id: str,
    payload: AdminUserStatusUpdateRequest,
) -> AdminUserOut:
    """Suspend or reinstate a user account; blocks self-suspension."""
    if str(target_user_id) == str(admin_id) and payload.account_status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An administrator cannot suspend their own account.",
        )

    rows = (
        sb.table("profiles").select("*").eq("id", target_user_id).limit(1).execute()
    ).data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    clean_reason = (payload.suspension_reason or "").strip() or None
    if payload.account_status == "suspended" and (not clean_reason or len(clean_reason) < 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide a suspension reason (at least 5 characters) when suspending an account.",
        )

    updates = {
        "account_status": payload.account_status,
        "suspension_reason": clean_reason if payload.account_status == "suspended" else None,
    }
    sb.table("profiles").update(updates).eq("id", target_user_id).execute()
    invalidate_user_auth_cache(sb, str(target_user_id))

    merged = {**rows[0], **updates}
    uid = str(target_user_id)
    role_rows, prop_rows, landlord_active, tenant_active, raised_disputes, against_disputes = run_parallel(
        lambda: sb.table("user_roles").select("role").eq("user_id", uid).execute().data or [],
        lambda: sb.table("properties").select("id").eq("owner_id", uid).execute().data or [],
        lambda: sb.table("leases").select("id").eq("landlord_id", uid).eq("status", "active").execute().data or [],
        lambda: sb.table("leases").select("id").eq("tenant_id", uid).eq("status", "active").execute().data or [],
        lambda: sb.table("disputes").select("id").eq("raised_by", uid).execute().data or [],
        lambda: sb.table("disputes").select("id").eq("against_user_id", uid).execute().data or [],
    )
    roles = sorted({str(r["role"]) for r in role_rows if r.get("role")})
    props_count = len(prop_rows)
    active_lease_ids = {str(r["id"]) for r in [*landlord_active, *tenant_active]}
    dispute_ids = {str(r["id"]) for r in [*raised_disputes, *against_disputes]}

    return AdminUserOut(
        id=uid,
        full_name=str(merged.get("full_name") or "Rentillect User"),
        cnic=merged.get("cnic"),
        phone=merged.get("phone"),
        account_status=merged.get("account_status") or "active",
        suspension_reason=merged.get("suspension_reason"),
        roles=roles,
        properties_count=props_count,
        active_leases_count=len(active_lease_ids),
        disputes_count=len(dispute_ids),
        created_at=str(merged["created_at"]) if merged.get("created_at") else None,
    )


def list_admin_properties(
    sb: Client,
    *,
    status_filter: str | None = None,
    search: str | None = None,
) -> list[AdminPropertyOut]:
    """List property listings for Admin trust moderation and delisting."""
    query = sb.table("properties").select("*")
    if status_filter and status_filter != "all":
        query = query.eq("status", status_filter)
    rows = query.order("created_at", desc=True).execute().data or []

    owner_ids = {str(r["owner_id"]) for r in rows if r.get("owner_id")}
    city_ids = {int(r["city_id"]) for r in rows if r.get("city_id") is not None}
    area_ids = {int(r["area_id"]) for r in rows if r.get("area_id") is not None}
    cities, areas, o_rows = run_parallel(
        lambda: get_cached_city_names(sb, city_ids),
        lambda: get_cached_area_names(sb, area_ids),
        lambda: (
            sb.table("profiles").select("id,full_name").in_("id", list(owner_ids)).execute().data
            or []
        )
        if owner_ids
        else [],
    )
    owners = {str(o["id"]): str(o.get("full_name") or "Landlord") for o in o_rows}

    needle = (search or "").strip().lower()
    out: list[AdminPropertyOut] = []
    for r in rows:
        city_name = cities.get(int(r["city_id"])) if r.get("city_id") else None
        area_name = areas.get(int(r["area_id"])) if r.get("area_id") else None
        owner_name = owners.get(str(r["owner_id"]))
        if needle and needle not in f"{r.get('title', '')} {city_name or ''} {area_name or ''} {owner_name or ''}".lower():
            continue
        out.append(
            AdminPropertyOut(
                id=str(r["id"]),
                owner_id=str(r["owner_id"]),
                owner_name=owner_name,
                title=str(r["title"]),
                property_type=str(r["property_type"]),
                status=str(r["status"]),
                city_name=city_name,
                area_name=area_name,
                jurisdiction=str(r["jurisdiction"]),
                rent_amount=float(r["rent_amount"]),
                created_at=str(r["created_at"]) if r.get("created_at") else None,
            )
        )
    return out


def delist_admin_property(
    sb: Client,
    *,
    property_id: str,
    admin_id: str,  # noqa: ARG001
    payload: AdminPropertyDelistRequest | None = None,  # noqa: ARG001
) -> AdminPropertyOut:
    """Forcibly delist a fraudulent or reported property listing."""
    rows = sb.table("properties").select("*").eq("id", property_id).limit(1).execute().data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    sb.table("properties").update({"status": "delisted"}).eq("id", property_id).execute()
    prop = {**rows[0], "status": "delisted"}

    city_name = None
    if prop.get("city_id") is not None:
        c_rows = (
            sb.table("cities").select("name").eq("id", prop["city_id"]).limit(1).execute().data
            or []
        )
        if c_rows:
            city_name = str(c_rows[0]["name"])
    area_name = None
    if prop.get("area_id") is not None:
        a_rows = (
            sb.table("areas").select("name").eq("id", prop["area_id"]).limit(1).execute().data
            or []
        )
        if a_rows:
            area_name = str(a_rows[0]["name"])
    owner_name = None
    if prop.get("owner_id"):
        o_rows = (
            sb.table("profiles")
            .select("full_name")
            .eq("id", prop["owner_id"])
            .limit(1)
            .execute()
            .data
            or []
        )
        if o_rows:
            owner_name = str(o_rows[0].get("full_name") or "Landlord")

    return AdminPropertyOut(
        id=str(prop["id"]),
        owner_id=str(prop["owner_id"]),
        owner_name=owner_name,
        title=str(prop["title"]),
        property_type=str(prop["property_type"]),
        status="delisted",
        city_name=city_name,
        area_name=area_name,
        jurisdiction=str(prop["jurisdiction"]),
        rent_amount=float(prop["rent_amount"]),
        created_at=str(prop["created_at"]) if prop.get("created_at") else None,
    )


# ---------------------------------------------------------------------------
# 4. Admin Master Data Catalog — Verified Local Vendors (Used Live by Module 8)
# ---------------------------------------------------------------------------
def _hydrate_vendors(sb: Client, rows: list[dict[str, Any]]) -> list[AdminVendorOut]:
    city_ids = {int(r["city_id"]) for r in rows if r.get("city_id") is not None}
    cities = get_cached_city_names(sb, city_ids)
    return [
        AdminVendorOut(
            id=str(r["id"]),
            name=str(r["name"]),
            phone=str(r["phone"]),
            specialty=r["specialty"],
            city_id=int(r["city_id"]),
            city_name=cities.get(int(r["city_id"])),
            service_areas=[str(a) for a in (r.get("service_areas") or [])],
            visit_fee_pkr=(
                float(r["visit_fee_pkr"])
                if r.get("visit_fee_pkr") is not None
                else 1000.0
            ),
            rating=(
                float(r["rating"])
                if r.get("rating") is not None
                else 4.5
            ),
            is_available=bool(r.get("is_available", True)),
            created_at=str(r["created_at"]) if r.get("created_at") else None,
        )
        for r in rows
    ]


def list_admin_vendors(
    sb: Client,
    *,
    city_id: int | None = None,
    specialty: str | None = None,
) -> list[AdminVendorOut]:
    query = sb.table("vendors").select("*")
    if city_id is not None:
        query = query.eq("city_id", city_id)
    if specialty and specialty != "all":
        query = query.eq("specialty", specialty)
    rows = query.order("created_at", desc=True).execute().data or []
    return _hydrate_vendors(sb, rows)


def create_admin_vendor(
    sb: Client,
    *,
    payload: AdminVendorCreateRequest,
) -> AdminVendorOut:
    city_rows = sb.table("cities").select("id").eq("id", payload.city_id).limit(1).execute().data or []
    if not city_rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Selected city does not exist.",
        )

    clean_areas = [a.strip() for a in payload.service_areas if a and a.strip()]
    record = {
        "name": payload.name.strip(),
        "phone": payload.phone.strip(),
        "specialty": payload.specialty,
        "city_id": payload.city_id,
        "service_areas": clean_areas,
        "visit_fee_pkr": round(float(payload.visit_fee_pkr), 2),
        "rating": round(float(payload.rating), 1),
        "is_available": payload.is_available,
    }
    inserted = sb.table("vendors").insert(record).execute()
    row = (inserted.data or [{**record, "id": str(uuid.uuid4())}])[0]
    return _hydrate_vendors(sb, [row])[0]


def update_admin_vendor(
    sb: Client,
    *,
    vendor_id: str,
    payload: AdminVendorUpdateRequest,
) -> AdminVendorOut:
    existing = sb.table("vendors").select("*").eq("id", vendor_id).limit(1).execute().data or []
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "city_id" in updates and updates["city_id"] is not None:
        c_rows = sb.table("cities").select("id").eq("id", updates["city_id"]).limit(1).execute().data or []
        if not c_rows:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Selected city does not exist.",
            )
    if "service_areas" in updates and updates["service_areas"] is not None:
        updates["service_areas"] = [a.strip() for a in updates["service_areas"] if a and a.strip()]
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
    if "phone" in updates and updates["phone"] is not None:
        updates["phone"] = updates["phone"].strip()

    if updates:
        sb.table("vendors").update(updates).eq("id", vendor_id).execute()
    merged = {**existing[0], **updates}
    return _hydrate_vendors(sb, [merged])[0]


def delete_admin_vendor(sb: Client, *, vendor_id: str) -> dict[str, Any]:
    existing = sb.table("vendors").select("id").eq("id", vendor_id).limit(1).execute().data or []
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")
    try:
        sb.table("vendors").delete().eq("id", vendor_id).execute()
    except Exception as exc:
        msg = str(exc).lower()
        if "23503" in msg or "foreign key" in msg or "violates" in msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete this technician while referenced by maintenance tickets. Mark them unavailable instead.",
            ) from exc
        raise
    return {"deleted": True, "id": vendor_id}


# ---------------------------------------------------------------------------
# 5. Admin Master Data Catalog — Rental Law Provisions (Auto-Embed via Modal)
# ---------------------------------------------------------------------------
def _hydrate_law(row: dict[str, Any]) -> AdminLawOut:
    has_emb = (
        bool(row["has_embedding"])
        if "has_embedding" in row and row["has_embedding"] is not None
        else bool(row.get("embedding"))
    )
    return AdminLawOut(
        id=int(row["id"]),
        jurisdiction=row["jurisdiction"],
        statute_name=str(row["statute_name"]),
        section_number=str(row["section_number"]),
        title=str(row["title"]),
        category=row["category"],
        content=str(row["content"]),
        is_precedent=bool(row.get("is_precedent", False)),
        has_embedding=has_emb,
    )


def list_admin_laws(
    sb: Client,
    *,
    jurisdiction: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[AdminLawOut]:
    rows: list[dict[str, Any]] | None = None
    try:
        summary_query = sb.table("rental_law_provisions_summary").select(
            "id,jurisdiction,statute_name,section_number,title,category,content,is_precedent,has_embedding"
        )
        if jurisdiction and jurisdiction != "all":
            summary_query = summary_query.eq("jurisdiction", jurisdiction)
        if category and category != "all":
            summary_query = summary_query.eq("category", category)
        summary_rows = summary_query.order("id", desc=True).execute().data or []
        if summary_rows:
            rows = summary_rows
    except Exception:
        rows = None

    if rows is None:
        query = sb.table("rental_law_provisions").select(
            "id,jurisdiction,statute_name,section_number,title,category,content,is_precedent,embedding"
        )
        if jurisdiction and jurisdiction != "all":
            query = query.eq("jurisdiction", jurisdiction)
        if category and category != "all":
            query = query.eq("category", category)
        rows = query.order("id", desc=True).execute().data or []

    needle = (search or "").strip().lower()
    filtered = [
        r
        for r in rows
        if not needle
        or needle
        in f"{r.get('statute_name', '')} {r.get('section_number', '')} {r.get('title', '')} {r.get('content', '')}".lower()
    ]
    return [_hydrate_law(r) for r in filtered]


def create_admin_law(
    sb: Client,
    *,
    payload: AdminLawCreateRequest,
) -> AdminLawOut:
    """Insert a statutory provision and immediately embed it via Modal `/embed`."""
    passage = format_law_embedding_passage(
        jurisdiction=payload.jurisdiction,
        statute_name=payload.statute_name,
        section_number=payload.section_number,
        title=payload.title,
        content=payload.content,
    )
    try:
        embeddings = embed_texts([passage], mode="passage")
    except ModalMLUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot embed legal provision because Modal ML service is unavailable: {exc}",
        ) from exc

    record = {
        "jurisdiction": payload.jurisdiction,
        "statute_name": payload.statute_name.strip(),
        "section_number": payload.section_number.strip(),
        "title": payload.title.strip(),
        "category": payload.category,
        "content": payload.content.strip(),
        "is_precedent": payload.is_precedent,
        "embedding": _format_vector_literal(embeddings[0]),
    }
    inserted = sb.table("rental_law_provisions").insert(record).execute()
    row = (inserted.data or [{**record, "id": 1}])[0]
    return _hydrate_law(row)


def update_admin_law(
    sb: Client,
    *,
    law_id: int,
    payload: AdminLawUpdateRequest,
) -> AdminLawOut:
    """Update a statutory provision and re-embed via Modal `/embed` if legal text changed."""
    existing_rows = (
        sb.table("rental_law_provisions").select("*").eq("id", law_id).limit(1).execute()
    ).data or []
    if not existing_rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Legal provision not found.")
    existing = existing_rows[0]

    updates = payload.model_dump(exclude_unset=True)
    for field in ("statute_name", "section_number", "title", "content"):
        if field in updates and isinstance(updates[field], str):
            updates[field] = updates[field].strip()

    merged = {**existing, **updates}
    text_changed = any(
        k in updates for k in ("jurisdiction", "statute_name", "section_number", "title", "content")
    )
    if text_changed:
        passage = format_law_embedding_passage(
            jurisdiction=str(merged["jurisdiction"]),
            statute_name=str(merged["statute_name"]),
            section_number=str(merged["section_number"]),
            title=str(merged["title"]),
            content=str(merged["content"]),
        )
        try:
            embeddings = embed_texts([passage], mode="passage")
        except ModalMLUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Cannot re-embed legal provision because Modal ML service is unavailable: {exc}",
            ) from exc
        updates["embedding"] = _format_vector_literal(embeddings[0])
        merged["embedding"] = updates["embedding"]

    if updates:
        sb.table("rental_law_provisions").update(updates).eq("id", law_id).execute()
    return _hydrate_law(merged)


def delete_admin_law(sb: Client, *, law_id: int) -> dict[str, Any]:
    existing = (
        sb.table("rental_law_provisions").select("id").eq("id", law_id).limit(1).execute()
    ).data or []
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Legal provision not found.")
    sb.table("rental_law_provisions").delete().eq("id", law_id).execute()
    return {"deleted": True, "id": law_id}
