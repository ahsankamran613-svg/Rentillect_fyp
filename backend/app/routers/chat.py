"""
Rentillect — Context-Aware Chat & Evidence Export Router (Phase 7 / Module 9)

Endpoints:
  - GET  /api/v1/chat/rooms                      — List user's tenancy-anchored rooms
  - POST /api/v1/chat/rooms                      — Get or create room (blocks self-chat)
  - GET  /api/v1/chat/rooms/{room_id}/messages   — Paginated messages + signed attachment URLs
  - POST /api/v1/chat/rooms/{room_id}/messages   — Send text or tagged private attachment (JSON or multipart)
  - GET  /api/v1/chat/rooms/{room_id}/search     — PostgreSQL GIN full-text search (?q=)
  - POST /api/v1/chat/rooms/{room_id}/export-evidence — Compile Chronological Tenancy Evidence PDF
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.db import get_supabase_admin
from app.dependencies import require_role
from app.models.chat import (
    AttachmentTag,
    ChatMessageOut,
    ChatMessagesResponse,
    ChatRoomCreateRequest,
    ChatRoomOut,
    ChatSearchResponse,
    EvidenceExportResponse,
)
from app.models.profile import AuthenticatedUser
from app.services.chat_service import (
    VALID_ATTACHMENT_TAGS,
    export_room_evidence_pdf,
    get_or_create_chat_room,
    list_chat_rooms,
    list_room_messages,
    search_room_messages,
    send_room_message,
)

router = APIRouter(prefix="/chat", tags=["chat"])


def _require_db():
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


@router.get("/rooms", response_model=list[ChatRoomOut])
def get_my_chat_rooms(
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> list[ChatRoomOut]:
    """List tenancy-anchored chat rooms for the authenticated Landlord or Tenant."""
    sb = _require_db()
    return list_chat_rooms(sb, caller_id=current_user.id)


@router.post("/rooms", response_model=ChatRoomOut, status_code=status.HTTP_201_CREATED)
def create_or_get_room(
    payload: ChatRoomCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> ChatRoomOut:
    """Get or create a chat room for `(property_id, landlord_id, tenant_id)`."""
    sb = _require_db()
    return get_or_create_chat_room(sb, caller_id=current_user.id, payload=payload)


@router.get("/rooms/{room_id}/messages", response_model=ChatMessagesResponse)
def get_room_messages(
    room_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> ChatMessagesResponse:
    """Return chronological messages for a room with signed URLs for private attachments."""
    sb = _require_db()
    return list_room_messages(sb, room_id=room_id, caller_id=current_user.id, limit=limit)


@router.post(
    "/rooms/{room_id}/messages",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_room_message(
    room_id: str,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> ChatMessageOut:
    """Send a text message or upload a tagged private attachment (supports JSON or multipart)."""
    sb = _require_db()
    content_type = (request.headers.get("content-type") or "").lower()

    content_text: str | None = None
    attachment_tag: AttachmentTag | None = None
    attachment_file: tuple[bytes, str, str | None] | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_content = form.get("content")
        content_text = str(raw_content) if raw_content is not None else None
        raw_tag = form.get("attachment_tag")
        if raw_tag is not None:
            tag_str = str(raw_tag).strip()
            if tag_str:
                if tag_str not in VALID_ATTACHMENT_TAGS:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Invalid attachment_tag. Allowed: payment_proof, utility_bill, repair_photo, document.",
                    )
                attachment_tag = tag_str  # type: ignore[assignment]
        upload: Any = form.get("file")
        if upload is not None and hasattr(upload, "read"):
            file_bytes = await upload.read()
            if file_bytes:
                attachment_file = (
                    file_bytes,
                    getattr(upload, "filename", None) or "attachment.jpg",
                    getattr(upload, "content_type", None),
                )
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON payload.",
            ) from exc
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Request body must be a JSON object.",
            )
        raw_content = body.get("content")
        content_text = str(raw_content) if raw_content is not None else None

    return send_room_message(
        sb,
        room_id=room_id,
        caller_id=current_user.id,
        content=content_text,
        attachment_tag=attachment_tag,
        attachment_file=attachment_file,
    )


@router.get("/rooms/{room_id}/search", response_model=ChatSearchResponse)
def search_messages(
    room_id: str,
    q: str = Query(..., min_length=1, description="Full-text search query"),
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> ChatSearchResponse:
    """Full-text search across historical messages in a tenancy chat room."""
    sb = _require_db()
    return search_room_messages(sb, room_id=room_id, caller_id=current_user.id, query=q)


@router.post("/rooms/{room_id}/export-evidence", response_model=EvidenceExportResponse)
def export_evidence_dossier(
    room_id: str,
    current_user: AuthenticatedUser = Depends(require_role("landlord", "tenant")),
) -> EvidenceExportResponse:
    """Compile a Chronological Tenancy & Dispute Evidence PDF and store it in Vault."""
    sb = _require_db()
    return export_room_evidence_pdf(sb, room_id=room_id, caller_id=current_user.id)
