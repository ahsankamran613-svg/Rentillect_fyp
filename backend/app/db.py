"""
Rentillect — Supabase Database Client (Phase 0 / Core Infrastructure)

Provides a lazily initialized Supabase service-role client used by backend
services after verifying the caller's Supabase JWT and enforcing RBAC/ownership.
"""

from __future__ import annotations

from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings


@lru_cache(maxsize=1)
def get_supabase_admin() -> Client | None:
    """Return a cached Supabase service-role client, or None if unconfigured."""
    settings = get_settings()
    if not settings.has_supabase_credentials:
        return None
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
