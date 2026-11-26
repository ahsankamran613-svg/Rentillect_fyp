"""
Rentillect — Leases & Private Document Vault API Router (Phase 4 / Module 5)

Exposes:
  - `POST /api/v1/leases` (Landlord): Draft flexible-term Lease + checklist + PDF
  - `GET /api/v1/leases` (Landlord / Tenant): List user's leases
  - `GET /api/v1/leases/{id}` (Landlord / Tenant): Full Lease Workspace detail
  - `POST /api/v1/leases/{id}/upload-signed` (Landlord): Activate lease & schedule rent
  - `POST /api/v1/leases/{id}/notices` (Landlord / Tenant): Generate ReportLab notice PDF
  - `GET/POST/DELETE /api/v1/leases/{id}/vault` (Landlord / Tenant): Private Vault manager
"""

from __future__ import annotations

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)

from app.db import get_supabase_admin
from app.dependencies import get_current_user, require_role
from app.models.lease import (
    LeaseCreateRequest,
    LeaseDetailOut,
    LeaseSummaryOut,
    NoticeGenerateRequest,
    NoticeGenerateResponse,
    SignedLeaseUploadResponse,
    VaultDocCategory,
    VaultDocumentOut,
)
from app.models.profile import AuthenticatedUser
from app.services.lease_service import (
    create_lease_from_application,
    create_notice_for_lease,
    get_lease_detail_for_user,
    list_user_leases,
    upload_signed_lease_pdf,
)
from app.services.vault_service import (
    delete_vault_document,
    list_vault_documents,
    upload_vault_document,
)

router = APIRouter(prefix="/leases", tags=["Leases & Vault"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.post("", response_model=LeaseDetailOut, status_code=status.HTTP_201_CREATED)
def post_lease(
    payload: LeaseCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> LeaseDetailOut:
    """Convert an accepted application into a dynamic-term draft Lease."""
    sb = _require_db()
    return create_lease_from_application(sb, landlord_id=current_user.id, payload=payload)


@router.get("", response_model=list[LeaseSummaryOut])
def get_leases(
    role: str | None = Query(default=None, pattern="^(landlord|tenant)$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[LeaseSummaryOut]:
    """List leases where the authenticated user participates as landlord or tenant."""
    sb = _require_db()
    return list_user_leases(sb, caller_id=current_user.id, role_filter=role)


@router.get("/{lease_id}", response_model=LeaseDetailOut)
def get_lease(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseDetailOut:
    """Retrieve full lease workspace details, checklist, vault docs, and signed URLs."""
    sb = _require_db()
    return get_lease_detail_for_user(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post("/{lease_id}/upload-signed", response_model=SignedLeaseUploadResponse)
async def post_upload_signed_lease(
    lease_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    defer_ai: bool = Query(
        default=False,
        description="Skip post-response BackgroundTasks so the frontend invokes /ai/ingest explicitly.",
    ),
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> SignedLeaseUploadResponse:
    """Upload executed E-Stamp Lease PDF, activate tenancy, and schedule N rent rows."""
    sb = _require_db()
    file_bytes = await file.read()
    return upload_signed_lease_pdf(
        sb,
        lease_id=lease_id,
        landlord_id=current_user.id,
        file_bytes=file_bytes,
        filename=file.filename or "signed_lease.pdf",
        background_tasks=background_tasks,
        defer_ai=defer_ai,
    )


@router.post(
    "/{lease_id}/notices",
    response_model=NoticeGenerateResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_lease_notice(
    lease_id: str,
    payload: NoticeGenerateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> NoticeGenerateResponse:
    """Generate an official ReportLab notice PDF, store in Vault, and post to Chat."""
    sb = _require_db()
    return create_notice_for_lease(
        sb,
        lease_id=lease_id,
        caller_id=current_user.id,
        payload=payload,
    )


@router.get("/{lease_id}/vault", response_model=list[VaultDocumentOut])
def get_lease_vault(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[VaultDocumentOut]:
    """List private vault documents for this lease with short-lived signed URLs."""
    sb = _require_db()
    return list_vault_documents(sb, lease_id=lease_id, caller_id=current_user.id)


@router.post(
    "/{lease_id}/vault",
    response_model=VaultDocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_lease_vault_document(
    lease_id: str,
    category: VaultDocCategory = Form(...),
    title: str = Form(...),
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> VaultDocumentOut:
    """Upload a private PDF or image into this lease's document vault."""
    sb = _require_db()
    file_bytes = await file.read()
    return upload_vault_document(
        sb,
        lease_id=lease_id,
        caller_id=current_user.id,
        category=category,
        title=title,
        file_bytes=file_bytes,
        filename=file.filename or "document.pdf",
        content_type=file.content_type,
    )


@router.delete("/{lease_id}/vault/{doc_id}")
def delete_lease_vault_document(
    lease_id: str,
    doc_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    """Delete a private vault document from storage and database."""
    sb = _require_db()
    return delete_vault_document(
        sb,
        lease_id=lease_id,
        doc_id=doc_id,
        caller_id=current_user.id,
    )
