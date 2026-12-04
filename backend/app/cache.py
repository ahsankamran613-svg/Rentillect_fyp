"""
Rentillect — In-Memory TTL Caching & Parallel Query Execution Utilities

Provides:
  1. Thread-safe in-memory TTL cache scoped per Supabase client instance so
     production reuses cached master data (`cities`, `areas`) and short-lived
     user auth contexts (`profiles` + `user_roles`), while unit tests using
     fresh `FakeSupabase` stubs stay completely isolated.
  2. Bounded `ThreadPoolExecutor` helper (`run_parallel`) to collapse sequential
     PostgREST / Storage HTTP round-trips into a single network RTT.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
import threading
import time
from typing import Any, TypeVar
import weakref

from supabase import Client

T = TypeVar("T")

CITIES_TTL_SECONDS: float = 900.0  # 15 minutes — seeded master data
AREAS_TTL_SECONDS: float = 900.0  # 15 minutes — seeded master data
USER_AUTH_TTL_SECONDS: float = 30.0  # 30 seconds — invalidated immediately on writes

# Shared bounded worker pool for concurrent Supabase HTTP requests
_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="rentillect-io")


def run_parallel(*tasks: Callable[[], Any]) -> list[Any]:
    """Execute independent I/O callables concurrently and return results in order.

    Runs synchronously with zero thread-pool overhead for 0 or 1 task.
    Propagates the first exception raised by any task.
    """
    if not tasks:
        return []
    if len(tasks) == 1:
        return [tasks[0]()]

    futures = [_EXECUTOR.submit(fn) for fn in tasks]
    return [fut.result() for fut in futures]


class _ScopedTTLCache:
    """Thread-safe TTL cache partitioned by Supabase client object identity."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        # Maps client_scope_id -> (weakref_or_None, {key: (expires_at, value)})
        self._stores: dict[int, tuple[weakref.ref[Any] | None, dict[str, tuple[float, Any]]]] = {}

    def _get_bucket(self, sb: Any) -> dict[str, tuple[float, Any]]:
        scope_id = id(sb)
        existing = self._stores.get(scope_id)
        if existing is not None:
            ref, bucket = existing
            # Ensure id(sb) has not been recycled for a different object after GC
            if ref is None or ref() is sb:
                return bucket
            self._stores.pop(scope_id, None)

        bucket = {}

        def _cleanup(_ref: Any, sid: int = scope_id) -> None:
            with self._lock:
                self._stores.pop(sid, None)

        try:
            ref: weakref.ref[Any] | None = weakref.ref(sb, _cleanup)
        except TypeError:
            ref = None

        self._stores[scope_id] = (ref, bucket)
        return bucket

    def get(self, sb: Any, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            bucket = self._get_bucket(sb)
            entry = bucket.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                bucket.pop(key, None)
                return None
            return value

    def set(self, sb: Any, key: str, value: Any, ttl_seconds: float) -> None:
        expires_at = time.monotonic() + max(0.0, ttl_seconds)
        with self._lock:
            bucket = self._get_bucket(sb)
            bucket[key] = (expires_at, value)

    def invalidate(self, sb: Any, key: str) -> None:
        with self._lock:
            scope_id = id(sb)
            existing = self._stores.get(scope_id)
            if existing is not None:
                existing[1].pop(key, None)

    def clear_scope(self, sb: Any) -> None:
        with self._lock:
            self._stores.pop(id(sb), None)

    def clear_all(self) -> None:
        with self._lock:
            self._stores.clear()


_CACHE = _ScopedTTLCache()


# ---------------------------------------------------------------------------
# Master Data Caches: Pakistani Cities & Areas (15-min TTL)
# ---------------------------------------------------------------------------
def get_cached_cities(sb: Client) -> list[dict[str, Any]]:
    """Return all cities ordered by name, served from a 15-minute TTL cache."""
    cached = _CACHE.get(sb, "cities:all")
    if cached is not None:
        return cached

    rows = (sb.table("cities").select("*").order("name").execute()).data or []
    # Only cache non-empty results so tests that seed tables lazily aren't stuck with []
    if rows:
        _CACHE.set(sb, "cities:all", rows, CITIES_TTL_SECONDS)
    return rows


def get_cached_cities_map(sb: Client) -> dict[int, dict[str, Any]]:
    """Return `{city_id: city_row}` backed by the cities TTL cache."""
    return {int(c["id"]): c for c in get_cached_cities(sb) if c.get("id") is not None}


def get_cached_city_names(sb: Client, needed_ids: set[int] | list[int] | None = None) -> dict[int, str]:
    """Return `{city_id: city_name}` from cache, falling back to DB for any uncached IDs."""
    cities = get_cached_cities(sb)
    name_map = {int(c["id"]): str(c["name"]) for c in cities if c.get("id") is not None}
    if needed_ids:
        missing = [int(cid) for cid in needed_ids if int(cid) not in name_map]
        if missing:
            rows = (sb.table("cities").select("id,name").in_("id", missing).execute()).data or []
            for c in rows:
                name_map[int(c["id"])] = str(c["name"])
    return name_map


def get_cached_areas(sb: Client) -> list[dict[str, Any]]:
    """Return all areas ordered by name, served from a 15-minute TTL cache."""
    cached = _CACHE.get(sb, "areas:all")
    if cached is not None:
        return cached

    rows = (sb.table("areas").select("*").order("name").execute()).data or []
    if rows:
        _CACHE.set(sb, "areas:all", rows, AREAS_TTL_SECONDS)
    return rows


def get_cached_areas_by_city(sb: Client, city_id: int) -> list[dict[str, Any]]:
    """Return all areas belonging to `city_id`, served from the 15-minute areas TTL cache."""
    all_areas = get_cached_areas(sb)
    return [a for a in all_areas if a.get("city_id") is not None and int(a["city_id"]) == int(city_id)]


def get_cached_area_by_id(sb: Client, area_id: int) -> dict[str, Any] | None:
    """Return a single area row by ID from cache, with DB fallback on miss."""
    for area in get_cached_areas(sb):
        if area.get("id") is not None and int(area["id"]) == int(area_id):
            return area
    rows = (sb.table("areas").select("*").eq("id", area_id).limit(1).execute()).data or []
    return rows[0] if rows else None


def get_cached_area_names(sb: Client, needed_ids: set[int] | list[int] | None = None) -> dict[int, str]:
    """Return `{area_id: area_name}` from cache, falling back to DB for any uncached IDs."""
    areas = get_cached_areas(sb)
    name_map = {int(a["id"]): str(a["name"]) for a in areas if a.get("id") is not None}
    if needed_ids:
        missing = [int(aid) for aid in needed_ids if int(aid) not in name_map]
        if missing:
            rows = (sb.table("areas").select("id,name").in_("id", missing).execute()).data or []
            for a in rows:
                name_map[int(a["id"])] = str(a["name"])
    return name_map


# ---------------------------------------------------------------------------
# Short-Lived User Auth Context Cache (30-sec TTL, invalidated on writes)
# ---------------------------------------------------------------------------
def get_cached_user_auth(sb: Client, user_id: str) -> tuple[Any, list[Any]] | None:
    """Return cached `(ProfileOut, list[UserRole])` for `user_id`, or None on miss."""
    cached = _CACHE.get(sb, f"auth:{user_id}")
    if cached is None:
        return None
    profile, roles = cached
    return profile, list(roles)


def set_cached_user_auth(
    sb: Client,
    user_id: str,
    profile: Any,
    roles: list[Any],
    ttl_seconds: float = USER_AUTH_TTL_SECONDS,
) -> None:
    """Store `(ProfileOut, roles)` in the short-lived auth TTL cache."""
    _CACHE.set(sb, f"auth:{user_id}", (profile, list(roles)), ttl_seconds)


def invalidate_user_auth_cache(sb: Client, user_id: str) -> None:
    """Evict a user's cached auth context after profile, role, or status updates."""
    _CACHE.invalidate(sb, f"auth:{user_id}")


def clear_all_caches() -> None:
    """Clear all in-memory TTL caches (primarily for testing)."""
    _CACHE.clear_all()
