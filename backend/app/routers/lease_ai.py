"""
Rentillect — Smart Lease AI API Router (Phase 5C / Module 6)

Exposes the 5 authenticated Smart Lease AI endpoints + Q&A history endpoint:
  - POST /api/v1/leases/{lease_id}/ai/ingest
  - GET  /api/v1/leases/{lease_id}/ai/summary
  - POST /api/v1/leases/{lease_id}/ai/search-clauses
  - GET  /api/v1/leases/{lease_id}/ai/qa
  - POST /api/v1/leases/{lease_id}/ai/qa
  - POST /api/v1/leases/{lease_id}/ai/audit
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db import get_supabase_admin
from app.dependencies import AuthenticatedUser, get_current_user
from app.models.lease_ai import (
    ClauseSearchRequest,
    ClauseSearchResponse,
    LeaseAuditResponse,
    LeaseIngestResponse,
    LeaseQAMessageOut,
    LeaseQARequest,
    LeaseQAResponse,
    LeaseSummaryResponse,
)
from app.services import lease_analyzer

router = APIRouter(prefix="/leases", tags=["Smart Lease AI"])


@router.post("/{lease_id}/ai/ingest", response_model=LeaseIngestResponse)
def ingest_lease_endpoint(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseIngestResponse:
    """Extract, OCR (if scanned), scrub PII, and embed all clauses of a lease PDF."""
    return lease_analyzer.ingest_lease_document(
        lease_id=lease_id,
        user_id=current_user.id,
        user_roles=current_user.roles,
    )


@router.get("/{lease_id}/ai/summary", response_model=LeaseSummaryResponse)
def lease_summary_endpoint(
    lease_id: str,
    refresh: bool = Query(default=False, description="Force regenerate instead of reading cache."),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseSummaryResponse:
    """Return the cached or freshly generated 3-Pillar Pakistani Rule Brief."""
    return lease_analyzer.get_three_pillar_summary(
        lease_id=lease_id,
        user_id=current_user.id,
        user_roles=current_user.roles,
        force_refresh=refresh,
    )


@router.post("/{lease_id}/ai/search-clauses", response_model=ClauseSearchResponse)
def search_clauses_endpoint(
    lease_id: str,
    payload: ClauseSearchRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ClauseSearchResponse:
    """Semantic Clause Highlighter powered by Modal `/embed` + pgvector RPC."""
    return lease_analyzer.search_lease_clauses(
        lease_id=lease_id,
        user_id=current_user.id,
        user_roles=current_user.roles,
        query=payload.query,
        top_k=payload.top_k,
    )


@router.get("/{lease_id}/ai/qa", response_model=list[LeaseQAMessageOut])
def list_qa_history_endpoint(
    lease_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[LeaseQAMessageOut]:
    """Fetch persisted bilingual Lease Q&A message history for the authorized party."""
    lease_analyzer._load_authorized_lease(lease_id, current_user.id, current_user.roles)
    sb = get_supabase_admin()
    resp = (
        sb.table("lease_qa_messages")
        .select("*")
        .eq("lease_id", lease_id)
        .order("created_at")
        .execute()
    )
    return [LeaseQAMessageOut.model_validate(row) for row in (resp.data or [])]


@router.post("/{lease_id}/ai/qa", response_model=LeaseQAResponse)
def ask_lease_question_endpoint(
    lease_id: str,
    payload: LeaseQARequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseQAResponse:
    """Answer an English or Roman Urdu question grounded in lease clauses + Top-3 statutes."""
    return lease_analyzer.answer_lease_question(
        lease_id=lease_id,
        user_id=current_user.id,
        user_roles=current_user.roles,
        question=payload.question,
    )


@router.post("/{lease_id}/ai/audit", response_model=LeaseAuditResponse)
def audit_lease_endpoint(
    lease_id: str,
    refresh: bool = Query(default=False, description="Force re-run audit instead of returning cache."),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> LeaseAuditResponse:
    """Run jurisdiction-filtered statutory compliance audit over anonymized lease clauses."""
    return lease_analyzer.run_compliance_audit(
        lease_id=lease_id,
        user_id=current_user.id,
        user_roles=current_user.roles,
        force_refresh=refresh,
    )
