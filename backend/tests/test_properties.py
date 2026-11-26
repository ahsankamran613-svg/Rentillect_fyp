"""
Rentillect — Parameterized Property Hub & Jurisdiction Tests (Phase 2 / Milestone M2)

Verifies:
  1. Server-side Pakistani jurisdiction routing across all 6 legal regimes
     (confirming Cantt areas always auto-tag `cantonment`, ignoring client payloads).
  2. Automatic jurisdiction re-sync when `area_id` changes on PATCH.
  3. Public discovery filtering (`occupancy_preference`, `electricity_meter`,
     `min_rent`/`max_rent`, `jurisdiction`, `property_type`, `bedrooms`, `is_furnished`).
  4. Ownership checks and `occupied` property soft-delist blocks.
  5. Cloudinary photo metadata persistence, cover-photo promotion, and cloud cleanup.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TEST_JWT_SECRET = "rentillect-phase2-unit-test-secret-32b"


class FakeQuery:
    """In-memory PostgREST query builder supporting filters, ranges, sorting, and deletes."""

    def __init__(self, db: FakeSupabase, table_name: str) -> None:
        self._db = db
        self._table = table_name
        self._op = "select"
        self._predicates: list[Any] = []
        self._payload: dict[str, Any] | None = None
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None
        self._range: tuple[int, int] | None = None

    def select(self, *_args: Any, count: str | None = None, head: bool = False) -> FakeQuery:  # noqa: ARG002
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> FakeQuery:
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def upsert(self, payload: dict[str, Any], on_conflict: str | None = None) -> FakeQuery:  # noqa: ARG002
        self._op = "upsert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> FakeQuery:
        self._op = "update"
        self._payload = dict(payload)
        return self

    def delete(self) -> FakeQuery:
        self._op = "delete"
        return self

    def eq(self, col: str, val: Any) -> FakeQuery:
        self._predicates.append(lambda r: r.get(col) == val)
        return self

    def gte(self, col: str, val: Any) -> FakeQuery:
        self._predicates.append(lambda r: r.get(col) is not None and r.get(col) >= val)
        return self

    def lte(self, col: str, val: Any) -> FakeQuery:
        self._predicates.append(lambda r: r.get(col) is not None and r.get(col) <= val)
        return self

    def in_(self, col: str, vals: list[Any]) -> FakeQuery:
        allowed = set(vals)
        self._predicates.append(lambda r: r.get(col) in allowed)
        return self

    def order(self, col: str, desc: bool = False) -> FakeQuery:
        self._orders.append((col, desc))
        return self

    def limit(self, n: int) -> FakeQuery:
        self._limit = n
        return self

    def range(self, start: int, end: int) -> FakeQuery:
        self._range = (start, end)
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        return all(pred(row) for pred in self._predicates)

    def execute(self) -> SimpleNamespace:
        rows = self._db.tables.setdefault(self._table, [])
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            for col, desc in reversed(self._orders):
                matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
            total = len(matched)
            if self._range is not None:
                start, end = self._range
                matched = matched[start : end + 1]
            elif self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched, count=total)

        if self._op == "insert" and self._payload is not None:
            record = dict(self._payload)
            if self._table in ("properties", "property_images"):
                record.setdefault("id", str(uuid.uuid4()))
                record.setdefault("created_at", now_iso)
                if self._table == "properties":
                    record.setdefault("updated_at", now_iso)
            elif self._table == "profiles":
                record.setdefault("account_status", "active")
                record.setdefault("suspension_reason", None)
            rows.append(record)
            return SimpleNamespace(data=[dict(record)], count=1)

        if self._op == "update" and self._payload is not None:
            updated = []
            for row in rows:
                if self._matches(row):
                    row.update(self._payload)
                    if self._table == "properties":
                        row["updated_at"] = now_iso
                    updated.append(dict(row))
            return SimpleNamespace(data=updated, count=len(updated))

        if self._op == "delete":
            kept = []
            deleted = []
            for row in rows:
                if self._matches(row):
                    deleted.append(dict(row))
                else:
                    kept.append(row)
            self._db.tables[self._table] = kept
            return SimpleNamespace(data=deleted, count=len(deleted))

        return SimpleNamespace(data=[], count=0)


class FakeSupabase:
    """In-memory Supabase database pre-seeded with all 6 Pakistani jurisdictions."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [
                {
                    "id": "landlord-1",
                    "full_name": "Tariq Mahmood",
                    "phone": "+923001112233",
                    "account_status": "active",
                    "suspension_reason": None,
                },
                {
                    "id": "landlord-2",
                    "full_name": "Sadia Farooq",
                    "phone": "+923214445566",
                    "account_status": "active",
                    "suspension_reason": None,
                },
                {
                    "id": "tenant-1",
                    "full_name": "Hamza Ali",
                    "phone": "+923337778899",
                    "account_status": "active",
                    "suspension_reason": None,
                },
            ],
            "user_roles": [
                {"user_id": "landlord-1", "role": "landlord"},
                {"user_id": "landlord-2", "role": "landlord"},
                {"user_id": "tenant-1", "role": "tenant"},
            ],
            "cities": [
                {"id": 1, "name": "Islamabad", "province": "ICT", "center_lat": 33.6844, "center_lng": 73.0479},
                {"id": 2, "name": "Rawalpindi", "province": "Punjab", "center_lat": 33.5651, "center_lng": 73.0169},
                {"id": 3, "name": "Lahore", "province": "Punjab", "center_lat": 31.5204, "center_lng": 74.3587},
                {"id": 4, "name": "Karachi", "province": "Sindh", "center_lat": 24.8607, "center_lng": 67.0011},
                {"id": 5, "name": "Peshawar", "province": "KPK", "center_lat": 34.0151, "center_lng": 71.5249},
                {"id": 6, "name": "Quetta", "province": "Balochistan", "center_lat": 30.1798, "center_lng": 66.9750},
            ],
            "areas": [
                {"id": 101, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad", "center_lat": 33.6995, "center_lng": 72.9746},
                {"id": 201, "city_id": 2, "name": "Satellite Town", "jurisdiction": "punjab", "center_lat": 33.6362, "center_lng": 73.0695},
                {"id": 202, "city_id": 2, "name": "Rawalpindi Cantt", "jurisdiction": "cantonment", "center_lat": 33.5973, "center_lng": 73.0479},
                {"id": 301, "city_id": 3, "name": "Gulberg", "jurisdiction": "punjab", "center_lat": 31.5112, "center_lng": 74.3514},
                {"id": 302, "city_id": 3, "name": "Lahore Cantt", "jurisdiction": "cantonment", "center_lat": 31.5194, "center_lng": 74.3822},
                {"id": 401, "city_id": 4, "name": "PECHS", "jurisdiction": "sindh", "center_lat": 24.8719, "center_lng": 67.0592},
                {"id": 402, "city_id": 4, "name": "Clifton Cantt", "jurisdiction": "cantonment", "center_lat": 24.8138, "center_lng": 67.0300},
                {"id": 501, "city_id": 5, "name": "Hayatabad", "jurisdiction": "kpk", "center_lat": 33.9946, "center_lng": 71.4342},
                {"id": 601, "city_id": 6, "name": "Jinnah Town", "jurisdiction": "balochistan", "center_lat": 30.2078, "center_lng": 67.0155},
            ],
            "properties": [],
            "property_images": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _mint_jwt(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode({"sub": user_id, "exp": int(exp.timestamp())}, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeSupabase, list[str]]:
    """Wire FastAPI TestClient to FakeSupabase and capture Cloudinary destroy calls."""
    fake_db = FakeSupabase()
    destroyed_public_ids: list[str] = []
    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
        cloudinary_cloud_name="demo",
        cloudinary_api_key="test-key",
        cloudinary_api_secret="test-secret",
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.property_service.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.properties.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr(
        "app.services.property_service._destroy_cloudinary_asset",
        lambda public_id: destroyed_public_ids.append(public_id),
    )
    client = TestClient(create_app())
    return client, fake_db, destroyed_public_ids


# ---------------------------------------------------------------------------
# 1. Public Location Endpoints
# ---------------------------------------------------------------------------
def test_locations_cities_and_areas(env: tuple[TestClient, FakeSupabase, list[str]]) -> None:
    client, _, _ = env
    res_cities = client.get("/api/v1/locations/cities")
    assert res_cities.status_code == 200
    assert len(res_cities.json()) == 6

    res_areas = client.get("/api/v1/locations/cities/2/areas")
    assert res_areas.status_code == 200
    areas = {a["name"]: a["jurisdiction"] for a in res_areas.json()}
    assert areas["Satellite Town"] == "punjab"
    assert areas["Rawalpindi Cantt"] == "cantonment"

    assert client.get("/api/v1/locations/cities/999/areas").status_code == 404


# ---------------------------------------------------------------------------
# 2. All 6 Pakistani Jurisdictions Auto-Tagging (Server-Side Rule)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("city_id", "area_id", "spoofed_jurisdiction", "expected_jurisdiction", "property_type"),
    [
        (1, 101, "punjab", "islamabad", "apartment"),          # E-11 Islamabad -> islamabad
        (2, 201, "islamabad", "punjab", "upper_portion"),      # Satellite Town -> punjab
        (2, 202, "punjab", "cantonment", "upper_portion"),     # Rawalpindi Cantt -> cantonment
        (3, 302, "punjab", "cantonment", "full_house"),        # Lahore Cantt -> cantonment
        (4, 401, "cantonment", "sindh", "apartment"),          # PECHS Karachi -> sindh
        (4, 402, "sindh", "cantonment", "lower_portion"),      # Clifton Cantt -> cantonment
        (5, 501, "punjab", "kpk", "full_house"),               # Hayatabad Peshawar -> kpk
        (6, 601, "federal", "balochistan", "annex"),           # Jinnah Town Quetta -> balochistan
    ],
)
def test_server_side_jurisdiction_auto_tagging(
    env: tuple[TestClient, FakeSupabase, list[str]],
    city_id: int,
    area_id: int,
    spoofed_jurisdiction: str,
    expected_jurisdiction: str,
    property_type: str,
) -> None:
    """Confirm server derives jurisdiction from `areas.jurisdiction` and ignores client overrides."""
    client, _, _ = env
    token = _mint_jwt("landlord-1")
    res = client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": f"Spacious {property_type} in area {area_id}",
            "property_type": property_type,
            "city_id": city_id,
            "area_id": area_id,
            "jurisdiction": spoofed_jurisdiction,  # Must be ignored!
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 95000,
            "bedrooms": 3,
            "bathrooms": 3,
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["ups_solar", "parking"],
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["jurisdiction"] == expected_jurisdiction
    assert body["latitude"] is not None
    assert body["longitude"] is not None


def test_patch_property_resyncs_jurisdiction_on_area_change(
    env: tuple[TestClient, FakeSupabase, list[str]],
) -> None:
    """Moving a listing from Satellite Town (`punjab`) to Rawalpindi Cantt re-syncs `cantonment`."""
    client, _, _ = env
    token = _mint_jwt("landlord-1")
    created = client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "10 Marla Upper Portion Satellite Town",
            "property_type": "upper_portion",
            "city_id": 2,
            "area_id": 201,
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 85000,
        },
    ).json()
    assert created["jurisdiction"] == "punjab"

    updated = client.patch(
        f"/api/v1/properties/{created['id']}",
        headers={"Authorization": f"Bearer {token}"},
        json={"area_id": 202, "jurisdiction": "punjab"},
    )
    assert updated.status_code == 200
    assert updated.json()["jurisdiction"] == "cantonment"


def test_area_city_mismatch_rejected(env: tuple[TestClient, FakeSupabase, list[str]]) -> None:
    """Posting an Islamabad area under Rawalpindi city fails with 422."""
    client, _, _ = env
    token = _mint_jwt("landlord-1")
    res = client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Mismatched city and area listing",
            "property_type": "apartment",
            "city_id": 2,
            "area_id": 101,
            "area_size": 5,
            "area_unit": "marla",
            "rent_amount": 60000,
        },
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# 3. Parameterized Discovery Filters
# ---------------------------------------------------------------------------
def _seed_discovery_listings(fake_db: FakeSupabase) -> None:
    fake_db.tables["properties"].extend(
        [
            {
                "id": "p-cantt-family",
                "owner_id": "landlord-1",
                "title": "10 Marla Upper Portion Rawalpindi Cantt",
                "property_type": "upper_portion",
                "status": "active",
                "city_id": 2,
                "area_id": 202,
                "jurisdiction": "cantonment",
                "area_size": 10,
                "area_unit": "marla",
                "rent_amount": 115000,
                "security_deposit_months": 2,
                "advance_rent_months": 1,
                "society_maintenance_fee": 3500,
                "bedrooms": 3,
                "bathrooms": 3,
                "is_furnished": False,
                "occupancy_preference": "family_only",
                "electricity_meter": "separate",
                "gas_meter": "separate",
                "amenities": ["parking", "ups_solar"],
            },
            {
                "id": "p-e11-bachelors",
                "owner_id": "landlord-1",
                "title": "2 Bed Furnished Flat E-11",
                "property_type": "apartment",
                "status": "active",
                "city_id": 1,
                "area_id": 101,
                "jurisdiction": "islamabad",
                "area_size": 1200,
                "area_unit": "sq_ft",
                "rent_amount": 75000,
                "security_deposit_months": 2,
                "advance_rent_months": 1,
                "society_maintenance_fee": 6000,
                "bedrooms": 2,
                "bathrooms": 2,
                "is_furnished": True,
                "occupancy_preference": "bachelors_only",
                "electricity_meter": "shared",
                "gas_meter": "lpg_cylinder",
                "amenities": ["backup_generator"],
            },
            {
                "id": "p-draft-hidden",
                "owner_id": "landlord-1",
                "title": "Unpublished Draft House",
                "property_type": "full_house",
                "status": "draft",
                "city_id": 1,
                "area_id": 101,
                "jurisdiction": "islamabad",
                "area_size": 1,
                "area_unit": "kanal",
                "rent_amount": 250000,
                "security_deposit_months": 2,
                "advance_rent_months": 1,
                "society_maintenance_fee": 0,
                "bedrooms": 5,
                "bathrooms": 5,
                "is_furnished": False,
                "occupancy_preference": "family_only",
                "electricity_meter": "separate",
                "gas_meter": "separate",
                "amenities": [],
            },
        ]
    )


@pytest.mark.parametrize(
    ("query_params", "expected_ids"),
    [
        ({}, {"p-cantt-family", "p-e11-bachelors"}),  # excludes draft
        ({"jurisdiction": "cantonment"}, {"p-cantt-family"}),
        ({"city_id": 1, "area_id": 101}, {"p-e11-bachelors"}),
        ({"occupancy_preference": "family_only", "electricity_meter": "separate", "min_rent": 100000, "max_rent": 130000}, {"p-cantt-family"}),
        ({"is_furnished": "true", "property_type": "apartment"}, {"p-e11-bachelors"}),
        ({"bedrooms": 3}, {"p-cantt-family"}),
        ({"min_rent": 200000}, set()),
    ],
)
def test_public_property_filters(
    env: tuple[TestClient, FakeSupabase, list[str]],
    query_params: dict[str, Any],
    expected_ids: set[str],
) -> None:
    """Verify public GET /properties applies every Pakistani filter and hides non-active listings."""
    client, fake_db, _ = env
    _seed_discovery_listings(fake_db)

    res = client.get("/api/v1/properties", params=query_params)
    assert res.status_code == 200
    body = res.json()
    found_ids = {item["id"] for item in body["items"]}
    assert found_ids == expected_ids
    assert body["total"] == len(expected_ids)


# ---------------------------------------------------------------------------
# 4. Soft-Delist Rules, Occupied Block, & Ownership RBAC
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("initial_status", "caller_id", "expected_http", "expected_final_status"),
    [
        ("active", "landlord-1", 200, "delisted"),
        ("draft", "landlord-1", 200, "delisted"),
        ("occupied", "landlord-1", 409, "occupied"),  # Occupied properties cannot be delisted
        ("active", "landlord-2", 403, "active"),      # Non-owner blocked
        ("active", "tenant-1", 403, "active"),        # Tenant role blocked
    ],
)
def test_delete_property_rules(
    env: tuple[TestClient, FakeSupabase, list[str]],
    initial_status: str,
    caller_id: str,
    expected_http: int,
    expected_final_status: str,
) -> None:
    """Confirm soft-delisting works for active/draft owned properties and blocks occupied/non-owner."""
    client, fake_db, _ = env
    prop_id = f"prop-{initial_status}-{caller_id}"
    fake_db.tables["properties"].append(
        {
            "id": prop_id,
            "owner_id": "landlord-1",
            "title": "Test Listing For Delete Rules",
            "property_type": "upper_portion",
            "status": initial_status,
            "city_id": 2,
            "area_id": 202,
            "jurisdiction": "cantonment",
            "area_size": 7,
            "area_unit": "marla",
            "rent_amount": 90000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 0,
            "bedrooms": 3,
            "bathrooms": 3,
            "is_furnished": False,
            "occupancy_preference": "any",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": [],
        }
    )

    token = _mint_jwt(caller_id)
    res = client.delete(f"/api/v1/properties/{prop_id}", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == expected_http

    stored = next(p for p in fake_db.tables["properties"] if p["id"] == prop_id)
    assert stored["status"] == expected_final_status


# ---------------------------------------------------------------------------
# 5. Cloudinary Image Save, Cover Promotion, & Deletion
# ---------------------------------------------------------------------------
def test_property_images_lifecycle(env: tuple[TestClient, FakeSupabase, list[str]]) -> None:
    """First uploaded image defaults to cover; deleting cover destroys Cloudinary asset & promotes next."""
    client, fake_db, destroyed_ids = env
    token = _mint_jwt("landlord-1")
    created = client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "5 Marla Portion With Gallery",
            "property_type": "lower_portion",
            "city_id": 3,
            "area_id": 301,
            "area_size": 5,
            "area_unit": "marla",
            "rent_amount": 65000,
        },
    ).json()
    pid = created["id"]
    scoped_prefix = f"rentillect/properties/landlord-1/{pid}"

    img1 = client.post(
        f"/api/v1/properties/{pid}/images",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "cloudinary_url": f"https://res.cloudinary.com/demo/image/upload/v1/{scoped_prefix}/living_01.webp",
            "cloudinary_public_id": f"{scoped_prefix}/living_01",
        },
    )
    assert img1.status_code == 201
    assert img1.json()["is_cover"] is True

    img2 = client.post(
        f"/api/v1/properties/{pid}/images",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "cloudinary_url": f"https://res.cloudinary.com/demo/image/upload/v1/{scoped_prefix}/kitchen_02.webp",
            "cloudinary_public_id": f"{scoped_prefix}/kitchen_02",
        },
    )
    assert img2.status_code == 201
    assert img2.json()["is_cover"] is False

    # Delete first (cover) image -> triggers Cloudinary destroy & promotes img2 to cover
    del_res = client.delete(
        f"/api/v1/properties/{pid}/images/{img1.json()['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert del_res.status_code == 200
    assert destroyed_ids == [f"{scoped_prefix}/living_01"]

    detail = client.get(f"/api/v1/properties/{pid}").json()
    assert len(detail["images"]) == 1
    assert detail["images"][0]["id"] == img2.json()["id"]
    assert detail["images"][0]["is_cover"] is True
    assert detail["cover_image_url"] == f"https://res.cloudinary.com/demo/image/upload/v1/{scoped_prefix}/kitchen_02.webp"
    assert detail["owner"]["full_name"] == "Tariq Mahmood"
    assert len(fake_db.tables["property_images"]) == 1


# ---------------------------------------------------------------------------
# 6. Lightweight Clustered Map-Pins Endpoint (`GET /api/v1/properties/map-pins`)
# ---------------------------------------------------------------------------
def test_property_map_pins_returns_all_active_mappable_listings_and_filters(
    env: tuple[TestClient, FakeSupabase, list[str]],
) -> None:
    """`/properties/map-pins` returns lightweight coordinate payloads across pages and respects filters + bounds."""
    client, fake_db, _ = env
    base = {
        "owner_id": "landlord-1",
        "property_type": "apartment",
        "area_size": 10,
        "area_unit": "marla",
        "security_deposit_months": 2,
        "advance_rent_months": 1,
        "society_maintenance_fee": 0,
        "bedrooms": 3,
        "bathrooms": 2,
        "is_furnished": False,
        "occupancy_preference": "family_only",
        "electricity_meter": "separate",
        "gas_meter": "separate",
        "amenities": [],
    }
    fake_db.tables["properties"].extend(
        [
            {
                **base,
                "id": "pin-isb",
                "title": "Islamabad E-11 Flat",
                "status": "active",
                "city_id": 1,
                "area_id": 101,
                "jurisdiction": "islamabad",
                "latitude": 33.6995,
                "longitude": 72.9746,
                "rent_amount": 95000,
                "created_at": "2026-11-01T10:00:00Z",
            },
            {
                **base,
                "id": "pin-khi",
                "title": "Karachi Clifton Flat",
                "status": "active",
                "city_id": 4,
                "area_id": 402,
                "jurisdiction": "cantonment",
                "latitude": 24.8138,
                "longitude": 67.0300,
                "rent_amount": 160000,
                "created_at": "2026-11-02T10:00:00Z",
            },
            {
                **base,
                "id": "pin-no-coords",
                "title": "Missing Coordinates Listing",
                "status": "active",
                "city_id": 1,
                "area_id": 101,
                "jurisdiction": "islamabad",
                "latitude": None,
                "longitude": None,
                "rent_amount": 75000,
                "created_at": "2026-11-03T10:00:00Z",
            },
            {
                **base,
                "id": "pin-draft",
                "title": "Draft Listing Hidden",
                "status": "draft",
                "city_id": 1,
                "area_id": 101,
                "jurisdiction": "islamabad",
                "latitude": 33.7000,
                "longitude": 72.9800,
                "rent_amount": 85000,
                "created_at": "2026-11-04T10:00:00Z",
            },
        ]
    )

    # Unfiltered returns only active listings with valid coordinates and minimal keys
    all_res = client.get("/api/v1/properties/map-pins")
    assert all_res.status_code == 200
    pins = all_res.json()
    assert [p["id"] for p in pins] == ["pin-khi", "pin-isb"]
    assert set(pins[0].keys()) == {"id", "latitude", "longitude", "rent_amount"}

    # Respects search filters (jurisdiction + min_rent)
    cantt_res = client.get("/api/v1/properties/map-pins?jurisdiction=cantonment&min_rent=100000")
    assert cantt_res.status_code == 200
    assert [p["id"] for p in cantt_res.json()] == ["pin-khi"]

    # Respects optional viewport bounding box
    north_res = client.get("/api/v1/properties/map-pins?min_lat=30&max_lat=35&min_lng=70&max_lng=75")
    assert north_res.status_code == 200
    assert [p["id"] for p in north_res.json()] == ["pin-isb"]
