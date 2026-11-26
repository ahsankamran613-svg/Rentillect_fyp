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

from app.models.application import (
    ApplicantProfileSummary,
    ApplicationCreateRequest,
    ApplicationOut,
    ApplicationPropertySummary,
    ApplicationStatus,
    ApplicationStatusUpdateRequest,
    MatchTier,
    ScoreBreakdown,
    VerificationSummaryOut,
)
from app.models.profile import CNIC_REGEX

OPEN_APPLICATION_STATUSES: frozenset[str] = frozenset(
    {"submitted", "verifying_docs", "shortlisted"}
)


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
) -> tuple[int, ScoreBreakdown]:
    """Compute the Advisory Low-Potency Pakistani Fit Score (0–100).

    Design invariant (Zero Gatekeeping):
      - Strictly advisory; never auto-rejects an applicant or blocks acceptance.
      - Affordability calibrated to PBS HIES 2024–25 (~28.6% urban), UN-Habitat
        SDG 11.1.1 (30%/50%), and SBP DBR Regulations (40%/50%/65%).
      - Identity verification starts at a neutral 12/25 before upload, rises to
        25/25 once both CNIC front & back verify, and drops to 0/25 only on a
        rejected or expired CNIC (required for Police Registration).
    """
    advisory_notes: list[str] = []

    # 1. Affordability (35 pts max; soft floor of 12 pts)
    ratio: float | None = None
    if monthly_income <= 0:
        affordability = 12
        affordability_context = "Confirm household or sponsor income (stated income PKR 0)"
        advisory_notes.append(affordability_context)
    else:
        ratio = round(float(rent_amount) / float(monthly_income), 4)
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

    # 4. Listing Occupancy Alignment (20 pts max; soft 10-pt fallback on mismatch)
    pref = (occupancy_preference or "any").strip().lower()
    occ = (occupancy_type or "family").strip().lower()
    occupancy_note: str | None = None

    if pref == "any":
        occupancy_fit = 20
    elif pref == "family_only" and occ == "family":
        occupancy_fit = 20
    elif pref == "bachelors_only" and occ in ("bachelors", "students", "individual"):
        occupancy_fit = 20
    elif pref == "female_only" and occ in ("individual", "students"):
        occupancy_fit = 20
        occupancy_note = "Listing specifies Female Only; confirm eligibility directly."
    else:
        occupancy_fit = 10
        occupancy_note = (
            f"Soft preference note: listing prefers {pref.replace('_', ' ')}, "
            f"applicant applied as {occ}."
        )
        advisory_notes.append(occupancy_note)

    total = max(0, min(100, affordability + verification_pts + refs_proof + occupancy_fit))
    match_tier: MatchTier = (
        "Strong Match" if total >= 80 else "Good Match" if total >= 60 else "Review Recommended"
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

    # Fetch properties + city/area/cover image maps
    prop_map: dict[str, ApplicationPropertySummary] = {}
    if prop_ids:
        p_rows = (
            sb.table("properties")
            .select(
                "id,title,property_type,rent_amount,city_id,area_id,jurisdiction,occupancy_preference"
            )
            .in_("id", prop_ids)
            .execute()
        ).data or []
        city_ids = sorted({int(p["city_id"]) for p in p_rows if p.get("city_id") is not None})
        area_ids = sorted({int(p["area_id"]) for p in p_rows if p.get("area_id") is not None})

        city_map = (
            {
                int(c["id"]): str(c["name"])
                for c in (sb.table("cities").select("id,name").in_("id", city_ids).execute().data or [])
            }
            if city_ids
            else {}
        )
        area_map = (
            {
                int(a["id"]): str(a["name"])
                for a in (sb.table("areas").select("id,name").in_("id", area_ids).execute().data or [])
            }
            if area_ids
            else {}
        )
        cover_map: dict[str, str] = {}
        img_rows = (
            sb.table("property_images")
            .select("property_id,cloudinary_url,is_cover,display_order")
            .in_("property_id", prop_ids)
            .order("is_cover", desc=True)
            .order("display_order")
            .execute()
        ).data or []
        for img in img_rows:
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
                cover_image_url=cover_map.get(pid),
            )

    # Fetch applicant profiles for landlord side-by-side CNIC review
    applicant_map: dict[str, ApplicantProfileSummary] = {}
    if include_applicant and applicant_ids:
        prof_rows = (
            sb.table("profiles")
            .select("id,full_name,father_or_husband_name,phone,cnic,permanent_address")
            .in_("id", applicant_ids)
            .execute()
        ).data or []
        for prof in prof_rows:
            applicant_map[str(prof["id"])] = ApplicantProfileSummary.model_validate(prof)

    # Fetch verification summaries per application
    verif_map: dict[str, list[VerificationSummaryOut]] = {}
    v_rows = (
        sb.table("tenant_verifications")
        .select(
            "id,application_id,document_type,status,quality_passed,is_cnic_expired,"
            "extraction_confidence,cross_ref_scores,review_notes,updated_at"
        )
        .in_("application_id", app_ids)
        .execute()
    ).data or []
    for v in v_rows:
        aid = str(v["application_id"])
        verif_map.setdefault(aid, []).append(VerificationSummaryOut.model_validate(v))

    # Fetch any linked lease created from these applications so UI can link directly
    lease_map: dict[str, tuple[str, str]] = {}
    if app_ids:
        try:
            l_rows = (
                sb.table("leases")
                .select("id,application_id,status")
                .in_("application_id", app_ids)
                .execute()
            ).data or []
            for lr in l_rows:
                if lr.get("application_id"):
                    lease_map[str(lr["application_id"])] = (
                        str(lr["id"]),
                        str(lr.get("status") or ""),
                    )
        except Exception:
            pass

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
    )

    record = {
        "property_id": payload.property_id,
        "applicant_id": applicant_id,
        "status": "submitted",
        "occupancy_type": payload.occupancy_type,
        "household_size": payload.household_size,
        "income_source": payload.income_source,
        "occupation": payload.occupation,
        "employer_or_institution": payload.employer_or_institution,
        "monthly_income": payload.monthly_income,
        "move_in_date": payload.move_in_date.isoformat(),
        "intended_months": payload.intended_months,
        "guarantors": guarantors_data,
        "additional_notes": payload.additional_notes,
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
