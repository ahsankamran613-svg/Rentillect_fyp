"""
Rentillect — Tests for Migration 004 Features:
  1. Semi-Furnished (`furnishing_status` synced with `is_furnished`)
  2. Government Hiring Properties (Option 3: listing, filter, application ceiling,
     screening adjustment, `govt_treasury_direct` payment method, AGPR compliance step)
  3. Smart Screening Option A (Hard Gender/Occupancy Mismatch penalty + <=45 cap
     + explicit landlord confirmation guard)
  4. Property Views Counter & Society/Area Popularity (`area_total_views`)
  5. Public Property Reviews (open to any logged-in non-owner + verified badge)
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
from app.models.payment import PaymentMethod
from app.services.application_service import (
    HARD_MISMATCH_SCORE_CAP,
    calculate_advisory_fit_score,
)
from app.services.compliance_service import build_compliance_steps
from app.services.pdf_generator import PAYMENT_METHOD_LABELS

TEST_JWT_SECRET = "rentillect-new-features-test-secret-32b"

_TWO_GUARANTORS = [
    {
        "name": "Usman Tariq",
        "cnic": "61101-2222222-3",
        "phone": "+923001234567",
        "relation": "Brother",
    },
    {
        "name": "Bilal Ahmed",
        "cnic": "37405-3333333-5",
        "phone": "03217654321",
        "relation": "Colleague",
    },
]


class FakeQuery:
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
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched, count=total)

        if self._op == "insert" and self._payload is not None:
            record = dict(self._payload)
            record.setdefault("id", str(uuid.uuid4()))
            record.setdefault("created_at", now_iso)
            record.setdefault("updated_at", now_iso)
            rows.append(record)
            return SimpleNamespace(data=[dict(record)], count=1)

        if self._op == "update" and self._payload is not None:
            updated = []
            for row in rows:
                if self._matches(row):
                    row.update(self._payload)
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
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [
                {
                    "id": "landlord-1",
                    "full_name": "Tariq Mahmood",
                    "phone": "+923001112233",
                    "account_status": "active",
                },
                {
                    "id": "tenant-1",
                    "full_name": "Muhammad Hamza Ali",
                    "phone": "+923337778899",
                    "account_status": "active",
                },
                {
                    "id": "tenant-2",
                    "full_name": "Ayesha Siddiqui",
                    "phone": "+923215556677",
                    "account_status": "active",
                },
            ],
            "user_roles": [
                {"user_id": "landlord-1", "role": "landlord"},
                {"user_id": "tenant-1", "role": "tenant"},
                {"user_id": "tenant-2", "role": "tenant"},
            ],
            "cities": [
                {"id": 1, "name": "Islamabad", "province": "ICT", "center_lat": 33.6844, "center_lng": 73.0479},
            ],
            "areas": [
                {"id": 101, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad", "center_lat": 33.699, "center_lng": 72.974},
            ],
            "properties": [
                {
                    "id": "prop-female-1",
                    "owner_id": "landlord-1",
                    "title": "Female-Only Annex in E-11",
                    "description": "Quiet annex for female professionals or students.",
                    "property_type": "annex",
                    "status": "active",
                    "city_id": 1,
                    "area_id": 101,
                    "jurisdiction": "islamabad",
                    "area_size": 5,
                    "area_unit": "marla",
                    "rent_amount": 55000,
                    "security_deposit_months": 2,
                    "advance_rent_months": 1,
                    "society_maintenance_fee": 0,
                    "bedrooms": 2,
                    "bathrooms": 2,
                    "is_furnished": False,
                    "furnishing_status": "semi_furnished",
                    "govt_hiring_mode": "accepted",
                    "govt_hiring_bps_min": 14,
                    "govt_hiring_bps_max": 19,
                    "occupancy_preference": "female_only",
                    "electricity_meter": "separate",
                    "gas_meter": "separate",
                    "amenities": [],
                    "view_count": 10,
                },
                {
                    "id": "prop-peer-2",
                    "owner_id": "landlord-1",
                    "title": "10 Marla Family House E-11",
                    "property_type": "full_house",
                    "status": "active",
                    "city_id": 1,
                    "area_id": 101,
                    "jurisdiction": "islamabad",
                    "area_size": 10,
                    "area_unit": "marla",
                    "rent_amount": 120000,
                    "security_deposit_months": 2,
                    "advance_rent_months": 1,
                    "society_maintenance_fee": 0,
                    "bedrooms": 4,
                    "bathrooms": 4,
                    "is_furnished": False,
                    "furnishing_status": "unfurnished",
                    "govt_hiring_mode": "not_eligible",
                    "occupancy_preference": "family_only",
                    "electricity_meter": "separate",
                    "gas_meter": "separate",
                    "amenities": [],
                    "view_count": 25,
                },
            ],
            "property_images": [],
            "property_reviews": [],
            "applications": [],
            "tenant_verifications": [],
            "leases": [],
            "chat_rooms": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)

    @property
    def storage(self) -> Any:
        class _Bucket:
            def upload(self, **_kwargs: Any) -> dict[str, Any]:
                return {"Key": "ok"}

            def create_signed_url(self, path: str, _ttl: int) -> dict[str, str]:
                return {"signedURL": f"https://signed.local/{path}"}

            def create_signed_urls(self, paths: list[str], _ttl: int) -> list[dict[str, str]]:
                return [{"path": p, "signedURL": f"https://signed.local/{p}"} for p in paths]

        class _Storage:
            def from_(self, _bucket: str) -> _Bucket:
                return _Bucket()

        return _Storage()


def _mint_jwt(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode({"sub": user_id, "exp": int(exp.timestamp())}, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeSupabase]:
    fake_db = FakeSupabase()
    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.properties.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.applications.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.leases.get_supabase_admin", lambda: fake_db)
    app = create_app()
    return TestClient(app), fake_db


# ---------------------------------------------------------------------------
# 1. Smart Screening Option A (Hard Mismatch Penalty + <=45 Cap + Confirmation)
# ---------------------------------------------------------------------------
def test_smart_screening_option_a_hard_mismatch_and_cap() -> None:
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=55000,
        monthly_income=300000,
        occupancy_preference="female_only",
        occupancy_type="bachelors",
        applicant_gender="male",
        income_source="salaried",
        employer_or_institution="Systems Ltd",
        guarantors=_TWO_GUARANTORS,
        verifications=[
            {"document_type": "cnic_front", "status": "verified", "is_cnic_expired": False},
            {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
        ],
    )
    assert breakdown.occupancy_fit == 0
    assert breakdown.hard_mismatch is True
    assert breakdown.score_cap_applied == HARD_MISMATCH_SCORE_CAP
    assert score <= 45
    assert breakdown.match_tier == "Review Recommended"
    assert breakdown.mismatch_reason and "Female Only" in breakdown.mismatch_reason


def test_smart_screening_female_applicant_on_female_only_listing_no_penalty() -> None:
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=55000,
        monthly_income=200000,
        occupancy_preference="female_only",
        occupancy_type="bachelors",
        applicant_gender="female",
        income_source="salaried",
        employer_or_institution="Federal Directorate of Education",
        guarantors=_TWO_GUARANTORS,
    )
    assert breakdown.occupancy_fit == 20
    assert breakdown.hard_mismatch is False
    assert breakdown.score_cap_applied is None
    assert score == 87


def test_landlord_accept_requires_explicit_confirmation_on_hard_mismatch(
    env: tuple[TestClient, FakeSupabase],
) -> None:
    client, _ = env
    tenant_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-1')}"}
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}

    create_res = client.post(
        "/api/v1/applications",
        headers=tenant_headers,
        json={
            "property_id": "prop-female-1",
            "occupancy_type": "bachelors",
            "applicant_gender": "male",
            "household_size": 1,
            "income_source": "salaried",
            "employer_or_institution": "Tech Corp",
            "monthly_income": 250000,
            "move_in_date": "2026-12-01",
            "intended_months": 11,
            "guarantors": _TWO_GUARANTORS,
        },
    )
    assert create_res.status_code == 201, create_res.text
    app_data = create_res.json()
    assert app_data["match_score"] <= 45
    assert app_data["score_breakdown"]["hard_mismatch"] is True

    # Accepting without explicit confirmation -> 409
    blocked = client.patch(
        f"/api/v1/applications/{app_data['id']}/status",
        headers=landlord_headers,
        json={"status": "accepted"},
    )
    assert blocked.status_code == 409

    # Accepting WITH confirm_mismatch=True -> 200
    confirmed = client.patch(
        f"/api/v1/applications/{app_data['id']}/status",
        headers=landlord_headers,
        json={"status": "accepted", "confirm_mismatch": True, "review_notes": "Confirmed directly."},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "accepted"


# ---------------------------------------------------------------------------
# 2. Government Hiring Properties (Option 3) & Semi-Furnished
# ---------------------------------------------------------------------------
def test_govt_hiring_screening_ceiling_and_compliance_and_payment_method() -> None:
    # Teacher with BPS-17 govt hiring ceiling covering 100% of rent gets 35/35 affordability
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=55000,
        monthly_income=95000,  # Normally 58% ratio (18 pts), but govt ceiling covers full rent!
        occupancy_preference="any",
        occupancy_type="family",
        income_source="salaried",
        employer_or_institution="Federal Directorate of Education",
        guarantors=_TWO_GUARANTORS,
        is_govt_hiring=True,
        govt_bps_grade=17,
        govt_entitlement_ceiling=60000,
        govt_hiring_mode="accepted",
        govt_hiring_bps_min=14,
        govt_hiring_bps_max=19,
    )
    assert breakdown.affordability == 35
    assert breakdown.affordability_ratio == 0.0
    assert score == 87

    # Compliance checklist includes AGPR step iff is_govt_hiring=True
    normal_steps = [s.step_key for s in build_compliance_steps("islamabad", 11, is_govt_hiring=False)]
    govt_steps = [s.step_key for s in build_compliance_steps("islamabad", 11, is_govt_hiring=True)]
    assert "govt_hiring_agpr_submission" not in normal_steps
    assert "govt_hiring_agpr_submission" in govt_steps

    # Payment method includes govt_treasury_direct
    assert "govt_treasury_direct" in PaymentMethod.__args__
    assert "govt_treasury_direct" in PAYMENT_METHOD_LABELS


def test_semi_furnished_and_govt_hiring_filters(env: tuple[TestClient, FakeSupabase]) -> None:
    client, _ = env
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}

    # Filter by furnishing_status=semi_furnished
    semi_res = client.get("/api/v1/properties?furnishing_status=semi_furnished")
    assert semi_res.status_code == 200
    assert [p["id"] for p in semi_res.json()["items"]] == ["prop-female-1"]

    # Filter by govt_hiring_eligible=true
    govt_res = client.get("/api/v1/properties?govt_hiring_eligible=true")
    assert govt_res.status_code == 200
    assert [p["id"] for p in govt_res.json()["items"]] == ["prop-female-1"]

    # Create a semi-furnished govt_hiring=only property
    created = client.post(
        "/api/v1/properties",
        headers=landlord_headers,
        json={
            "title": "Govt Hiring Semi-Furnished Portion E-11",
            "property_type": "upper_portion",
            "city_id": 1,
            "area_id": 101,
            "area_size": 7,
            "area_unit": "marla",
            "rent_amount": 65000,
            "furnishing_status": "semi_furnished",
            "govt_hiring_mode": "only",
            "govt_hiring_bps_min": 16,
            "govt_hiring_bps_max": 20,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["furnishing_status"] == "semi_furnished"
    assert body["is_furnished"] is False
    assert body["govt_hiring_mode"] == "only"


# ---------------------------------------------------------------------------
# 3. Property Views Counter & Society Popularity
# ---------------------------------------------------------------------------
def test_property_views_counter_and_area_popularity(env: tuple[TestClient, FakeSupabase]) -> None:
    client, _ = env
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}
    tenant_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-1')}"}

    # Anonymous view increments 10 -> 11
    res1 = client.post("/api/v1/properties/prop-female-1/view")
    assert res1.status_code == 200
    assert res1.json()["view_count"] == 11

    # Owner self-view does NOT increment
    res_owner = client.post("/api/v1/properties/prop-female-1/view", headers=landlord_headers)
    assert res_owner.status_code == 200
    assert res_owner.json()["view_count"] == 11

    # Non-owner logged-in view increments 11 -> 12
    res_tenant = client.post("/api/v1/properties/prop-female-1/view", headers=tenant_headers)
    assert res_tenant.status_code == 200
    assert res_tenant.json()["view_count"] == 12

    # Detail endpoint exposes area_total_views (12 + 25 = 37)
    detail = client.get("/api/v1/properties/prop-female-1")
    assert detail.status_code == 200
    assert detail.json()["view_count"] == 12
    assert detail.json()["area_total_views"] == 37


# ---------------------------------------------------------------------------
# 4. Public Property Reviews (Open to Any Logged-In Non-Owner + Verified Badge)
# ---------------------------------------------------------------------------
def test_property_reviews_open_eligibility_and_verified_badge(env: tuple[TestClient, FakeSupabase]) -> None:
    client, fake_db = env
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}
    tenant1_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-1')}"}
    tenant2_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-2')}"}

    # Owner cannot review own property
    owner_attempt = client.post(
        "/api/v1/properties/prop-female-1/reviews",
        headers=landlord_headers,
        json={"rating": 5, "comment": "Best house in the entire sector!"},
    )
    assert owner_attempt.status_code == 400

    # Any logged-in non-owner (tenant-1, no prior chat/app/lease) can review -> is_verified=False
    rev1 = client.post(
        "/api/v1/properties/prop-female-1/reviews",
        headers=tenant1_headers,
        json={
            "rating": 2,
            "title": "Older than photos",
            "comment": "Visited the annex; paint is peeling and kitchen is older than listed.",
            "condition_match": False,
        },
    )
    assert rev1.status_code == 201, rev1.text
    assert rev1.json()["is_verified"] is False
    assert rev1.json()["verification_basis"] is None

    # tenant-2 has a chat room on this property -> gets is_verified=True (basis='chat')
    fake_db.tables["chat_rooms"].append(
        {
            "id": "room-1",
            "property_id": "prop-female-1",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-2",
        }
    )
    rev2 = client.post(
        "/api/v1/properties/prop-female-1/reviews",
        headers=tenant2_headers,
        json={
            "rating": 4,
            "title": "Good location",
            "comment": "Contacted landlord and visited; location and security are great.",
            "condition_match": True,
        },
    )
    assert rev2.status_code == 201, rev2.text
    assert rev2.json()["is_verified"] is True
    assert rev2.json()["verification_basis"] == "chat"

    # Public GET returns both reviews and summary stats
    pub = client.get("/api/v1/properties/prop-female-1/reviews")
    assert pub.status_code == 200
    data = pub.json()
    assert data["review_count"] == 2
    assert data["verified_count"] == 1
    assert data["average_rating"] == 3.0
    assert data["condition_match_pct"] == 50

    # tenant-1 cannot delete tenant-2's review (403)
    forbid = client.delete(
        f"/api/v1/properties/prop-female-1/reviews/{rev2.json()['id']}",
        headers=tenant1_headers,
    )
    assert forbid.status_code == 403

    # tenant-2 can delete own review (200)
    ok_del = client.delete(
        f"/api/v1/properties/prop-female-1/reviews/{rev2.json()['id']}",
        headers=tenant2_headers,
    )
    assert ok_del.status_code == 200


# ---------------------------------------------------------------------------
# 5. Review Audit Regressions (Lease Mismatch Guard, Partial BPS PATCH,
#    Draft Review Guard, CNIC Recalculation Cap & Non-Auto-Shortlist)
# ---------------------------------------------------------------------------
def test_lease_draft_cannot_bypass_hard_mismatch_confirmation_and_exposes_govt_hiring(
    env: tuple[TestClient, FakeSupabase],
) -> None:
    client, fake_db = env
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}
    tenant_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-1')}"}

    # Submit Bachelor Male + Govt Hiring application to Female-Only listing
    app_res = client.post(
        "/api/v1/applications",
        headers=tenant_headers,
        json={
            "property_id": "prop-female-1",
            "occupancy_type": "bachelors",
            "applicant_gender": "male",
            "household_size": 1,
            "income_source": "salaried",
            "employer_or_institution": "Federal Directorate of Education",
            "monthly_income": 200000,
            "move_in_date": "2026-11-01",
            "intended_months": 11,
            "is_govt_hiring": True,
            "govt_bps_grade": 17,
            "govt_department": "FDE",
            "govt_entitlement_ceiling": 55000,
            "guarantors": _TWO_GUARANTORS,
        },
    )
    assert app_res.status_code == 201, app_res.text
    app_id = app_res.json()["id"]
    assert app_res.json()["score_breakdown"]["hard_mismatch"] is True
    assert app_res.json()["match_score"] <= HARD_MISMATCH_SCORE_CAP

    # Verify CNIC OCR recalculation keeps score capped <= 45 and does NOT auto-shortlist
    from app.services.verification_service import recalculate_application_after_verification

    fake_db.tables["tenant_verifications"].extend(
        [
            {"id": "v1", "application_id": app_id, "document_type": "cnic_front", "status": "verified"},
            {"id": "v2", "application_id": app_id, "document_type": "cnic_back", "status": "verified"},
        ]
    )
    recomp_score, recomp_status = recalculate_application_after_verification(fake_db, app_id)  # type: ignore[arg-type]
    assert recomp_score <= HARD_MISMATCH_SCORE_CAP
    assert recomp_status == "verifying_docs"

    # Attempting to draft a lease directly without explicit mismatch confirmation must fail (409)
    blocked_lease = client.post(
        "/api/v1/leases",
        headers=landlord_headers,
        json={"application_id": app_id},
    )
    assert blocked_lease.status_code == 409
    assert "mismatch" in blocked_lease.json()["detail"].lower()

    # Explicitly confirm & accept first, then drafting the lease succeeds and exposes is_govt_hiring=True
    accept_ok = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers=landlord_headers,
        json={"status": "accepted", "confirm_mismatch": True},
    )
    assert accept_ok.status_code == 200, accept_ok.text

    lease_ok = client.post(
        "/api/v1/leases",
        headers=landlord_headers,
        json={"application_id": app_id},
    )
    assert lease_ok.status_code == 201, lease_ok.text
    lease_data = lease_ok.json()
    assert lease_data["is_govt_hiring"] is True
    step_keys = [s["step_key"] for s in lease_data["compliance_checklist"]]
    assert "govt_hiring_agpr_submission" in step_keys


def test_partial_patch_rejects_inverted_bps_range_and_draft_property_blocks_reviews(
    env: tuple[TestClient, FakeSupabase],
) -> None:
    client, fake_db = env
    landlord_headers = {"Authorization": f"Bearer {_mint_jwt('landlord-1')}"}
    tenant_headers = {"Authorization": f"Bearer {_mint_jwt('tenant-1')}"}

    # Partial PATCH on prop-female-1 (bps_min=14, bps_max=19) setting bps_min=21 -> 422
    bad_patch = client.patch(
        "/api/v1/properties/prop-female-1",
        headers=landlord_headers,
        json={"govt_hiring_bps_min": 21},
    )
    assert bad_patch.status_code == 422

    # Draft property cannot be reviewed (404)
    fake_db.tables["properties"].append(
        {
            **fake_db.tables["properties"][0],
            "id": "prop-draft-1",
            "status": "draft",
        }
    )
    draft_rev = client.post(
        "/api/v1/properties/prop-draft-1/reviews",
        headers=tenant_headers,
        json={"rating": 4, "comment": "Trying to review an unpublished draft listing."},
    )
    assert draft_rev.status_code == 404
