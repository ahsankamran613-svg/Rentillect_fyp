"""
Rentillect — AI CNIC & Document Verification API Router (Phase 3 / Module 4)

Exposes multipart document upload (OpenCV Quality Gate -> Private Storage ->
Gemini Vision -> RapidFuzz -> Fit Score update), signed-URL document retrieval
for applicants & property owners, and landlord manual verification overrides.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.profile import AuthenticatedUser
from app.models.verification import (
    TenantVerificationOut,
    VerificationDocType,
    VerificationOverrideRequest,
)
from app.services.verification_service import (
    list_application_verifications,
    override_verification_status,
    upload_and_verify_document,
)

applications_verif_router = APIRouter(prefix="/applications", tags=["verifications"])
router = APIRouter(prefix="/verifications", tags=["verifications"])


def _require_db():
    """Return configured Supabase admin client or raise HTTP 503."""
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@applications_verif_router.post(
    "/{application_id}/verifications",
    response_model=TenantVerificationOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_application_verification(
    application_id: str,
    document_type: VerificationDocType = Form(...),
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(require_role("tenant")),
) -> TenantVerificationOut:
    """Upload CNIC front/back or income proof and run the 3-step AI verification pipeline."""
    image_bytes = await file.read()
    return upload_and_verify_document(
        _require_db(),
        application_id=application_id,
        tenant_id=current_user.id,
        document_type=document_type,
        image_bytes=image_bytes,
        content_type=file.content_type or "image/jpeg",
    )


@applications_verif_router.get(
    "/{application_id}/verifications",
    response_model=list[TenantVerificationOut],
)
def get_application_verifications(
    application_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[TenantVerificationOut]:
    """List verification records and 5-minute signed URLs for applicant or property owner."""
    return list_application_verifications(
        _require_db(),
        application_id=application_id,
        caller_id=current_user.id,
    )


@router.patch("/{verification_id}/override", response_model=TenantVerificationOut)
def patch_verification_override(
    verification_id: str,
    payload: VerificationOverrideRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> TenantVerificationOut:
    """Manually override a document verification (`verified`/`rejected`) and refresh Fit Score."""
    return override_verification_status(
        _require_db(),
        verification_id=verification_id,
        landlord_id=current_user.id,
        payload=payload,
    )
