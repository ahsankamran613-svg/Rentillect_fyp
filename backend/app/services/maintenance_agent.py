"""
Rentillect — Autonomous Maintenance & Repair Agent Service (Phase 6 / Module 8)

Executes Rentillect's 4-step cross-module agentic repair workflow:
  1. **Lease & Pakistani Law Lookup:** Calls `match_lease_clauses(complaint, lease_id, 3)`
     (using Modal `/embed`) AND `legal_retriever.retrieve_statutes(complaint, jurisdiction, 2)`
     to ground liability in the tenant's actual lease clauses + governing Pakistani statute.
  2. **Forced-JSON Gemini Triage:** Classifies English or Roman Urdu complaints into
     `category`, `urgency`, `responsibility` (`landlord`|`tenant`|`shared`),
     `responsibility_reasoning`, PKR cost range, and an approval message draft.
     Follows Rentillect's Zero-Fake-Fallback rule (raises HTTP 503 if Modal/Gemini fail).
  3. **Sector-Aware Vendor Matching:** Queries `vendors` in the property's city & specialty,
     prioritizing technicians serving the property's exact sector/area, then `rating DESC`.
  4. **Human-in-the-Loop Dispatch & M7 Sync:** Saves ticket as `awaiting_approval`,
     posts interactive `maintenance_card` to Chat, and on completion syncs tenant-liable
     repairs (`deduct_from_security=TRUE`) straight into Module 7 Security Settlements.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any
import uuid

from fastapi import HTTPException, status
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError
from supabase import Client

from app.models.lease_ai import RetrievedLawProvision
from app.models.maintenance import (
    CitedRepairClause,
    CitedRepairStatute,
    MaintenanceCategory,
    MaintenanceTicketOut,
    MaintenanceTriageResult,
    TicketDecisionRequest,
    VendorOut,
)
from app.services.file_validation import IMAGE_ONLY_MIMES, validate_uploaded_file
from app.services.gemini_client import GeminiUnavailableError, generate_content_with_fallback
from app.services.lease_service import _fetch_party_profile, _fetch_property_summary
from app.services.legal_retriever import retrieve_statutes
from app.services.modal_client import ModalMLUnavailableError, embed_texts
from app.services.payment_service import sync_draft_settlement_maintenance
from app.services.vault_service import (
    _assert_lease_participant,
    create_signed_storage_url,
    create_signed_storage_urls,
    ensure_lease_chat_room,
    post_lease_chat_event,
)

logger = logging.getLogger(__name__)

CHAT_ATTACHMENTS_BUCKET = "chat-attachments"
MAX_PHOTO_BYTES = 10 * 1024 * 1024  # 10 MB per photo
MAX_TICKET_PHOTOS = 4
ALLOWED_PHOTO_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


# ---------------------------------------------------------------------------
# Pure Vendor Ranking & Responsibility Helpers (Directly Unit-Testable)
# ---------------------------------------------------------------------------
def rank_vendors(
    vendor_rows: list[dict[str, Any]],
    *,
    area_name: str | None,
    specialty: str | None = None,
    top_k: int = 3,
) -> list[VendorOut]:
    """Rank available city technicians prioritizing exact specialty, sector match, and rating.

    Ordering:
      1. Exact specialty match (when fallback general pool is also present)
      2. Property's `area_name` present in `vendor.service_areas` (case-insensitive)
      3. `rating DESC`
      4. `visit_fee_pkr ASC`
    """
    normalized_area = (area_name or "").strip().lower()
    available = [v for v in vendor_rows if v.get("is_available", True)]

    scored: list[tuple[tuple[int, int, float, float, str], VendorOut]] = []
    for row in available:
        areas = [str(a) for a in (row.get("service_areas") or [])]
        serves_area = bool(
            normalized_area and any(a.strip().lower() == normalized_area for a in areas)
        )
        exact_spec = 0 if (not specialty or str(row.get("specialty")) == specialty) else 1
        rating = float(row["rating"]) if row.get("rating") is not None else 4.0
        visit_fee = float(row["visit_fee_pkr"]) if row.get("visit_fee_pkr") is not None else 1000.0

        out = VendorOut(
            id=str(row["id"]),
            name=str(row["name"]),
            phone=str(row["phone"]),
            specialty=row["specialty"],
            city_id=int(row["city_id"]),
            service_areas=areas,
            visit_fee_pkr=visit_fee,
            rating=rating,
            is_available=bool(row.get("is_available", True)),
            serves_property_area=serves_area,
        )
        sort_key = (exact_spec, 0 if serves_area else 1, -rating, visit_fee, out.name.lower())
        scored.append((sort_key, out))

    scored.sort(key=lambda item: item[0])
    return [item[1] for item in scored[: max(1, top_k)]]


def should_deduct_from_security(
    *,
    responsibility: str | None,
    explicit_flag: bool | None,
) -> bool:
    """Resolve whether a completed repair cost flows into Security Deposit deductions.

    If landlord explicitly sets `deduct_from_security`, honor that decision; otherwise
    auto-default to `True` for `tenant`-liable repairs and `False` for `landlord`/`shared`.
    """
    if explicit_flag is not None:
        return bool(explicit_flag)
    return str(responsibility or "").lower() == "tenant"


# ---------------------------------------------------------------------------
# Step 1: Cross-Module Lease Clauses + Pakistani Statute Lookup
# ---------------------------------------------------------------------------
def lookup_lease_and_law_context(
    sb: Client,
    *,
    lease: dict[str, Any],
    complaint: str,
) -> tuple[list[CitedRepairClause], list[RetrievedLawProvision]]:
    """Fetch top-3 relevant lease clauses + top-2 jurisdiction-filtered Pakistani statutes."""
    lease_id = str(lease["id"])
    jurisdiction = str(lease["jurisdiction"])

    try:
        query_vec = embed_texts([complaint], mode="query")[0]
    except ModalMLUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Maintenance AI embedding service unavailable: {exc}",
        ) from exc

    cited_clauses: list[CitedRepairClause] = []
    try:
        clause_resp = sb.rpc(
            "match_lease_clauses",
            {
                "query_embedding": query_vec,
                "target_lease_id": lease_id,
                "match_count": 3,
            },
        ).execute()
        for row in clause_resp.data or []:
            cited_clauses.append(
                CitedRepairClause(
                    clause_index=int(row["clause_index"]),
                    clause_heading=row.get("clause_heading"),
                    excerpt=str(row.get("anonymized_text") or "")[:360],
                )
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("match_lease_clauses lookup skipped for lease %s: %s", lease_id, exc)

    try:
        statutes = retrieve_statutes(complaint, jurisdiction, stage1_k=10, top_k=2)
    except ModalMLUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Maintenance AI legal retrieval service unavailable: {exc}",
        ) from exc

    return cited_clauses, statutes


# ---------------------------------------------------------------------------
# Step 2: Forced-JSON Gemini Maintenance Triage
# ---------------------------------------------------------------------------
def run_gemini_maintenance_triage(
    *,
    complaint: str,
    jurisdiction: str,
    property_title: str,
    area_name: str | None,
    city_name: str | None,
    cited_clauses: list[CitedRepairClause],
    statutes: list[RetrievedLawProvision],
) -> MaintenanceTriageResult:
    """Invoke Gemini with strict Pydantic `MaintenanceTriageResult` JSON output."""
    clauses_block = (
        "\n".join(
            f"- Clause {c.clause_index} ({c.clause_heading or 'Lease Clause'}): {c.excerpt}"
            for c in cited_clauses
        )
        if cited_clauses
        else "No ingested lease clauses yet — rely on standard Pakistani residential tenancy law below."
    )
    statutes_block = (
        "\n".join(
            f"- {s.statute_name} ({s.section_number} — {s.title}): {s.content[:550]}"
            for s in statutes
        )
        if statutes
        else "Apply general Pakistani residential tenancy principles (structural/major repairs: landlord; minor consumables/tenant misuse: tenant)."
    )

    prompt = (
        "You are Rentillect's Autonomous Maintenance & Pakistani Tenancy Legal Triage Agent.\n"
        "A tenant has submitted a residential maintenance complaint (may be in English or Roman Urdu).\n"
        "Analyze the complaint against the tenant's actual lease clauses and governing Pakistani statute.\n\n"
        f"Jurisdiction: {jurisdiction.upper()}\n"
        f"Property: {property_title} ({area_name or 'Local Area'}, {city_name or 'Pakistan'})\n"
        f"Tenant Complaint: {complaint}\n\n"
        f"Relevant Lease Clauses:\n{clauses_block}\n\n"
        f"Governing Pakistani Statutory Provisions:\n{statutes_block}\n\n"
        "Instructions:\n"
        "1. Pick the exact `category` from: plumbing, electrical, hvac_ac, structural_seepage, gas_geyser, carpentry, general.\n"
        "   (e.g., roof/wall water leakage or seepage -> structural_seepage; geyser/gas leak -> gas_geyser; AC cooling -> hvac_ac).\n"
        "2. Pick `urgency`: low, medium, high, or emergency (gas leaks, major flooding, exposed live wiring -> emergency).\n"
        "3. Assign `responsibility`: landlord, tenant, or shared.\n"
        "   - Structural defects, roof/ceiling seepage, concealed pipes/wiring, main water motor -> landlord.\n"
        "   - Routine consumables (bulbs, washers, fuse, AC filter wash) or tenant-caused breakage -> tenant.\n"
        "   - Cite the exact Clause number (if provided above) and Statute + Section number in `responsibility_reasoning`.\n"
        "4. Estimate realistic Pakistani market repair cost in PKR (`estimated_cost_min` <= `estimated_cost_max`).\n"
        "5. Write a concise, respectful `approval_draft` message to the Landlord summarizing the issue, legal liability, and estimated PKR range.\n"
        "Return strict JSON matching the schema."
    )

    try:
        response, _model = generate_content_with_fallback(
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=MaintenanceTriageResult,
            ),
        )
        raw_text = getattr(response, "text", None) or ""
        if hasattr(response, "parsed") and isinstance(response.parsed, MaintenanceTriageResult):
            triage = response.parsed
        else:
            triage = MaintenanceTriageResult.model_validate_json(raw_text)
    except (GeminiUnavailableError, genai_errors.APIError, ValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Maintenance AI triage service unavailable: {exc}",
        ) from exc

    if triage.estimated_cost_max < triage.estimated_cost_min:
        triage = triage.model_copy(update={"estimated_cost_max": triage.estimated_cost_min})
    return triage


# ---------------------------------------------------------------------------
# Vendor Lookup & Ticket Hydration
# ---------------------------------------------------------------------------
def _fetch_city_vendors_raw(sb: Client, city_id: int) -> list[dict[str, Any]]:
    return (
        sb.table("vendors")
        .select("*")
        .eq("city_id", city_id)
        .eq("is_available", True)
        .execute()
    ).data or []


def _match_vendors_for_ticket(
    sb: Client,
    *,
    city_id: int,
    area_name: str | None,
    category: str | None,
    top_k: int = 3,
) -> list[VendorOut]:
    city_vendors = _fetch_city_vendors_raw(sb, city_id)
    if not city_vendors:
        return []
    if category and category != "general":
        spec_pool = [v for v in city_vendors if str(v.get("specialty")) == category]
        if spec_pool:
            return rank_vendors(spec_pool, area_name=area_name, specialty=category, top_k=top_k)
    return rank_vendors(city_vendors, area_name=area_name, specialty=category, top_k=top_k)


def _build_vendor_out(row: dict[str, Any], *, area_name: str | None) -> VendorOut:
    """Hydrate a single `vendors` DB row directly without filtering by `is_available`."""
    normalized_area = (area_name or "").strip().lower()
    areas = [str(a) for a in (row.get("service_areas") or [])]
    serves_area = bool(
        normalized_area and any(a.strip().lower() == normalized_area for a in areas)
    )
    rating = float(row["rating"]) if row.get("rating") is not None else 4.0
    visit_fee = float(row["visit_fee_pkr"]) if row.get("visit_fee_pkr") is not None else 1000.0
    return VendorOut(
        id=str(row["id"]),
        name=str(row["name"]),
        phone=str(row["phone"]),
        specialty=row["specialty"],
        city_id=int(row["city_id"]),
        service_areas=areas,
        visit_fee_pkr=visit_fee,
        rating=rating,
        is_available=bool(row.get("is_available", True)),
        serves_property_area=serves_area,
    )


def _fetch_vendor_by_id(
    sb: Client,
    vendor_id: str | None,
    *,
    area_name: str | None,
) -> VendorOut | None:
    if not vendor_id:
        return None
    rows = sb.table("vendors").select("*").eq("id", vendor_id).limit(1).execute().data or []
    if not rows:
        return None
    return _build_vendor_out(rows[0], area_name=area_name)


def _hydrate_ticket(
    sb: Client,
    row: dict[str, Any],
    *,
    city_id: int,
    area_name: str | None,
    cited_clauses: list[CitedRepairClause] | None = None,
    cited_statutes: list[CitedRepairStatute] | None = None,
    matched_vendors: list[VendorOut] | None = None,
    profiles_map: dict[str, dict[str, Any]] | None = None,
    vendors_by_id: dict[str, VendorOut] | None = None,
    city_vendors_raw: list[dict[str, Any]] | None = None,
    signed_urls: dict[str, str] | None = None,
) -> MaintenanceTicketOut:
    photo_paths = [str(p) for p in (row.get("photo_paths") or [])]
    if signed_urls is not None:
        photo_urls = [signed_urls[path] for path in photo_paths if path in signed_urls]
    else:
        photo_urls = [
            url
            for path in photo_paths
            if (url := create_signed_storage_url(sb, CHAT_ATTACHMENTS_BUCKET, path))
        ]

    reporter_id = str(row["reported_by"])
    reporter = (
        profiles_map.get(reporter_id, {"id": reporter_id})
        if profiles_map is not None
        else _fetch_party_profile(sb, reporter_id)
    )

    rec_id = str(row["recommended_vendor_id"]) if row.get("recommended_vendor_id") else None
    asgn_id = str(row["assigned_vendor_id"]) if row.get("assigned_vendor_id") else None
    if vendors_by_id is not None:
        rec_vendor = vendors_by_id.get(rec_id) if rec_id else None
        asgn_vendor = vendors_by_id.get(asgn_id) if asgn_id else None
    else:
        rec_vendor = _fetch_vendor_by_id(sb, rec_id, area_name=area_name)
        asgn_vendor = _fetch_vendor_by_id(sb, asgn_id, area_name=area_name)

    if matched_vendors is not None:
        candidates = matched_vendors
    elif city_vendors_raw is not None:
        cat = row.get("category")
        if cat and cat != "general":
            spec_pool = [v for v in city_vendors_raw if str(v.get("specialty")) == cat]
            pool = spec_pool if spec_pool else city_vendors_raw
        else:
            pool = city_vendors_raw
        candidates = rank_vendors(pool, area_name=area_name, specialty=cat, top_k=3) if pool else []
    else:
        candidates = _match_vendors_for_ticket(
            sb,
            city_id=city_id,
            area_name=area_name,
            category=row.get("category"),
            top_k=3,
        )

    return MaintenanceTicketOut(
        id=str(row["id"]),
        lease_id=str(row["lease_id"]),
        property_id=str(row["property_id"]),
        reported_by=str(row["reported_by"]),
        reported_by_name=reporter.get("full_name"),
        description=str(row["description"]),
        photo_paths=photo_paths,
        photo_urls=photo_urls,
        category=row.get("category"),
        urgency=row.get("urgency"),
        responsibility=row.get("responsibility"),
        responsibility_reasoning=row.get("responsibility_reasoning"),
        estimated_cost_min=(
            float(row["estimated_cost_min"]) if row.get("estimated_cost_min") is not None else None
        ),
        estimated_cost_max=(
            float(row["estimated_cost_max"]) if row.get("estimated_cost_max") is not None else None
        ),
        recommended_vendor_id=str(row["recommended_vendor_id"])
        if row.get("recommended_vendor_id")
        else None,
        assigned_vendor_id=str(row["assigned_vendor_id"])
        if row.get("assigned_vendor_id")
        else None,
        recommended_vendor=rec_vendor,
        assigned_vendor=asgn_vendor,
        matched_vendors=candidates,
        approval_draft=row.get("approval_draft"),
        status=row["status"],
        approved_by=str(row["approved_by"]) if row.get("approved_by") else None,
        approved_at=str(row["approved_at"]) if row.get("approved_at") else None,
        actual_cost=float(row["actual_cost"]) if row.get("actual_cost") is not None else None,
        deduct_from_security=bool(row.get("deduct_from_security", False)),
        cited_clauses=cited_clauses or [],
        cited_statutes=cited_statutes or [],
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
    )


# ---------------------------------------------------------------------------
# Public Service Operations
# ---------------------------------------------------------------------------
def create_maintenance_ticket(
    sb: Client,
    *,
    lease_id: str,
    tenant_id: str,
    description: str,
    photos: list[tuple[bytes, str, str | None]] | None = None,
) -> MaintenanceTicketOut:
    """Submit a tenant repair complaint and execute the full 4-step Autonomous Triage Agent."""
    lease = _assert_lease_participant(sb, lease_id, tenant_id)
    if str(lease["tenant_id"]) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease tenant can report a maintenance issue.",
        )

    clean_desc = description.strip()
    if len(clean_desc) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Describe the repair issue in at least 8 characters (English or Roman Urdu).",
        )

    prop_raw, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))
    city_id = int(prop_raw["city_id"])
    area_name = prop_summary.area_name
    city_name = prop_summary.city_name

    # Upload optional repair photos to private `chat-attachments` bucket
    room_id = ensure_lease_chat_room(
        sb,
        property_id=str(lease["property_id"]),
        lease_id=lease_id,
        landlord_id=str(lease["landlord_id"]),
        tenant_id=str(lease["tenant_id"]),
    )
    folder_prefix = room_id or lease_id
    photo_paths: list[str] = []
    for idx, (f_bytes, f_name, _f_mime) in enumerate((photos or [])[:MAX_TICKET_PHOTOS]):
        if not f_bytes:
            continue
        mime, ext = validate_uploaded_file(
            f_bytes,
            filename=f_name,
            allowed_mimes=IMAGE_ONLY_MIMES,
            max_bytes=MAX_PHOTO_BYTES,
            label="Repair photo",
        )
        path = f"{folder_prefix}/maintenance/{uuid.uuid4().hex[:10]}_{idx}{ext}"
        sb.storage.from_(CHAT_ATTACHMENTS_BUCKET).upload(
            path=path,
            file=f_bytes,
            file_options={"content-type": mime, "upsert": "true"},
        )
        photo_paths.append(path)

    # Step 1: Cross-Module Lease & Pakistani Law Lookup
    cited_clauses, statutes = lookup_lease_and_law_context(
        sb,
        lease=lease,
        complaint=clean_desc,
    )

    # Step 2: Forced-JSON Gemini Triage
    triage = run_gemini_maintenance_triage(
        complaint=clean_desc,
        jurisdiction=str(lease["jurisdiction"]),
        property_title=prop_summary.title,
        area_name=area_name,
        city_name=city_name,
        cited_clauses=cited_clauses,
        statutes=statutes,
    )

    # Step 3: Sector-Aware Vendor Matching
    matched_vendors = _match_vendors_for_ticket(
        sb,
        city_id=city_id,
        area_name=area_name,
        category=triage.category,
        top_k=3,
    )
    recommended_vendor = matched_vendors[0] if matched_vendors else None

    # Step 4: Save `awaiting_approval` ticket & post interactive `maintenance_card` to Chat
    record = {
        "lease_id": lease_id,
        "property_id": str(lease["property_id"]),
        "reported_by": tenant_id,
        "description": clean_desc,
        "photo_paths": photo_paths,
        "category": triage.category,
        "urgency": triage.urgency,
        "responsibility": triage.responsibility,
        "responsibility_reasoning": triage.responsibility_reasoning,
        "estimated_cost_min": round(float(triage.estimated_cost_min), 2),
        "estimated_cost_max": round(float(triage.estimated_cost_max), 2),
        "recommended_vendor_id": recommended_vendor.id if recommended_vendor else None,
        "approval_draft": triage.approval_draft,
        "status": "awaiting_approval",
        "deduct_from_security": False,
    }
    ins = sb.table("maintenance_tickets").insert(record).execute()
    saved_row = (ins.data or [{**record, "id": str(uuid.uuid4())}])[0]

    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=tenant_id,
        message_type="maintenance_card",
        content=triage.approval_draft,
        action_payload={
            "ticket_id": str(saved_row["id"]),
            "lease_id": lease_id,
            "category": triage.category,
            "urgency": triage.urgency,
            "responsibility": triage.responsibility,
            "estimated_cost_min": round(float(triage.estimated_cost_min), 2),
            "estimated_cost_max": round(float(triage.estimated_cost_max), 2),
            "recommended_vendor_id": recommended_vendor.id if recommended_vendor else None,
            "recommended_vendor_name": recommended_vendor.name if recommended_vendor else None,
            "status": "awaiting_approval",
        },
    )

    cited_statutes = [
        CitedRepairStatute(
            statute_name=s.statute_name,
            section_number=s.section_number,
            title=s.title,
        )
        for s in statutes
    ]
    return _hydrate_ticket(
        sb,
        saved_row,
        city_id=city_id,
        area_name=area_name,
        cited_clauses=cited_clauses,
        cited_statutes=cited_statutes,
        matched_vendors=matched_vendors,
    )


def list_lease_tickets(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
) -> list[MaintenanceTicketOut]:
    """List all maintenance tickets for a lease, newest first."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    prop_raw, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))
    city_id = int(prop_raw["city_id"])

    rows = (
        sb.table("maintenance_tickets")
        .select("*")
        .eq("lease_id", lease_id)
        .order("created_at", desc=True)
        .execute()
    ).data or []
    if not rows:
        return []

    reporter_ids = list({str(r["reported_by"]) for r in rows if r.get("reported_by")})
    profiles_map: dict[str, dict[str, Any]] = {}
    if reporter_ids:
        p_rows = (
            sb.table("profiles")
            .select("id,full_name")
            .in_("id", reporter_ids)
            .execute()
        ).data or []
        profiles_map = {str(p["id"]): p for p in p_rows}

    referenced_vendor_ids = list(
        {
            str(vid)
            for r in rows
            for vid in (r.get("recommended_vendor_id"), r.get("assigned_vendor_id"))
            if vid
        }
    )
    vendors_by_id: dict[str, VendorOut] = {}
    if referenced_vendor_ids:
        v_rows = (
            sb.table("vendors")
            .select("*")
            .in_("id", referenced_vendor_ids)
            .execute()
        ).data or []
        vendors_by_id = {
            str(v["id"]): _build_vendor_out(v, area_name=prop_summary.area_name)
            for v in v_rows
        }

    city_vendors_raw = _fetch_city_vendors_raw(sb, city_id)
    all_photo_paths = [
        str(p)
        for r in rows
        for p in (r.get("photo_paths") or [])
        if p
    ]
    signed_urls = create_signed_storage_urls(sb, CHAT_ATTACHMENTS_BUCKET, all_photo_paths)

    return [
        _hydrate_ticket(
            sb,
            row,
            city_id=city_id,
            area_name=prop_summary.area_name,
            profiles_map=profiles_map,
            vendors_by_id=vendors_by_id,
            city_vendors_raw=city_vendors_raw,
            signed_urls=signed_urls,
        )
        for row in rows
    ]


def list_lease_city_vendors(
    sb: Client,
    *,
    lease_id: str,
    caller_id: str,
    specialty: MaintenanceCategory | None = None,
) -> list[VendorOut]:
    """List available verified technicians in the property's city ranked for its sector."""
    lease = _assert_lease_participant(sb, lease_id, caller_id)
    prop_raw, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))
    city_id = int(prop_raw["city_id"])
    raw = _fetch_city_vendors_raw(sb, city_id)
    if specialty:
        filtered = [v for v in raw if str(v.get("specialty")) == specialty]
        raw = filtered if filtered else raw
    return rank_vendors(raw, area_name=prop_summary.area_name, specialty=specialty, top_k=24)


def decide_maintenance_ticket(
    sb: Client,
    *,
    ticket_id: str,
    landlord_id: str,
    payload: TicketDecisionRequest,
) -> MaintenanceTicketOut:
    """Landlord approves, assigns custom vendor, progresses, completes, or rejects a ticket."""
    t_res = sb.table("maintenance_tickets").select("*").eq("id", ticket_id).limit(1).execute()
    if not t_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance ticket not found.")
    ticket = t_res.data[0]
    lease_id = str(ticket["lease_id"])
    lease = _assert_lease_participant(sb, lease_id, landlord_id)

    if str(lease["landlord_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lease landlord can approve or update maintenance tickets.",
        )

    prop_raw, prop_summary = _fetch_property_summary(sb, str(lease["property_id"]))
    city_id = int(prop_raw["city_id"])
    current_status = str(ticket["status"])
    now_iso = datetime.now(timezone.utc).isoformat()
    updates: dict[str, Any] = {}
    chat_message = ""

    if payload.action == "approve":
        if current_status != "awaiting_approval":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Only tickets awaiting approval can be approved (current: '{current_status}').",
            )
        chosen_vendor_id = payload.assigned_vendor_id or ticket.get("recommended_vendor_id")
        if chosen_vendor_id:
            v_check = sb.table("vendors").select("id,name").eq("id", chosen_vendor_id).limit(1).execute().data
            if not v_check:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected technician was not found in the verified catalog.",
                )
            vendor_name = str(v_check[0]["name"])
        else:
            vendor_name = "landlord-arranged technician"

        updates = {
            "status": "approved",
            "assigned_vendor_id": chosen_vendor_id,
            "approved_by": landlord_id,
            "approved_at": now_iso,
        }
        chat_message = f"Landlord approved repair ticket and assigned {vendor_name}."

    elif payload.action == "reject":
        if current_status != "awaiting_approval":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Only tickets awaiting approval can be rejected (current: '{current_status}').",
            )
        reason = (payload.notes or "").strip()
        if not reason:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide a reason when rejecting a maintenance request.",
            )
        updates = {
            "status": "rejected",
            "approved_by": landlord_id,
            "approved_at": now_iso,
            "approval_draft": f"Rejected by landlord: {reason}",
        }
        chat_message = f"Landlord rejected maintenance ticket: {reason}"

    elif payload.action == "start_work":
        if current_status != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ticket must be approved before marking work in progress (current: '{current_status}').",
            )
        updates = {"status": "in_progress"}
        if payload.assigned_vendor_id:
            v_check = (
                sb.table("vendors")
                .select("id")
                .eq("id", payload.assigned_vendor_id)
                .limit(1)
                .execute()
                .data
            )
            if not v_check:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected technician was not found in the verified catalog.",
                )
            updates["assigned_vendor_id"] = payload.assigned_vendor_id
        chat_message = "Maintenance work is now in progress."

    elif payload.action == "complete":
        if current_status not in ("approved", "in_progress"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ticket must be approved or in progress to complete (current: '{current_status}').",
            )
        if payload.actual_cost is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Enter the actual repair cost in PKR when completing a ticket.",
            )
        actual_cost = round(float(payload.actual_cost), 2)
        deduct_flag = should_deduct_from_security(
            responsibility=ticket.get("responsibility"),
            explicit_flag=payload.deduct_from_security,
        )
        updates = {
            "status": "completed",
            "actual_cost": actual_cost,
            "deduct_from_security": deduct_flag,
        }
        deduct_note = (
            " Logged for Security Deposit deduction." if deduct_flag else " Covered outside security deposit."
        )
        chat_message = f"Repair completed (Actual cost: PKR {actual_cost:,.0f}).{deduct_note}"

    sb.table("maintenance_tickets").update(updates).eq("id", ticket_id).execute()
    updated_ticket = {**ticket, **updates}

    # Sync any open draft/proposed Security Settlement automatically on completion
    if payload.action == "complete":
        sync_draft_settlement_maintenance(sb, lease_id)

    post_lease_chat_event(
        sb,
        lease=lease,
        sender_id=landlord_id,
        message_type="maintenance_card",
        content=chat_message,
        action_payload={
            "ticket_id": ticket_id,
            "lease_id": lease_id,
            "status": updated_ticket["status"],
            "actual_cost": updated_ticket.get("actual_cost"),
            "deduct_from_security": bool(updated_ticket.get("deduct_from_security", False)),
        },
    )

    return _hydrate_ticket(
        sb,
        updated_ticket,
        city_id=city_id,
        area_name=prop_summary.area_name,
    )
