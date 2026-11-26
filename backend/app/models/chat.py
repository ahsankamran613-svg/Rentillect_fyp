"""
Rentillect — Context-Aware Chat & Escalated Dispute Schemas (Phase 7 / Module 9)

Pydantic request and response models for tenancy-anchored chat rooms, realtime
messages (text + structured lifecycle cards + tagged private attachments),
PostgreSQL full-text search, chronological dispute evidence PDF exports, and
user-initiated dispute escalations.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ChatMessageType = Literal[
    "text",
    "payment_card",
    "maintenance_card",
    "notice_card",
    "system_event",
]

AttachmentTag = Literal[
    "payment_proof",
    "utility_bill",
    "repair_photo",
    "document",
]

DisputeCategory = Literal[
    "security_deposit",
    "rent_payment",
    "maintenance_liability",
    "illegal_eviction_or_utility_cut",
    "fraudulent_listing_or_id",
    "other",
]

DisputeStatus = Literal[
    "open",
    "under_mediation",
    "resolved",
    "dismissed",
]


class ChatParticipantSummary(BaseModel):
    """Counterparty identity displayed in the tenancy chat room header and list."""

    id: str
    full_name: str
    phone: str | None = None
    role: Literal["landlord", "tenant"]


class ChatRoomCreateRequest(BaseModel):
    """Get or create a tenancy chat room anchored to a property and two distinct parties."""

    property_id: str
    landlord_id: str | None = None
    tenant_id: str | None = None
    lease_id: str | None = None


class ChatRoomOut(BaseModel):
    """Tenancy-anchored chat room with property/lease context and unread counter."""

    id: str
    property_id: str
    property_title: str | None = None
    property_area: str | None = None
    property_city: str | None = None
    jurisdiction: str | None = None
    lease_id: str | None = None
    lease_status: str | None = None
    landlord_id: str
    tenant_id: str
    counterparty: ChatParticipantSummary
    last_message_at: str | None = None
    last_message_preview: str | None = None
    last_message_type: ChatMessageType | None = None
    unread_count: int = 0
    created_at: str | None = None


class ChatMessageOut(BaseModel):
    """Single chat message with hydrated sender name and signed private attachment URL."""

    id: str
    room_id: str
    sender_id: str
    sender_name: str | None = None
    message_type: ChatMessageType = "text"
    content: str | None = None
    action_payload: dict[str, Any] | None = None
    attachment_path: str | None = None
    attachment_url: str | None = None
    attachment_tag: str | None = None
    is_read: bool = False
    created_at: str | None = None


class ChatMessagesResponse(BaseModel):
    """Paginated message history for a single tenancy chat room."""

    room_id: str
    messages: list[ChatMessageOut]
    total: int
    has_more: bool = False


class ChatSearchResponse(BaseModel):
    """Full-text search results within a tenancy chat room."""

    room_id: str
    query: str
    matches: list[ChatMessageOut]
    total: int


class EvidenceExportResponse(BaseModel):
    """Response returned after compiling a Chronological Tenancy Evidence PDF."""

    room_id: str
    lease_id: str | None = None
    vault_document_id: str | None = None
    storage_path: str
    signed_url: str | None = None
    filename: str
    compiled_at: str
    sections_included: list[str] = Field(default_factory=list)


class DisputeCreateRequest(BaseModel):
    """Escalate an unresolved tenancy issue to Admin Mediation."""

    lease_id: str | None = None
    room_id: str | None = None
    property_id: str | None = None
    against_user_id: str | None = None
    category: DisputeCategory
    description: str = Field(..., min_length=15, max_length=4000)
    attach_evidence_pdf: bool = True


class DisputeOut(BaseModel):
    """Escalated tenancy dispute record with signed Evidence PDF download URL."""

    id: str
    lease_id: str | None = None
    property_id: str | None = None
    property_title: str | None = None
    jurisdiction: str | None = None
    raised_by: str
    raised_by_name: str | None = None
    against_user_id: str
    against_user_name: str | None = None
    category: DisputeCategory
    description: str
    evidence_pdf_path: str | None = None
    evidence_pdf_url: str | None = None
    status: DisputeStatus = "open"
    assigned_admin_id: str | None = None
    assigned_admin_name: str | None = None
    resolution_notes: str | None = None
    resolved_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
