"""
Rentillect — Health Check Router (Phase 0 / Milestone M0)

Exposes `GET /api/v1/health` to verify FastAPI readiness, Supabase connectivity,
and presence of the 6 seeded Pakistani cities (`cities_count`).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.db import get_supabase_admin

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Structured health check response matching Milestone M0 gate."""

    status: Literal["ok", "degraded"]
    db: Literal["connected", "unconfigured", "error"]
    cities_count: int = 0
    detail: str | None = None


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Check API liveness and verify Supabase connectivity via the `cities` table."""
    client = get_supabase_admin()
    if client is None:
        return HealthResponse(
            status="degraded",
            db="unconfigured",
            cities_count=0,
            detail="Supabase credentials not configured in backend/.env",
        )

    try:
        # Count rows in `cities` without transferring full payloads
        response = client.table("cities").select("id", count="exact").execute()
        cities_count = response.count if response.count is not None else len(response.data or [])
        return HealthResponse(
            status="ok",
            db="connected",
            cities_count=cities_count,
        )
    except Exception as exc:  # pragma: no cover - defensive runtime boundary
        return HealthResponse(
            status="degraded",
            db="error",
            cities_count=0,
            detail=str(exc),
        )
