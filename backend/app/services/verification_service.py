"""
Rentillect — AI CNIC & Document Verification Service (Phase 3 / Module 4)

Orchestrates the 3-step verification pipeline:
  1. OpenCV Quality Gate (`quality_gate.py`) — rejects blurry/glared/low-res
     images with HTTP 422 before spending any Gemini tokens.
  2. Private Supabase Storage (`verification-docs`) + Google Gemini Vision
     structured extraction (`gemini_client.generate_content_with_fallback`).
  3. RapidFuzz cross-reference against the tenant's profile + auto-verdict,
     followed by live recalculation of `applications.match_score` and status
     (without ever auto-rejecting the tenancy application itself).
"""

from __future__ import annotations

from datetime import date, datetime
import re
from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError
from supabase import Client

from app.models.profile import CNIC_REGEX
from app.models.verification import (
    CNICExtractionResult,
    CrossRefScores,
    IncomeProofExtractionResult,
    TenantVerificationOut,
    VerificationDocType,
    VerificationOverrideRequest,
    VerificationStatus,
)
from app.services.application_service import calculate_advisory_fit_score
from app.services.file_validation import IMAGE_ONLY_MIMES, validate_uploaded_file
from app.services.gemini_client import (
    GeminiUnavailableError,
    generate_content_with_fallback,
)
from app.services.quality_gate import evaluate_document_quality

VERIFICATION_BUCKET = "verification-docs"
SIGNED_URL_TTL_SECONDS = 300  # 5-minute private viewing window
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB

_CNIC_EXTRACTION_PROMPT = (
    "You are extracting identity fields from a Pakistani NADRA Smart CNIC image "
    "(front or back side). Return exact text visible on the card as structured JSON. "
    "Format `cnic_number` as XXXXX-XXXXXXX-X if 13 digits are visible. "
    "For `date_of_birth` and `date_of_expiry`, preserve YYYY-MM-DD or DD.MM.YYYY "
    "(or 'Lifetime' if printed as lifetime). Leave fields null if not visible on this side."
)

_INCOME_EXTRACTION_PROMPT = (
    "You are extracting income verification details from a Pakistani salary slip, "
    "bank statement, employment letter, or remittance proof. Return structured JSON "
    "with holder_name, employer_or_issuer, document_kind, monthly_income_pkr (numeric "
    "PKR amount if clearly stated), statement_period, and confidence (0.0 to 1.0)."
)


def normalize_pakistani_name(name: str | None) -> str:
    """Normalize Pakistani name abbreviations (Mohd/Muhd/M. -> Muhammad) for fuzzy matching."""
    if not name:
        return ""
    cleaned = name.lower().strip()
    # Expand common Pakistani abbreviations for Muhammad before stripping punctuation
    cleaned = re.sub(r"\b(?:mohd|muhd|mhd|md)\.?(?=\s|$)", "muhammad", cleaned)
    cleaned = re.sub(r"\bm\.(?=\s+[a-z])", "muhammad", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_cnic_number(raw: str | None) -> str | None:
    """Normalize a 13-digit CNIC string into canonical `XXXXX-XXXXXXX-X` format."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 13:
        return None
    formatted = f"{digits[:5]}-{digits[5:12]}-{digits[12]}"
    return formatted if CNIC_REGEX.match(formatted) else None


def parse_expiry_date(raw: str | None, *, today: date | None = None) -> tuple[date | None, bool]:
    """Parse NADRA CNIC expiry date and check whether the card is expired.

    NADRA lifetime CNICs ('Lifetime') never expire (`is_expired=False`).
    """
    if not raw or not raw.strip():
        return None, False
    cleaned = raw.strip()
    if "lifetime" in cleaned.lower():
        return None, False

    ref_today = today or date.today()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y"):
        try:
            parsed = datetime.strptime(cleaned, fmt).date()
            return parsed, parsed < ref_today
        except ValueError:
            continue
    return None, False


def evaluate_cnic_verdict(
    *,
    document_type: VerificationDocType,
    extracted_full_name: str | None,
    extracted_cnic: str | None,
    extracted_father_name: str | None,
    is_cnic_expired: bool,
    profile_full_name: str | None,
    profile_cnic: str | None,
    profile_father_name: str | None = None,
) -> tuple[VerificationStatus, CrossRefScores]:
    """Cross-reference OCR fields against user profile via RapidFuzz and emit verdict.

    Exact M4 verdict cutoffs:
      - `is_cnic_expired` OR `cnic_exact == 0` OR `name_ratio < 60` -> `rejected`
      - `name_ratio >= 85` AND `cnic_exact == 100` -> `verified`
      - `60 <= name_ratio < 85` AND `cnic_exact == 100` -> `flagged` (manual review)
    """
    from rapidfuzz import fuzz

    ext_digits = re.sub(r"\D", "", extracted_cnic or "")
    prof_digits = re.sub(r"\D", "", profile_cnic or "")
    cnic_exact = 100 if (len(ext_digits) == 13 and ext_digits == prof_digits) else 0

    father_ratio: float | None = None
    if extracted_father_name and profile_father_name:
        father_ratio = round(
            float(
                fuzz.token_sort_ratio(
                    normalize_pakistani_name(extracted_father_name),
                    normalize_pakistani_name(profile_father_name),
                )
            ),
            2,
        )

    # Smart CNIC back side often displays only the CNIC number and address (no English name)
    if document_type == "cnic_back" and not (extracted_full_name or "").strip():
        if is_cnic_expired:
            return "rejected", CrossRefScores(
                cnic_exact=cnic_exact,
                father_name_ratio=father_ratio,
                overall=0.0,
                reason="CNIC is expired.",
            )
        if cnic_exact == 100:
            return "verified", CrossRefScores(
                cnic_exact=100,
                father_name_ratio=father_ratio,
                overall=100.0,
                reason="CNIC back number matched profile.",
            )
        return "rejected", CrossRefScores(
            cnic_exact=0,
            father_name_ratio=father_ratio,
            overall=0.0,
            reason="CNIC number on card back does not match profile CNIC.",
        )

    norm_ext = normalize_pakistani_name(extracted_full_name)
    norm_prof = normalize_pakistani_name(profile_full_name)
    name_ratio = (
        round(float(fuzz.token_sort_ratio(norm_ext, norm_prof)), 2)
        if (norm_ext and norm_prof)
        else 0.0
    )

    overall = round(0.5 * cnic_exact + 0.5 * name_ratio, 2)

    if is_cnic_expired:
        return "rejected", CrossRefScores(
            name_ratio=name_ratio,
            cnic_exact=cnic_exact,
            father_name_ratio=father_ratio,
            overall=0.0,
            reason="CNIC is expired.",
        )
    if cnic_exact == 0:
        return "rejected", CrossRefScores(
            name_ratio=name_ratio,
            cnic_exact=0,
            father_name_ratio=father_ratio,
            overall=overall,
            reason="Extracted CNIC does not match your profile CNIC.",
        )
    if name_ratio < 60.0:
        return "rejected", CrossRefScores(
            name_ratio=name_ratio,
            cnic_exact=cnic_exact,
            father_name_ratio=father_ratio,
            overall=overall,
            reason=f"Name match too low ({name_ratio:.0f}%).",
        )
    if name_ratio >= 85.0 and cnic_exact == 100:
        return "verified", CrossRefScores(
            name_ratio=name_ratio,
            cnic_exact=100,
            father_name_ratio=father_ratio,
            overall=overall,
            reason="CNIC number and holder name verified.",
        )

    return "flagged", CrossRefScores(
        name_ratio=name_ratio,
        cnic_exact=cnic_exact,
        father_name_ratio=father_ratio,
        overall=overall,
        reason=f"Partial name match ({name_ratio:.0f}%); landlord visual check recommended.",
    )


def evaluate_income_proof_verdict(
    *,
    holder_name: str | None,
    profile_full_name: str | None,
    income_source: str | None,
) -> tuple[VerificationStatus, CrossRefScores]:
    """Cross-reference income proof holder name; sponsor slips flag softly for review."""
    norm_holder = normalize_pakistani_name(holder_name)
    norm_profile = normalize_pakistani_name(profile_full_name)
    if not norm_holder or not norm_profile:
        return "flagged", CrossRefScores(
            name_ratio=None,
            overall=50.0,
            reason="Holder name not clearly detected; landlord review recommended.",
        )

    from rapidfuzz import fuzz

    name_ratio = round(float(fuzz.token_sort_ratio(norm_holder, norm_profile)), 2)
    if name_ratio >= 85.0:
        return "verified", CrossRefScores(
            name_ratio=name_ratio,
            overall=name_ratio,
            reason="Income document holder matches applicant profile.",
        )
    if name_ratio >= 60.0 or income_source == "student_sponsored":
        return "flagged", CrossRefScores(
            name_ratio=name_ratio,
            overall=name_ratio,
            reason=(
                "Sponsor/parent income document — landlord manual check recommended."
                if income_source == "student_sponsored"
                else f"Partial holder name match ({name_ratio:.0f}%); landlord review recommended."
            ),
        )
    return "rejected", CrossRefScores(
        name_ratio=name_ratio,
        overall=name_ratio,
        reason=f"Income proof holder name mismatch ({name_ratio:.0f}%).",
    )


def extract_document_with_gemini(
    image_bytes: bytes,
    mime_type: str,
    document_type: VerificationDocType,
) -> tuple[dict[str, Any], float, str]:
    """Run Gemini Vision structured JSON extraction with ordered model fallback."""
    schema_cls = (
        IncomeProofExtractionResult
        if document_type == "income_proof"
        else CNICExtractionResult
    )
    prompt = (
        _INCOME_EXTRACTION_PROMPT
        if document_type == "income_proof"
        else _CNIC_EXTRACTION_PROMPT
    )

    from google.genai import types as genai_types

    image_part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    config = genai_types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema_cls,
        temperature=0.0,
    )

    try:
        response, model_used = generate_content_with_fallback(
            contents=[prompt, image_part],
            config=config,
            task="ocr",
        )
    except GeminiUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document verification AI is temporarily unavailable. Please try again shortly.",
        ) from exc

    parsed_obj = getattr(response, "parsed", None)
    if isinstance(parsed_obj, schema_cls):
        parsed = parsed_obj
    else:
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Document verification AI returned an empty response. Please try again shortly.",
            )
        try:
            parsed = schema_cls.model_validate_json(raw_text)
        except (ValidationError, TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Document verification AI returned a malformed response. Please try again shortly.",
            ) from exc

    data = parsed.model_dump()
    return data, float(parsed.confidence), model_used


def _upload_private_document(
    sb: Client,
    storage_path: str,
    image_bytes: bytes,
    content_type: str,
) -> None:
    """Upload document image bytes into Supabase private bucket `verification-docs`."""
    sb.storage.from_(VERIFICATION_BUCKET).upload(
        path=storage_path,
        file=image_bytes,
        file_options={"content-type": content_type, "upsert": "true"},
    )


def _create_signed_url(sb: Client, storage_path: str) -> str | None:
    """Create a 5-minute signed URL for viewing a private verification document."""
    try:
        res = sb.storage.from_(VERIFICATION_BUCKET).create_signed_url(
            storage_path,
            SIGNED_URL_TTL_SECONDS,
        )
        if isinstance(res, dict):
            return res.get("signedURL") or res.get("signedUrl") or res.get("signed_url")
        return getattr(res, "signed_url", None) or getattr(res, "signedURL", None)
    except Exception:
        return None


def recalculate_application_after_verification(
    sb: Client,
    application_id: str,
) -> tuple[int, str]:
    """Recompute `match_score`, `score_breakdown`, and progress pipeline status.

    Never auto-rejects an application; progresses `submitted -> verifying_docs`
    on first upload and `-> shortlisted` once both CNIC sides verify.
    """
    app_row = (
        sb.table("applications").select("*").eq("id", application_id).limit(1).execute().data or [None]
    )[0]
    if not app_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    prop_row = (
        sb.table("properties")
        .select("rent_amount,occupancy_preference,govt_hiring_mode,govt_hiring_bps_min,govt_hiring_bps_max")
        .eq("id", app_row["property_id"])
        .limit(1)
        .execute()
        .data
        or [{}]
    )[0]
    verifications = (
        sb.table("tenant_verifications")
        .select("*")
        .eq("application_id", application_id)
        .execute()
    ).data or []

    score, breakdown = calculate_advisory_fit_score(
        rent_amount=float(prop_row.get("rent_amount") or 0),
        monthly_income=float(app_row.get("monthly_income") or 0),
        occupancy_preference=str(prop_row.get("occupancy_preference") or "any"),
        occupancy_type=str(app_row.get("occupancy_type") or "family"),
        income_source=app_row.get("income_source"),
        employer_or_institution=app_row.get("employer_or_institution"),
        guarantors=app_row.get("guarantors") or [],
        verifications=verifications,
        applicant_gender=app_row.get("applicant_gender"),
        is_govt_hiring=bool(app_row.get("is_govt_hiring")),
        govt_entitlement_ceiling=(
            float(app_row["govt_entitlement_ceiling"])
            if app_row.get("govt_entitlement_ceiling") is not None
            else None
        ),
        govt_bps_grade=app_row.get("govt_bps_grade"),
        govt_hiring_mode=str(prop_row.get("govt_hiring_mode") or "not_eligible"),
        govt_hiring_bps_min=prop_row.get("govt_hiring_bps_min"),
        govt_hiring_bps_max=prop_row.get("govt_hiring_bps_max"),
    )

    current_status = str(app_row.get("status") or "submitted")
    new_status = current_status
    if current_status in ("submitted", "verifying_docs"):
        by_type = {str(v["document_type"]): v for v in verifications}
        front_ok = (by_type.get("cnic_front") or {}).get("status") == "verified"
        back_ok = (by_type.get("cnic_back") or {}).get("status") == "verified"
        if front_ok and back_ok and not breakdown.hard_mismatch:
            new_status = "shortlisted"
        elif verifications:
            new_status = "verifying_docs"

    sb.table("applications").update(
        {
            "match_score": score,
            "score_breakdown": breakdown.model_dump(),
            "status": new_status,
        }
    ).eq("id", application_id).execute()

    return score, new_status


def upload_and_verify_document(
    sb: Client,
    *,
    application_id: str,
    tenant_id: str,
    document_type: VerificationDocType,
    image_bytes: bytes,
    content_type: str = "image/jpeg",
) -> TenantVerificationOut:
    """Execute the full Module 4 verification pipeline for an uploaded document."""
    # Validate binary magic bytes (rejects SVG/HTML/non-image payloads before OpenCV/Storage)
    mime_type, ext = validate_uploaded_file(
        image_bytes,
        filename=None,
        allowed_mimes=IMAGE_ONLY_MIMES,
        max_bytes=MAX_DOCUMENT_BYTES,
        label="Document image",
    )

    app_res = (
        sb.table("applications").select("*").eq("id", application_id).limit(1).execute()
    )
    if not app_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    app_row = app_res.data[0]

    if str(app_row["applicant_id"]) != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only upload verification documents for your own application.",
        )
    if app_row.get("status") in ("withdrawn", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot upload documents to a withdrawn or rejected application.",
        )

    # Step 1: OpenCV Quality Gate (0 Gemini tokens spent on blurry/glared/tiny photos)
    quality = evaluate_document_quality(image_bytes)
    if not quality.passed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": quality.quality_issues[0],
                "quality_issues": quality.quality_issues,
                "blur_score": quality.blur_score,
                "glare_score": quality.glare_score,
                "width": quality.width,
                "height": quality.height,
            },
        )

    # Step 2: Upload to private bucket + Gemini Vision structured extraction
    storage_path = f"{tenant_id}/{application_id}/{document_type}{ext}"
    _upload_private_document(sb, storage_path, image_bytes, mime_type)

    extracted_data, confidence, model_used = extract_document_with_gemini(
        image_bytes,
        mime_type,
        document_type,
    )

    profile_row = (
        sb.table("profiles")
        .select("full_name,father_or_husband_name,cnic")
        .eq("id", tenant_id)
        .limit(1)
        .execute()
        .data
        or [{}]
    )[0]

    # Step 3: RapidFuzz Cross-Reference & Auto-Verdict
    is_expired = False
    if document_type in ("cnic_front", "cnic_back"):
        normalized_cnic = normalize_cnic_number(extracted_data.get("cnic_number"))
        if normalized_cnic:
            extracted_data["cnic_number"] = normalized_cnic
        _, is_expired = parse_expiry_date(extracted_data.get("date_of_expiry"))

        verdict, cross_ref = evaluate_cnic_verdict(
            document_type=document_type,
            extracted_full_name=extracted_data.get("full_name"),
            extracted_cnic=normalized_cnic or extracted_data.get("cnic_number"),
            extracted_father_name=extracted_data.get("father_or_husband_name"),
            is_cnic_expired=is_expired,
            profile_full_name=profile_row.get("full_name"),
            profile_cnic=profile_row.get("cnic"),
            profile_father_name=profile_row.get("father_or_husband_name"),
        )
    else:
        verdict, cross_ref = evaluate_income_proof_verdict(
            holder_name=extracted_data.get("holder_name"),
            profile_full_name=profile_row.get("full_name"),
            income_source=app_row.get("income_source"),
        )

    record = {
        "application_id": application_id,
        "tenant_id": tenant_id,
        "document_type": document_type,
        "storage_path": storage_path,
        "quality_passed": True,
        "blur_score": quality.blur_score,
        "glare_score": quality.glare_score,
        "quality_issues": [],
        "ocr_engine": model_used[:40],
        "extracted_data": extracted_data,
        "is_cnic_expired": is_expired,
        "extraction_confidence": round(confidence, 3),
        "cross_ref_scores": cross_ref.model_dump(),
        "status": verdict,
        "reviewed_by": None,
        "review_notes": None,
    }

    saved = (
        sb.table("tenant_verifications")
        .upsert(record, on_conflict="application_id,document_type")
        .execute()
    )
    row = (saved.data or [record])[0]

    new_score, new_app_status = recalculate_application_after_verification(sb, application_id)
    signed_url = _create_signed_url(sb, storage_path)

    return TenantVerificationOut.model_validate(
        {
            **row,
            "signed_url": signed_url,
            "application_match_score": new_score,
            "application_status": new_app_status,
        }
    )


def list_application_verifications(
    sb: Client,
    *,
    application_id: str,
    caller_id: str,
) -> list[TenantVerificationOut]:
    """Return verification records with 5-minute signed URLs for applicant or property owner."""
    app_res = (
        sb.table("applications")
        .select("id,property_id,applicant_id,match_score,status")
        .eq("id", application_id)
        .limit(1)
        .execute()
    )
    if not app_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    app_row = app_res.data[0]

    prop_res = (
        sb.table("properties")
        .select("owner_id")
        .eq("id", app_row["property_id"])
        .limit(1)
        .execute()
    )
    owner_id = prop_res.data[0]["owner_id"] if prop_res.data else None

    if str(caller_id) not in (str(app_row["applicant_id"]), str(owner_id)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view these verification documents.",
        )

    rows = (
        sb.table("tenant_verifications")
        .select("*")
        .eq("application_id", application_id)
        .execute()
    ).data or []

    return [
        TenantVerificationOut.model_validate(
            {
                **row,
                "signed_url": _create_signed_url(sb, str(row["storage_path"])),
                "application_match_score": app_row.get("match_score"),
                "application_status": app_row.get("status"),
            }
        )
        for row in rows
    ]


def override_verification_status(
    sb: Client,
    *,
    verification_id: str,
    landlord_id: str,
    payload: VerificationOverrideRequest,
) -> TenantVerificationOut:
    """Allow the property owner to manually verify or reject a document and refresh Fit Score."""
    v_res = (
        sb.table("tenant_verifications")
        .select("*")
        .eq("id", verification_id)
        .limit(1)
        .execute()
    )
    if not v_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification record not found.",
        )
    verif = v_res.data[0]

    app_res = (
        sb.table("applications")
        .select("id,property_id")
        .eq("id", verif["application_id"])
        .limit(1)
        .execute()
    )
    if not app_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    app_row = app_res.data[0]

    prop_res = (
        sb.table("properties")
        .select("owner_id")
        .eq("id", app_row["property_id"])
        .limit(1)
        .execute()
    )
    if not prop_res.data or str(prop_res.data[0]["owner_id"]) != str(landlord_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the property owner can override document verification status.",
        )

    update_fields = {
        "status": payload.status,
        "reviewed_by": landlord_id,
        "review_notes": payload.review_notes,
    }
    updated = (
        sb.table("tenant_verifications")
        .update(update_fields)
        .eq("id", verification_id)
        .execute()
    )
    row = (updated.data or [{**verif, **update_fields}])[0]

    new_score, new_app_status = recalculate_application_after_verification(
        sb,
        str(verif["application_id"]),
    )
    signed_url = _create_signed_url(sb, str(row["storage_path"]))

    return TenantVerificationOut.model_validate(
        {
            **row,
            "signed_url": signed_url,
            "application_match_score": new_score,
            "application_status": new_app_status,
        }
    )
