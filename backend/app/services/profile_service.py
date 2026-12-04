"""
Rentillect — Profile & Dual-Role Service (Phase 1 / Module 1)

Handles Supabase persistence for `profiles` and `user_roles`, auto-provisioning
profile rows on first authenticated request, validating secondary role grants
(strictly blocking `admin` self-assignment), and computing dashboard counts.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.cache import (
    get_cached_user_auth,
    invalidate_user_auth_cache,
    run_parallel,
    set_cached_user_auth,
)
from app.models.profile import (
    DashboardSummary,
    ProfileOut,
    ProfileUpdateRequest,
    UserRole,
)

SELF_GRANTABLE_ROLES: frozenset[str] = frozenset({"landlord", "tenant"})


def _safe_count(sb: Client, table_name: str, filters: dict[str, Any] | None = None) -> int:
    """Execute a lightweight HEAD count query, returning 0 on missing/empty results."""
    try:
        query = sb.table(table_name).select("id", count="exact", head=True)
        if filters:
            for col, val in filters.items():
                query = query.eq(col, val)
        response = query.execute()
        return int(response.count or 0)
    except Exception:
        return 0


def _extract_valid_roles(rows: list[dict[str, Any]]) -> list[UserRole]:
    roles: list[UserRole] = []
    for row in rows:
        role = row.get("role")
        if role in ("landlord", "tenant", "admin") and role not in roles:
            roles.append(role)
    return roles


def get_user_roles(sb: Client, user_id: str) -> list[UserRole]:
    """Fetch all granted roles for a user from `user_roles`."""
    response = (
        sb.table("user_roles")
        .select("role")
        .eq("user_id", user_id)
        .execute()
    )
    return _extract_valid_roles(response.data or [])


def get_or_create_profile_and_roles(
    sb: Client,
    *,
    user_id: str,
    email: str | None = None,
    full_name: str | None = None,
    initial_role: str | None = None,
) -> tuple[ProfileOut, list[UserRole]]:
    """Fetch the user's profile and roles, auto-creating the profile on first login.

    Uses a short-lived in-memory TTL cache (30s, invalidated on writes) and a
    PostgREST embedded `user_roles(role)` join to collapse auth context lookup
    to 0–1 DB round-trips per request.

    If Supabase Auth created a new user with `user_metadata.initial_role` set to
    `'landlord'` or `'tenant'`, that initial role is seeded once. `'admin'` is
    never auto-provisioned from client-controlled signup metadata.
    """
    cached = get_cached_user_auth(sb, user_id)
    if cached is not None:
        return cached

    profile_res = (
        sb.table("profiles")
        .select("*, user_roles(role)")
        .eq("id", user_id)
        .limit(1)
        .execute()
    )
    rows = profile_res.data or []
    embedded_roles: list[dict[str, Any]] | None = None

    if rows:
        profile_row = dict(rows[0])
        raw_embedded = profile_row.pop("user_roles", None)
        if isinstance(raw_embedded, list):
            embedded_roles = raw_embedded
    else:
        fallback_name = (full_name or "").strip()
        if not fallback_name and email:
            fallback_name = email.split("@", 1)[0].replace(".", " ").title()
        if not fallback_name:
            fallback_name = "Rentillect User"

        payload = {"id": user_id, "full_name": fallback_name[:150]}
        table_client = sb.table("profiles")
        if hasattr(table_client, "upsert"):
            try:
                inserted = table_client.upsert(
                    payload,
                    on_conflict="id",
                    ignore_duplicates=True,
                ).execute()
            except TypeError:
                inserted = table_client.upsert(payload, on_conflict="id").execute()
            if inserted.data:
                profile_row = dict(inserted.data[0])
            else:
                refetch = (
                    sb.table("profiles").select("*").eq("id", user_id).limit(1).execute().data
                    or []
                )
                profile_row = dict(refetch[0]) if refetch else payload
        else:
            try:
                inserted = table_client.insert(payload).execute()
                profile_row = dict((inserted.data or [payload])[0])
            except Exception as exc:
                msg = str(exc).lower()
                if "23505" in msg or "duplicate" in msg or "unique" in msg:
                    refetch = (
                        sb.table("profiles").select("*").eq("id", user_id).limit(1).execute().data
                        or []
                    )
                    profile_row = dict(refetch[0]) if refetch else payload
                else:
                    raise

    roles = (
        _extract_valid_roles(embedded_roles)
        if embedded_roles is not None
        else get_user_roles(sb, user_id)
    )

    # Seed initial non-admin role on first login if signup metadata supplied one
    normalized_initial = (initial_role or "").strip().lower()
    if not roles and normalized_initial in SELF_GRANTABLE_ROLES:
        sb.table("user_roles").upsert(
            {"user_id": user_id, "role": normalized_initial},
            on_conflict="user_id,role",
        ).execute()
        roles = [normalized_initial]  # type: ignore[list-item]

    profile_out = ProfileOut.model_validate(profile_row)
    set_cached_user_auth(sb, user_id, profile_out, roles)
    return profile_out, roles


def get_dashboard_summary(sb: Client, user_id: str, roles: list[UserRole]) -> DashboardSummary:
    """Compute lightweight summary counts for the user's active roles in parallel."""
    role_set = set(roles)
    is_landlord = "landlord" in role_set
    is_tenant = "tenant" in role_set
    is_admin = "admin" in role_set

    tasks: list[tuple[str, Any]] = []
    if is_landlord:
        tasks.append(("properties", lambda: _safe_count(sb, "properties", {"owner_id": user_id})))
        tasks.append(
            ("landlord_leases", lambda: _safe_count(sb, "leases", {"landlord_id": user_id, "status": "active"}))
        )
    if is_tenant:
        tasks.append(("applications", lambda: _safe_count(sb, "applications", {"applicant_id": user_id})))
        tasks.append(
            ("tenant_leases", lambda: _safe_count(sb, "leases", {"tenant_id": user_id, "status": "active"}))
        )
    if is_admin:
        tasks.append(("disputes", lambda: _safe_count(sb, "disputes", {"status": "open"})))
    else:
        tasks.append(
            ("disputes", lambda: _safe_count(sb, "disputes", {"raised_by": user_id, "status": "open"}))
        )

    values = run_parallel(*(fn for _, fn in tasks))
    counts = dict(zip((key for key, _ in tasks), values, strict=True))

    return DashboardSummary(
        properties_count=counts.get("properties", 0),
        applications_count=counts.get("applications", 0),
        active_leases_count=counts.get("landlord_leases", 0) + counts.get("tenant_leases", 0),
        open_disputes_count=counts.get("disputes", 0),
    )


def update_profile(sb: Client, user_id: str, payload: ProfileUpdateRequest) -> ProfileOut:
    """Persist validated Pakistani profile and optional banking fields."""
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        existing = (
            sb.table("profiles")
            .select("*")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        if not existing.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")
        return ProfileOut.model_validate(existing.data[0])

    try:
        response = (
            sb.table("profiles")
            .update(update_data)
            .eq("id", user_id)
            .execute()
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "duplicate" in msg or "unique" in msg or "23505" in msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This CNIC is already registered to another account.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update profile.",
        ) from exc

    if not response.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    invalidate_user_auth_cache(sb, user_id)
    return ProfileOut.model_validate(response.data[0])


def grant_secondary_role(
    sb: Client,
    user_id: str,
    current_roles: list[UserRole],
    requested_role: str,
) -> list[UserRole]:
    """Grant the caller's second role (`landlord` or `tenant`).

    Security invariant: `admin` self-grant is strictly forbidden (HTTP 403).
    """
    normalized = requested_role.strip().lower()
    if normalized == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role cannot be self-granted.",
        )

    if normalized not in SELF_GRANTABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Role must be either 'landlord' or 'tenant'.",
        )

    if normalized not in current_roles:
        sb.table("user_roles").upsert(
            {"user_id": user_id, "role": normalized},
            on_conflict="user_id,role",
        ).execute()
        invalidate_user_auth_cache(sb, user_id)

    return get_user_roles(sb, user_id)
