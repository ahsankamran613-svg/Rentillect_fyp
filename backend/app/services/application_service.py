"""
Rentillect — Applicant Screening Service (Phase 3 / Module 3)

Implements the Advisory Low-Potency Pakistani Fit Score (0–100), self-dealing
guard, duplicate open-application protection, and tenant/landlord application
workflows without ever auto-rejecting applicants or gatekeeping acceptance.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.cache import get_cached_area_names, get_cached_city_names, run_parallel
from app.models.application import (
    ApplicantProfileSummary,
    ApplicationCreateRequest,
    ApplicationOut,
    ApplicationPropertySummary,
    ApplicationStatus,
    ApplicationStatusUpdateRequest,
    LandlordPendingActionItem,
    LandlordPendingActionsResponse,
    MatchTier,
    ScoreBreakdown,
    VerificationSummaryOut,
)
from app.models.profile import CNIC_REGEX

OPEN_APPLICATION_STATUSES: frozenset[str] = frozenset(
    {"submitted", "verifying_docs", "shortlisted"}
)


HARD_MISMATCH_SCORE_CAP = 45


def calculate_advisory_fit_score(
    *,
    rent_amount: float,
    monthly_income: float,
    occupancy_preference: str,
    occupancy_type: str,
    income_source: str | None,
    employer_or_institution: str | None,
    guarantors: list[dict[str, Any]] | None,
    verifications: list[dict[str, Any]] | None = None,
    applicant_gender: str | None = None,
    is_govt_hiring: bool = False,
    govt_entitlement_ceiling: float | None = None,
    govt_bps_grade: int | None = None,
    govt_hiring_mode: str = "not_eligible",
    govt_hiring_bps_min: int | None = None,
    govt_hiring_bps_max: int | None = None,
) -> tuple[int, ScoreBreakdown]:
    """Compute the Advisory Low-Potency Pakistani Fit Score (0–100).

    Design invariants:
      - Affordability calibrated to PBS HIES 2024–25 (~28.6% urban), UN-Habitat
        SDG 11.1.1 (30%/50%), and SBP DBR Regulations (40%/50%/65%).
      - Government Hiring (AGPR/Treasury direct payout) adjusts affordability
        using the applicant's BPS rental ceiling so out-of-pocket burden is scored fairly.
      - Hard gender/occupancy mismatch (e.g. Male / Bachelor Male applying to a
        Female-Only listing) applies Option A: 0/20 occupancy fit, score capped
        at <= 45/100, and requires explicit landlord confirmation before accepting.
      - Identity verification starts at a neutral 12/25 before upload, rises to
        25/25 once both CNIC front & back verify, and drops to 0/25 only on a
        rejected or expired CNIC (required for Police Registration).
    """
    advisory_notes: list[str] = []

    # 1. Affordability (35 pts max; soft floor of 12 pts)
    ratio: float | None = None
    effective_rent = float(rent_amount)
    govt_ceiling = float(govt_entitlement_ceiling) if govt_entitlement_ceiling is not None else None

    if is_govt_hiring and govt_ceiling is not None and govt_ceiling > 0:
        out_of_pocket = max(0.0, effective_rent - govt_ceiling)
        if out_of_pocket <= 0:
            affordability = 35
            ratio = 0.0
            affordability_context = (
                f"Govt hiring ceiling (PKR {govt_ceiling:,.0f}) covers 100% of monthly rent via AGPR/Treasury direct credit"
            )
        elif monthly_income <= 0:
            affordability = 18
            affordability_context = (
                f"Govt hiring covers PKR {govt_ceiling:,.0f}; confirm income for remaining PKR {out_of_pocket:,.0f}/mo gap"
            )
            advisory_notes.append(affordability_context)
        else:
            ratio = round(out_of_pocket / float(monthly_income), 4)
            pct = round(ratio * 100)
            if ratio <= 0.30:
                affordability = 35
                affordability_context = f"Govt ceiling covers PKR {govt_ceiling:,.0f}; out-of-pocket gap is {pct}% of income (comfortable)"
            elif ratio <= 0.40:
                affordability = 30
                affordability_context = f"Govt ceiling covers PKR {govt_ceiling:,.0f}; out-of-pocket gap is {pct}% of income (safe)"
            elif ratio <= 0.50:
                affordability = 24
                affordability_context = f"Govt ceiling covers PKR {govt_ceiling:,.0f}; out-of-pocket gap is {pct}% of income (moderate)"
            elif ratio <= 0.65:
                affordability = 18
                affordability_context = f"Govt ceiling covers PKR {govt_ceiling:,.0f}; out-of-pocket gap is {pct}% of income (higher)"
            else:
                affordability = 12
                affordability_context = f"Govt ceiling covers PKR {govt_ceiling:,.0f}; out-of-pocket gap exceeds 65% of stated income"
                advisory_notes.append(affordability_context)
    elif monthly_income <= 0:
        affordability = 12
        affordability_context = "Confirm household or sponsor income (stated income PKR 0)"
        advisory_notes.append(affordability_context)
    else:
        ratio = round(effective_rent / float(monthly_income), 4)
        if ratio <= 0.30:
            affordability = 35
            affordability_context = "Comfortable rent-to-income ratio (30% or less)"
        elif ratio <= 0.40:
            affordability = 30
            affordability_context = "Safe income-to-rent ratio (under 40%)"
        elif ratio <= 0.50:
            affordability = 24
            affordability_context = "Moderate rent-to-income ratio (40%–50%)"
        elif ratio <= 0.65:
            affordability = 18
            affordability_context = "Higher rent-to-income ratio (50%–65%)"
        else:
            affordability = 12
            affordability_context = "Rent is above 65% of monthly income; confirm household or sponsor support"
            advisory_notes.append(affordability_context)

    # Government hiring eligibility alignment advisories
    hiring_mode = (govt_hiring_mode or "not_eligible").strip().lower()
    if is_govt_hiring and hiring_mode == "not_eligible":
        advisory_notes.append(
            "Applicant requested Govt Hiring (AGPR/Treasury direct payout), but this listing is not marked Govt Hiring eligible."
        )
    elif not is_govt_hiring and hiring_mode == "only":
        advisory_notes.append(
            "Listing is marked for Government Hiring only; confirm landlord accepts private tenancy."
        )
    if is_govt_hiring and govt_bps_grade is not None:
        if govt_hiring_bps_min is not None and govt_bps_grade < govt_hiring_bps_min:
            advisory_notes.append(
                f"Applicant BPS-{govt_bps_grade} is below the listing's preferred BPS-{govt_hiring_bps_min} minimum."
            )
        if govt_hiring_bps_max is not None and govt_bps_grade > govt_hiring_bps_max:
            advisory_notes.append(
                f"Applicant BPS-{govt_bps_grade} is above the listing's listed BPS-{govt_hiring_bps_max} maximum."
            )

    # 2. Identity Verification Readiness (25 pts max; live-updated by Module 4)
    cnic_docs = {
        str(v.get("document_type")): v
        for v in (verifications or [])
        if v.get("document_type") in ("cnic_front", "cnic_back")
    }
    front = cnic_docs.get("cnic_front")
    back = cnic_docs.get("cnic_back")

    has_rejected_or_expired = any(
        (doc.get("status") == "rejected")
        or (bool(doc.get("is_cnic_expired")) and doc.get("status") != "verified")
        for doc in cnic_docs.values()
    )
    has_flagged = any(doc.get("status") == "flagged" for doc in cnic_docs.values())

    if has_rejected_or_expired:
        verification_pts = 0
        verification_label = "CNIC Rejected / Expired"
        advisory_notes.append(
            "Valid unexpired NADRA CNIC is legally required for provincial Police Registration."
        )
    elif front and back and front.get("status") == "verified" and back.get("status") == "verified":
        verification_pts = 25
        verification_label = "CNIC Verified"
    elif has_flagged:
        verification_pts = 15
        verification_label = "Needs Visual Check"
        advisory_notes.append(
            "CNIC fields partially matched; inspect photo side-by-side in Verification Drawer."
        )
    else:
        verification_pts = 12
        if front and front.get("status") == "verified":
            verification_label = "CNIC Front Verified · Back Pending"
        elif back and back.get("status") == "verified":
            verification_label = "CNIC Back Verified · Front Pending"
        else:
            verification_label = "Pending Upload"

    # 3. Lease-Ready Info & 2-Witness Completeness (20 pts max — PRPA Sec. 6 & KP 2014)
    info_pts = 10 if (income_source and (employer_or_institution or "").strip()) else 0
    if info_pts == 0:
        advisory_notes.append("Employer or institution name not provided.")

    valid_guarantors = sum(
        1
        for g in (guarantors or [])
        if isinstance(g, dict)
        and str(g.get("name", "")).strip()
        and CNIC_REGEX.match(str(g.get("cnic", "")).strip())
    )
    if valid_guarantors >= 2:
        guarantor_pts = 10
    elif valid_guarantors == 1:
        guarantor_pts = 6
        advisory_notes.append("Only 1 witness/guarantor with valid CNIC provided (2 required for Lease execution).")
    else:
        guarantor_pts = 0
        advisory_notes.append("No witness/guarantor CNICs provided yet.")

    refs_proof = info_pts + guarantor_pts

    # 4. Listing Occupancy Alignment (20 pts max; Option A hard mismatch penalty + cap <= 45)
    pref = (occupancy_preference or "any").strip().lower()
    occ = (occupancy_type or "family").strip().lower()
    gender = (applicant_gender or "").strip().lower()
    occupancy_note: str | None = None
    hard_mismatch = False
    mismatch_reason: str | None = None
    score_cap_applied: int | None = None

    if pref == "any":
        occupancy_fit = 20
    elif pref == "family_only" and occ == "family":
        occupancy_fit = 20
    elif pref == "bachelors_only" and occ in ("bachelors", "students", "individual"):
        occupancy_fit = 20
    elif pref == "female_only":
        if gender == "male" or (occ == "bachelors" and gender != "female"):
            occupancy_fit = 0
            hard_mismatch = True
            applicant_desc = (
                f"{occ} ({gender})" if gender else occ
            )
            mismatch_reason = (
                f"Hard preference mismatch: listing is strictly Female Only, "
                f"but applicant applied as {applicant_desc}. Score capped at {HARD_MISMATCH_SCORE_CAP}/100."
            )
            occupancy_note = mismatch_reason
            advisory_notes.append(mismatch_reason)
        elif gender == "female":
            occupancy_fit = 20
            occupancy_note = "Applicant confirmed Female for Female Only listing."
        elif occ in ("individual", "students"):
            occupancy_fit = 20
            occupancy_note = "Listing specifies Female Only; confirm eligibility directly."
        else:
            occupancy_fit = 10
            occupancy_note = (
                f"Soft preference note: listing prefers female only, "
                f"applicant applied as {occ}."
            )
            advisory_notes.append(occupancy_note)
    else:
        occupancy_fit = 10
        occupancy_note = (
            f"Soft preference note: listing prefers {pref.replace('_', ' ')}, "
            f"applicant applied as {occ}."
        )
        advisory_notes.append(occupancy_note)

    raw_total = max(0, min(100, affordability + verification_pts + refs_proof + occupancy_fit))
    if hard_mismatch:
        total = min(raw_total, HARD_MISMATCH_SCORE_CAP)
        score_cap_applied = HARD_MISMATCH_SCORE_CAP
    else:
        total = raw_total

    match_tier: MatchTier = (
        "Review Recommended"
        if hard_mismatch
        else "Strong Match" if total >= 80 else "Good Match" if total >= 60 else "Review Recommended"
    )

    breakdown = ScoreBreakdown(
        affordability=affordability,
        affordability_ratio=ratio,
        affordability_context=affordability_context,
        verification=verification_pts,
        verification_label=verification_label,
        refs_proof=refs_proof,
        occupancy_fit=occupancy_fit,
        occupancy_note=occupancy_note,
        hard_mismatch=hard_mismatch,
        mismatch_reason=mismatch_reason,
        score_cap_applied=score_cap_applied,
        match_tier=match_tier,
        advisory_notes=advisory_notes,
    )
    return total, breakdown


def _hydrate_applications(
    sb: Client,
    app_rows: list[dict[str, Any]],
    *,
    include_applicant: bool = True,
) -> list[ApplicationOut]:
    """Batch-hydrate property summaries, applicant profiles, and verification states."""
    if not app_rows:
        return []

    app_ids = [str(r["id"]) for r in app_rows]
    prop_ids = sorted({str(r["property_id"]) for r in app_rows if r.get("property_id")})
    applicant_ids = sorted({str(r["applicant_id"]) for r in app_rows if r.get("applicant_id")})

    # Batch-fetch properties, images, applicant profiles, verifications & linked leases in parallel
    def _safe_fetch_leases() -> list[dict[str, Any]]:
        try:
            return (
                sb.table("leases")
                .select("id,application_id,status")
                .in_("application_id", app_ids)
                .execute()
            ).data or []
        except Exception:
            return []

    tasks: list[tuple[str, Any]] = [
        (
            "verifs",
            lambda: (
                sb.table("tenant_verifications")
                .select(
                    "id,application_id,document_type,status,quality_passed,is_cnic_expired,"
                    "extraction_confidence,cross_ref_scores,review_notes,updated_at"
                )
                .in_("application_id", app_ids)
                .execute()
            ).data
            or [],
        ),
        ("leases", _safe_fetch_leases),
    ]
    if prop_ids:
        tasks.append(
            (
                "properties",
                lambda: (
                    sb.table("properties")
                    .select(
                        "id,title,property_type,rent_amount,city_id,area_id,jurisdiction,"
                        "occupancy_preference,govt_hiring_mode,cities(name),areas(name)"
                    )
                    .in_("id", prop_ids)
                    .execute()
                ).data
                or [],
            )
        )
        tasks.append(
            (
                "images",
                lambda: (
                    sb.table("property_images")
                    .select("property_id,cloudinary_url,is_cover,display_order")
                    .in_("property_id", prop_ids)
                    .order("is_cover", desc=True)
                    .order("display_order")
                    .execute()
                ).data
                or [],
            )
        )
    if include_applicant and applicant_ids:
        tasks.append(
            (
                "profiles",
                lambda: (
                    sb.table("profiles")
                    .select("id,full_name,father_or_husband_name,phone,cnic,permanent_address")
                    .in_("id", applicant_ids)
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

    prop_map: dict[str, ApplicationPropertySummary] = {}
    p_rows = fetched.get("properties", [])
    if p_rows:
        city_map: dict[int, str] = {}
        area_map: dict[int, str] = {}
        missing_city_ids: set[int] = set()
        missing_area_ids: set[int] = set()
        for p in p_rows:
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

        cover_map: dict[str, str] = {}
        for img in fetched.get("images", []):
            pid = str(img["property_id"])
            if pid not in cover_map:
                cover_map[pid] = str(img["cloudinary_url"])

        for p in p_rows:
            pid = str(p["id"])
            prop_map[pid] = ApplicationPropertySummary(
                id=pid,
                title=str(p["title"]),
                property_type=str(p["property_type"]),
                rent_amount=float(p["rent_amount"]),
                city_name=city_map.get(int(p["city_id"])) if p.get("city_id") is not None else None,
                area_name=area_map.get(int(p["area_id"])) if p.get("area_id") is not None else None,
                jurisdiction=str(p["jurisdiction"]),
                occupancy_preference=str(p.get("occupancy_preference") or "any"),
                govt_hiring_mode=str(p.get("govt_hiring_mode") or "not_eligible"),
                cover_image_url=cover_map.get(pid),
            )

    applicant_map: dict[str, ApplicantProfileSummary] = {}
    for prof in fetched.get("profiles", []):
        applicant_map[str(prof["id"])] = ApplicantProfileSummary.model_validate(prof)

    verif_map: dict[str, list[VerificationSummaryOut]] = {}
    for v in fetched.get("verifs", []):
        aid = str(v["application_id"])
        verif_map.setdefault(aid, []).append(VerificationSummaryOut.model_validate(v))

    lease_map: dict[str, tuple[str, str]] = {}
    for lr in fetched.get("leases", []):
        if lr.get("application_id"):
            lease_map[str(lr["application_id"])] = (
                str(lr["id"]),
                str(lr.get("status") or ""),
            )

    hydrated: list[ApplicationOut] = []
    for row in app_rows:
        aid = str(row["id"])
        app_verifs = verif_map.get(aid, [])
        breakdown = dict(row.get("score_breakdown") or {})

        # Keep verification_label synchronized with actual uploaded CNIC verification rows
        cnic_by_type = {
            v.document_type: v
            for v in app_verifs
            if v.document_type in ("cnic_front", "cnic_back")
        }
        front_v = cnic_by_type.get("cnic_front")
        back_v = cnic_by_type.get("cnic_back")
        if any(v.status == "rejected" or (v.is_cnic_expired and v.status != "verified") for v in cnic_by_type.values()):
            breakdown["verification_label"] = "CNIC Rejected / Expired"
        elif front_v and back_v and front_v.status == "verified" and back_v.status == "verified":
            breakdown["verification_label"] = "CNIC Verified"
        elif any(v.status == "flagged" for v in cnic_by_type.values()):
            breakdown["verification_label"] = "Needs Visual Check"
        elif front_v and front_v.status == "verified":
            breakdown["verification_label"] = "CNIC Front Verified · Back Pending"
        elif back_v and back_v.status == "verified":
            breakdown["verification_label"] = "CNIC Back Verified · Front Pending"
        elif not breakdown.get("verification_label"):
            breakdown["verification_label"] = "Pending Upload"

        linked_lease = lease_map.get(aid)
        enriched = {
            **row,
            "move_in_date": str(row["move_in_date"]),
            "guarantors": row.get("guarantors") or [],
            "score_breakdown": breakdown,
            "property": prop_map.get(str(row["property_id"])),
            "applicant": applicant_map.get(str(row["applicant_id"])) if include_applicant else None,
            "verifications": app_verifs,
            "lease_id": linked_lease[0] if linked_lease else None,
            "lease_status": linked_lease[1] if linked_lease else None,
        }
        hydrated.append(ApplicationOut.model_validate(enriched))
    return hydrated


def create_application(
    sb: Client,
    applicant_id: str,
    payload: ApplicationCreateRequest,
) -> ApplicationOut:
    """Create a tenancy application with self-dealing guard and initial Fit Score."""
    prop_res = (
        sb.table("properties").select("*").eq("id", payload.property_id).limit(1).execute()
    )
    if not prop_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )
    prop = prop_res.data[0]

    # Security & integrity guard: dual-role users cannot apply to their own property
    if str(prop["owner_id"]) == str(applicant_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot submit a tenancy application to your own property.",
        )

    if prop.get("status") != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This property is not currently accepting applications.",
        )

    # Mirror partial unique index `idx_one_open_app_per_tenant_property`
    existing_apps = (
        sb.table("applications")
        .select("id,status")
        .eq("property_id", payload.property_id)
        .eq("applicant_id", applicant_id)
        .execute()
    ).data or []
    if any(a.get("status") in OPEN_APPLICATION_STATUSES for a in existing_apps):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active application for this property.",
        )

    guarantors_data = [g.model_dump() for g in payload.guarantors]
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=float(prop["rent_amount"]),
        monthly_income=float(payload.monthly_income),
        occupancy_preference=str(prop.get("occupancy_preference") or "any"),
        occupancy_type=payload.occupancy_type,
        income_source=payload.income_source,
        employer_or_institution=payload.employer_or_institution,
        guarantors=guarantors_data,
        verifications=[],
        applicant_gender=payload.applicant_gender,
        is_govt_hiring=payload.is_govt_hiring,
        govt_entitlement_ceiling=payload.govt_entitlement_ceiling,
        govt_bps_grade=payload.govt_bps_grade,
        govt_hiring_mode=str(prop.get("govt_hiring_mode") or "not_eligible"),
        govt_hiring_bps_min=prop.get("govt_hiring_bps_min"),
        govt_hiring_bps_max=prop.get("govt_hiring_bps_max"),
    )

    record = {
        "property_id": payload.property_id,
        "applicant_id": applicant_id,
        "status": "submitted",
        "occupancy_type": payload.occupancy_type,
        "applicant_gender": payload.applicant_gender,
        "household_size": payload.household_size,
        "income_source": payload.income_source,
        "occupation": payload.occupation,
        "employer_or_institution": payload.employer_or_institution,
        "monthly_income": payload.monthly_income,
        "move_in_date": payload.move_in_date.isoformat(),
        "intended_months": payload.intended_months,
        "guarantors": guarantors_data,
        "additional_notes": payload.additional_notes,
        "is_govt_hiring": payload.is_govt_hiring,
        "govt_bps_grade": payload.govt_bps_grade if payload.is_govt_hiring else None,
        "govt_department": payload.govt_department if payload.is_govt_hiring else None,
        "govt_entitlement_ceiling": (
            payload.govt_entitlement_ceiling if payload.is_govt_hiring else None
        ),
        "match_score": score,
        "score_breakdown": breakdown.model_dump(),
    }

    inserted = sb.table("applications").insert(record).execute()
    if not inserted.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to submit tenancy application.",
        )

    return _hydrate_applications(sb, [inserted.data[0]], include_applicant=True)[0]


def list_my_applications(sb: Client, applicant_id: str) -> list[ApplicationOut]:
    """Return all applications submitted by the authenticated tenant (newest first)."""
    res = (
        sb.table("applications")
        .select("*")
        .eq("applicant_id", applicant_id)
        .order("created_at", desc=True)
        .execute()
    )
    return _hydrate_applications(sb, res.data or [], include_applicant=True)


def list_landlord_applications(
    sb: Client,
    landlord_id: str,
    property_id: str | None = None,
) -> list[ApplicationOut]:
    """Return applications across landlord's properties sorted by `match_score DESC`."""
    prop_query = sb.table("properties").select("id").eq("owner_id", landlord_id)
    if property_id:
        prop_query = prop_query.eq("id", property_id)
    owned_props = prop_query.execute().data or []

    if property_id and not owned_props:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found or not owned by you.",
        )
    if not owned_props:
        return []

    prop_ids = [str(p["id"]) for p in owned_props]
    apps = (
        sb.table("applications")
        .select("*")
        .in_("property_id", prop_ids)
        .order("match_score", desc=True)
        .order("created_at", desc=True)
        .execute()
    ).data or []

    return _hydrate_applications(sb, apps, include_applicant=True)


def update_application_status(
    sb: Client,
    application_id: str,
    caller_id: str,
    payload: ApplicationStatusUpdateRequest,
) -> ApplicationOut:
    """Transition application status with strict applicant/owner authorization.

    Rules:
      - Applicant may only transition to `'withdrawn'` (if not already finalized).
      - Property owner may transition to `'shortlisted'`, `'accepted'`, or `'rejected'`
        regardless of advisory score or verification state (zero gatekeeping).
    """
    app_res = (
        sb.table("applications").select("*").eq("id", application_id).limit(1).execute()
    )
    if not app_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )
    app_row = app_res.data[0]

    prop_res = (
        sb.table("properties")
        .select("id,owner_id")
        .eq("id", app_row["property_id"])
        .limit(1)
        .execute()
    )
    if not prop_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated property not found.",
        )
    prop = prop_res.data[0]

    is_applicant = str(app_row["applicant_id"]) == str(caller_id)
    is_owner = str(prop["owner_id"]) == str(caller_id)

    if not (is_applicant or is_owner):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this application.",
        )

    current_status: ApplicationStatus = app_row["status"]
    if payload.status == "withdrawn":
        if not is_applicant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the applicant can withdraw an application.",
            )
        if current_status in ("accepted", "rejected", "withdrawn"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot withdraw an application that is already {current_status}.",
            )
    else:
        if not is_owner:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the property owner can shortlist, accept, or reject an application.",
            )
        if current_status in ("withdrawn", "rejected"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot transition an application that is already {current_status}.",
            )
        if current_status == "accepted" and payload.status != "accepted":
            linked_leases = (
                sb.table("leases")
                .select("id")
                .eq("application_id", application_id)
                .limit(1)
                .execute()
            ).data or []
            if linked_leases:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot change status of an accepted application after a lease has been drafted.",
                )
            if payload.status == "shortlisted":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot revert an accepted application back to shortlisted.",
                )
        if payload.status == "accepted":
            breakdown = app_row.get("score_breakdown") or {}
            if isinstance(breakdown, dict) and breakdown.get("hard_mismatch") and not payload.confirm_mismatch:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "This applicant has a hard occupancy/gender preference mismatch. "
                        "Explicit landlord confirmation (confirm_mismatch=true) is required to accept."
                    ),
                )

    update_fields: dict[str, Any] = {"status": payload.status}
    if is_owner and payload.review_notes is not None:
        update_fields["review_notes"] = payload.review_notes

    try:
        updated = (
            sb.table("applications")
            .update(update_fields)
            .eq("id", application_id)
            .execute()
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "23505" in msg or "duplicate" in msg or "unique" in msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another active application already exists for this tenant and property.",
            ) from exc
        raise
    row = (updated.data or [{**app_row, **update_fields}])[0]
    return _hydrate_applications(sb, [row], include_applicant=True)[0]


def get_landlord_pending_actions(
    sb: Client,
    landlord_id: str,
) -> LandlordPendingActionsResponse:
    """Assemble the Landlord Dashboard pending queue in 2–3 minimal parallel DB waves.

    Replaces the 8-request frontend waterfall (applications + leases + N*payments + N*tickets)
    without signing storage URLs, loading gallery photos, or hydrating full lease workspaces.
    """
    owned_props, active_leases = run_parallel(
        lambda: (
            sb.table("properties")
            .select("id,title")
            .eq("owner_id", landlord_id)
            .execute()
        ).data
        or [],
        lambda: (
            sb.table("leases")
            .select("id,property_id,tenant_id")
            .eq("landlord_id", landlord_id)
            .eq("status", "active")
            .order("created_at", desc=True)
            .limit(10)
            .execute()
        ).data
        or [],
    )

    prop_titles = {str(p["id"]): str(p.get("title") or "Your property") for p in owned_props}
    prop_ids = list(prop_titles.keys())
    lease_by_id = {str(l["id"]): l for l in active_leases}
    lease_ids = list(lease_by_id.keys())

    wave2_tasks: list[tuple[str, Any]] = []
    if prop_ids:
        wave2_tasks.append(
            (
                "apps",
                lambda: (
                    sb.table("applications")
                    .select("id,property_id,applicant_id,status,match_score,created_at")
                    .in_("property_id", prop_ids)
                    .in_("status", list(OPEN_APPLICATION_STATUSES))
                    .order("match_score", desc=True)
                    .order("created_at", desc=True)
                    .limit(4)
                    .execute()
                ).data
                or [],
            )
        )
    if lease_ids:
        wave2_tasks.append(
            (
                "payments",
                lambda: (
                    sb.table("rent_payments")
                    .select("id,lease_id,amount,period_month,period_year")
                    .in_("lease_id", lease_ids)
                    .eq("status", "pending_verification")
                    .execute()
                ).data
                or [],
            )
        )
        wave2_tasks.append(
            (
                "tickets",
                lambda: (
                    sb.table("maintenance_tickets")
                    .select("id,lease_id,description")
                    .in_("lease_id", lease_ids)
                    .eq("status", "awaiting_approval")
                    .execute()
                ).data
                or [],
            )
        )

    wave2 = (
        dict(
            zip(
                (k for k, _ in wave2_tasks),
                run_parallel(*(fn for _, fn in wave2_tasks)),
                strict=True,
            )
        )
        if wave2_tasks
        else {}
    )

    pending_apps: list[dict[str, Any]] = wave2.get("apps", [])
    pending_payments: list[dict[str, Any]] = wave2.get("payments", [])
    pending_tickets: list[dict[str, Any]] = wave2.get("tickets", [])

    if not pending_apps and not pending_payments and not pending_tickets:
        return LandlordPendingActionsResponse(items=[], total=0)

    user_ids: set[str] = set()
    for app in pending_apps:
        if app.get("applicant_id"):
            user_ids.add(str(app["applicant_id"]))
    for pay in pending_payments:
        lease = lease_by_id.get(str(pay.get("lease_id") or ""))
        if lease and lease.get("tenant_id"):
            user_ids.add(str(lease["tenant_id"]))

    app_ids = [str(a["id"]) for a in pending_apps]

    wave3_tasks: list[tuple[str, Any]] = []
    if user_ids:
        wave3_tasks.append(
            (
                "profiles",
                lambda: (
                    sb.table("profiles")
                    .select("id,full_name")
                    .in_("id", list(user_ids))
                    .execute()
                ).data
                or [],
            )
        )
    if app_ids:
        wave3_tasks.append(
            (
                "verifs",
                lambda: (
                    sb.table("tenant_verifications")
                    .select("application_id")
                    .in_("application_id", app_ids)
                    .execute()
                ).data
                or [],
            )
        )

    wave3 = (
        dict(
            zip(
                (k for k, _ in wave3_tasks),
                run_parallel(*(fn for _, fn in wave3_tasks)),
                strict=True,
            )
        )
        if wave3_tasks
        else {}
    )

    names_by_id = {
        str(p["id"]): str(p.get("full_name") or "") for p in wave3.get("profiles", [])
    }
    verif_counts: dict[str, int] = {}
    for v in wave3.get("verifs", []):
        aid = str(v["application_id"])
        verif_counts[aid] = verif_counts.get(aid, 0) + 1

    items: list[LandlordPendingActionItem] = []

    for app in pending_apps:
        aid = str(app["id"])
        applicant_name = names_by_id.get(str(app.get("applicant_id") or "")) or "Tenant applicant"
        prop_title = prop_titles.get(str(app.get("property_id") or ""), "your property")
        doc_count = verif_counts.get(aid, 0)
        status_label = str(app.get("status") or "submitted").replace("_", " ")
        items.append(
            LandlordPendingActionItem(
                id=f"app-{aid}",
                kind="application",
                title=f"{applicant_name} applied for {prop_title}",
                subtitle=f"Status: {status_label} · {doc_count} document{'s' if doc_count != 1 else ''} uploaded",
                href="/landlord/applications",
                cta="Review applicant",
            )
        )

    for slip in pending_payments:
        lid = str(slip["lease_id"])
        lease = lease_by_id.get(lid) or {}
        prop_name = prop_titles.get(str(lease.get("property_id") or ""), "Active lease")
        tenant_name = names_by_id.get(str(lease.get("tenant_id") or "")) or "Tenant"
        amount = float(slip.get("amount") or 0)
        items.append(
            LandlordPendingActionItem(
                id=f"pay-{slip['id']}",
                kind="payment",
                title=f"Rent slip awaiting verification (PKR {amount:,.0f})",
                subtitle=f"{prop_name} · {tenant_name}",
                href=f"/landlord/leases/{lid}?tab=payments",
                cta="Verify rent slip",
            )
        )

    for ticket in pending_tickets:
        lid = str(ticket["lease_id"])
        lease = lease_by_id.get(lid) or {}
        prop_name = prop_titles.get(str(lease.get("property_id") or ""), "Active lease")
        desc = str(ticket.get("description") or "").strip()
        snippet = f"{desc[:90]}…" if len(desc) > 90 else desc
        items.append(
            LandlordPendingActionItem(
                id=f"rep-{ticket['id']}",
                kind="repair",
                title="Repair request awaiting approval",
                subtitle=f"{prop_name} — {snippet}",
                href=f"/landlord/leases/{lid}?tab=maintenance",
                cta="Review repair",
            )
        )

    return LandlordPendingActionsResponse(items=items, total=len(items))
