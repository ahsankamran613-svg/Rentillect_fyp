"""
Rentillect — Performance & Latency Optimization Regression Tests

Verifies:
  1. Vercel backend region is pinned to Mumbai (`bom1`) in `backend/vercel.json`.
  2. Cold-start import of `app.main` loads zero heavy optional libraries
     (`cv2`, `numpy`, `google.genai`, `pymupdf`, `fitz`, `reportlab`, `cloudinary`, `rapidfuzz`).
  3. In-memory TTL caches serve repeated `cities`, `areas`, and user auth lookups
     without re-querying Supabase, and invalidate cleanly on profile/role/status writes.
  4. `hydrate_lease_detail` queries `compliance_checklists` only once and never
     re-queries `leases`.
  5. `GET /api/v1/landlord/pending-actions` aggregates pending applications, rent slips,
     and repair requests in a single lightweight endpoint with strict Landlord RBAC.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.lease_service import hydrate_lease_detail

TEST_JWT_SECRET = "rentillect-perf-unit-test-secret-32b"


class SpyQuery:
    def __init__(self, db: SpySupabase, table_name: str) -> None:
        self._db = db
        self._table = table_name
        self._op = "select"
        self._predicates: list[Any] = []
        self._payload: dict[str, Any] | None = None
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None

    def select(self, *_args: Any, **_kwargs: Any) -> SpyQuery:
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> SpyQuery:
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def upsert(self, payload: dict[str, Any], **_kwargs: Any) -> SpyQuery:
        self._op = "upsert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> SpyQuery:
        self._op = "update"
        self._payload = dict(payload)
        return self

    def eq(self, col: str, val: Any) -> SpyQuery:
        self._predicates.append(lambda r: r.get(col) == val)
        return self

    def in_(self, col: str, vals: list[Any]) -> SpyQuery:
        allowed = set(vals)
        self._predicates.append(lambda r: r.get(col) in allowed)
        return self

    def order(self, col: str, desc: bool = False) -> SpyQuery:
        self._orders.append((col, desc))
        return self

    def limit(self, n: int) -> SpyQuery:
        self._limit = n
        return self

    def execute(self) -> SimpleNamespace:
        self._db.query_log.append((self._table, self._op))
        rows = self._db.tables.setdefault(self._table, [])
        if self._op == "select":
            matched = [dict(r) for r in rows if all(p(r) for p in self._predicates)]
            for col, desc in reversed(self._orders):
                matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
            total = len(matched)
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched, count=total)
        if self._op == "update" and self._payload is not None:
            updated = []
            for r in rows:
                if all(p(r) for p in self._predicates):
                    r.update(self._payload)
                    updated.append(dict(r))
            return SimpleNamespace(data=updated, count=len(updated))
        if self._op == "upsert" and self._payload is not None:
            rows.append(dict(self._payload))
            return SimpleNamespace(data=[dict(self._payload)], count=1)
        return SimpleNamespace(data=[], count=0)


class SpyStorageBucket:
    def create_signed_urls(self, paths: list[str], ttl: int) -> list[dict[str, str]]:
        return [{"path": p, "signedURL": f"https://signed.test/{p}?ttl={ttl}"} for p in paths]

    def create_signed_url(self, path: str, ttl: int) -> dict[str, str]:
        return {"signedURL": f"https://signed.test/{path}?ttl={ttl}"}


class SpyStorage:
    def from_(self, _bucket: str) -> SpyStorageBucket:
        return SpyStorageBucket()


class SpySupabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.query_log: list[tuple[str, str]] = []
        self.storage = SpyStorage()

    def table(self, name: str) -> SpyQuery:
        return SpyQuery(self, name)


def _mint_token(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode(
        {"sub": user_id, "email": f"{user_id}@rentillect.pk", "exp": int(exp.timestamp())},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


def test_vercel_region_pinned_to_mumbai() -> None:
    vercel_json = Path(__file__).resolve().parents[1] / "vercel.json"
    config = json.loads(vercel_json.read_text(encoding="utf-8"))
    assert config.get("regions") == ["bom1"]


def test_app_main_lazy_imports_heavy_libraries() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    script = (
        "import json, sys; import app.main; "
        "heavy = ('cv2','numpy','google.genai','pymupdf','fitz','reportlab','cloudinary','rapidfuzz'); "
        "print(json.dumps([m for m in heavy if m in sys.modules]))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(backend_root),
        capture_output=True,
        text=True,
        check=True,
    )
    loaded = json.loads(proc.stdout.strip())
    assert loaded == []


def test_cities_areas_and_auth_ttl_cache_and_invalidation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy = SpySupabase()
    spy.tables["cities"] = [
        {"id": 1, "name": "Islamabad", "province": "ICT", "center_lat": 33.68, "center_lng": 73.04}
    ]
    spy.tables["areas"] = [
        {"id": 10, "city_id": 1, "name": "F-10", "jurisdiction": "islamabad", "center_lat": 33.69, "center_lng": 73.01}
    ]
    spy.tables["profiles"] = [
        {"id": "u-cache", "full_name": "Tariq Mahmood", "account_status": "active"}
    ]
    spy.tables["user_roles"] = [{"user_id": "u-cache", "role": "landlord"}]

    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: spy)
    monkeypatch.setattr("app.routers.properties.get_supabase_admin", lambda: spy)
    monkeypatch.setattr("app.routers.profiles.get_supabase_admin", lambda: spy)

    client = TestClient(create_app())

    # 1. Cities & Areas served from TTL cache on second call
    assert client.get("/api/v1/locations/cities").status_code == 200
    assert client.get("/api/v1/locations/cities/1/areas").status_code == 200
    first_city_queries = sum(1 for t, _ in spy.query_log if t == "cities")
    first_area_queries = sum(1 for t, _ in spy.query_log if t == "areas")

    assert client.get("/api/v1/locations/cities").status_code == 200
    assert client.get("/api/v1/locations/cities/1/areas").status_code == 200
    assert sum(1 for t, _ in spy.query_log if t == "cities") == first_city_queries
    assert sum(1 for t, _ in spy.query_log if t == "areas") == first_area_queries

    # 2. User auth context cached across requests, then invalidated on profile PATCH
    headers = {"Authorization": f"Bearer {_mint_token('u-cache')}"}
    assert client.get("/api/v1/profiles/me", headers=headers).status_code == 200
    profile_reads_after_first = sum(
        1 for t, op in spy.query_log if t == "profiles" and op == "select"
    )
    assert client.get("/api/v1/profiles/me", headers=headers).status_code == 200
    assert (
        sum(1 for t, op in spy.query_log if t == "profiles" and op == "select")
        == profile_reads_after_first
    )

    patch_res = client.patch(
        "/api/v1/profiles/me",
        json={"full_name": "Tariq Mahmood Updated"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    me_after_patch = client.get("/api/v1/profiles/me", headers=headers)
    assert me_after_patch.status_code == 200
    assert me_after_patch.json()["profile"]["full_name"] == "Tariq Mahmood Updated"


def test_hydrate_lease_detail_eliminates_duplicate_queries() -> None:
    spy = SpySupabase()
    spy.tables["cities"] = [{"id": 1, "name": "Lahore", "province": "Punjab", "center_lat": 31.5, "center_lng": 74.3}]
    spy.tables["areas"] = [{"id": 2, "city_id": 1, "name": "DHA Phase 5", "jurisdiction": "punjab"}]
    spy.tables["properties"] = [
        {
            "id": "prop-1",
            "title": "10 Marla Portion",
            "property_type": "upper_portion",
            "status": "active",
            "city_id": 1,
            "area_id": 2,
            "jurisdiction": "punjab",
        }
    ]
    spy.tables["property_images"] = []
    spy.tables["profiles"] = [
        {"id": "landlord-1", "full_name": "Bilal Ahmad"},
        {"id": "tenant-1", "full_name": "Ayesha Khan"},
    ]
    spy.tables["compliance_checklists"] = [
        {
            "id": "step-1",
            "lease_id": "lease-1",
            "step_key": "estamp_challan_32a",
            "title": "Purchase E-Stamp",
            "is_completed": True,
            "is_mandatory": True,
        }
    ]
    spy.tables["rent_payments"] = [{"id": "pay-1", "lease_id": "lease-1"}]
    spy.tables["vault_documents"] = []
    spy.tables["chat_rooms"] = [{"id": "room-1", "lease_id": "lease-1"}]

    lease_row = {
        "id": "lease-1",
        "property_id": "prop-1",
        "landlord_id": "landlord-1",
        "tenant_id": "tenant-1",
        "jurisdiction": "punjab",
        "status": "active",
        "start_date": "2026-01-01",
        "end_date": "2026-12-01",
        "monthly_rent": 85000,
        "security_deposit": 170000,
        "draft_pdf_path": "lease-1/draft.pdf",
        "signed_pdf_path": "lease-1/signed.pdf",
    }

    detail = hydrate_lease_detail(spy, lease_row, caller_id="landlord-1")  # type: ignore[arg-type]
    assert detail.compliance_total == 1
    assert detail.compliance_completed == 1
    assert detail.payments_count == 1
    assert detail.draft_pdf_url is not None
    assert detail.signed_pdf_url is not None

    # Zero redundant `leases` queries and strictly ONE `compliance_checklists` query
    assert sum(1 for t, _ in spy.query_log if t == "leases") == 0
    assert sum(1 for t, _ in spy.query_log if t == "compliance_checklists") == 1
    assert sum(1 for t, _ in spy.query_log if t == "profiles") == 1


def test_landlord_pending_actions_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = SpySupabase()
    spy.tables["profiles"] = [
        {"id": "landlord-1", "full_name": "Kamran Malik", "account_status": "active"},
        {"id": "tenant-1", "full_name": "Zainab Ali", "account_status": "active"},
        {"id": "tenant-2", "full_name": "Hamza Raza", "account_status": "active"},
    ]
    spy.tables["user_roles"] = [
        {"user_id": "landlord-1", "role": "landlord"},
        {"user_id": "tenant-1", "role": "tenant"},
    ]
    spy.tables["properties"] = [
        {"id": "prop-1", "owner_id": "landlord-1", "title": "F-10 Upper Portion"}
    ]
    spy.tables["applications"] = [
        {
            "id": "app-1",
            "property_id": "prop-1",
            "applicant_id": "tenant-2",
            "status": "submitted",
            "match_score": 88,
            "created_at": "2026-02-01T10:00:00Z",
        }
    ]
    spy.tables["tenant_verifications"] = [
        {"id": "v-1", "application_id": "app-1"},
        {"id": "v-2", "application_id": "app-1"},
    ]
    spy.tables["leases"] = [
        {
            "id": "lease-1",
            "property_id": "prop-1",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-1",
            "status": "active",
            "created_at": "2026-01-01T10:00:00Z",
        }
    ]
    spy.tables["rent_payments"] = [
        {
            "id": "pay-1",
            "lease_id": "lease-1",
            "amount": 95000,
            "period_month": 3,
            "period_year": 2026,
            "status": "pending_verification",
        }
    ]
    spy.tables["maintenance_tickets"] = [
        {
            "id": "tick-1",
            "lease_id": "lease-1",
            "description": "Bathroom ceiling pipe leaking into lounge",
            "status": "awaiting_approval",
        }
    ]

    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: spy)
    monkeypatch.setattr("app.routers.applications.get_supabase_admin", lambda: spy)

    client = TestClient(create_app())

    # Tenant cannot call landlord pending-actions endpoint
    tenant_res = client.get(
        "/api/v1/landlord/pending-actions",
        headers={"Authorization": f"Bearer {_mint_token('tenant-1')}"},
    )
    assert tenant_res.status_code == 403

    # Landlord gets all 3 pending kinds in a single lightweight request
    res = client.get(
        "/api/v1/landlord/pending-actions",
        headers={"Authorization": f"Bearer {_mint_token('landlord-1')}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3
    kinds = [item["kind"] for item in body["items"]]
    assert kinds == ["application", "payment", "repair"]
    assert "2 documents uploaded" in body["items"][0]["subtitle"]
    assert "PKR 95,000" in body["items"][1]["title"]
    assert body["items"][2]["href"] == "/landlord/leases/lease-1?tab=maintenance"
