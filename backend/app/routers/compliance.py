"""
Rentillect — Compliance Checklist API Router (Phase 4 / Module 5)

Exposes `PATCH /api/v1/compliance/{step_id}` supporting both JSON toggles and
multipart form uploads when attaching a statutory proof receipt directly into
the private lease vault.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from pydantic import ValidationError

from app.db import get_supabase_admin
from app.dependencies import get_current_user
from app.models.compliance import ComplianceStepOut, ComplianceStepUpdateRequest
from app.models.profile import AuthenticatedUser
from app.services.compliance_service import update_compliance_step

router = APIRouter(prefix="/compliance", tags=["Compliance"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


def _parse_bool_form(raw: object, default: bool = True) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() not in ("false", "0", "no", "off", "")
    return default


@router.patch("/{step_id}", response_model=ComplianceStepOut)
async def patch_compliance_step(
    step_id: str,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ComplianceStepOut:
    """Mark a statutory compliance checklist step complete/incomplete with optional proof upload."""
    sb = _require_db()
    content_type = (request.headers.get("content-type") or "").lower()

    is_completed = True
    proof_document_id: str | None = None
    proof_file_bytes: bytes | None = None
    proof_filename: str | None = None
    proof_content_type: str | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        is_completed = _parse_bool_form(form.get("is_completed"), default=True)
        raw_doc_id = form.get("proof_document_id")
        if isinstance(raw_doc_id, str) and raw_doc_id.strip():
            proof_document_id = raw_doc_id.strip()

        upload = form.get("file")
        if isinstance(upload, UploadFile) or hasattr(upload, "read"):
            proof_file_bytes = await upload.read()  # type: ignore[union-attr]
            proof_filename = getattr(upload, "filename", None) or "proof.pdf"
            proof_content_type = getattr(upload, "content_type", None)
    else:
        try:
            body = await request.json()
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON payload.",
            ) from exc
        try:
            parsed = ComplianceStepUpdateRequest.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=exc.errors(),
            ) from exc
        is_completed = parsed.is_completed
        proof_document_id = parsed.proof_document_id

    return update_compliance_step(
        sb,
        step_id=step_id,
        caller_id=current_user.id,
        is_completed=is_completed,
        proof_document_id=proof_document_id,
        proof_file_bytes=proof_file_bytes,
        proof_filename=proof_filename,
        proof_content_type=proof_content_type,
    )
