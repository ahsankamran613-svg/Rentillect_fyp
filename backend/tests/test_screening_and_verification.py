"""
Rentillect — Parameterized Applicant Screening & AI Verification Tests (Phase 3 / Milestone M3)

Verifies:
  1. Advisory Low-Potency Pakistani Fit Score brackets (<=0.30, 0.35, 0.45, 0.55,
     0.70, 0 income), soft occupancy mismatch (10 pts), guarantor completeness
     (0/1/2), and verification state transitions (pending 12 -> flagged 15 ->
     verified 25 -> rejected/expired 0), with zero auto-rejections.
  2. OpenCV Quality Gate blur, glare, resolution, and corrupt-file boundaries
     (confirming zero Gemini tokens are spent on failed captures).
  3. Pakistani name normalization (Mohd/M. -> Muhammad), NADRA expiry parsing
     (including Lifetime CNICs), and RapidFuzz verified/flagged/rejected cutoffs.
  4. End-to-end API behavior: dual-role self-dealing block, duplicate open-app
     block, private bucket upload + signed URLs, live Fit Score recalculation,
     landlord manual override, and always-enabled landlord acceptance.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
import uuid

import cv2
import jwt
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models.verification import CNICExtractionResult, IncomeProofExtractionResult
from app.services.application_service import calculate_advisory_fit_score
from app.services.quality_gate import evaluate_document_quality
from app.services.verification_service import (
    evaluate_cnic_verdict,
    normalize_pakistani_name,
    parse_expiry_date,
)

TEST_JWT_SECRET = "rentillect-phase3-unit-test-secret-32b"


# ---------------------------------------------------------------------------
# Synthetic Image Generators for Deterministic OpenCV Quality Gate Testing
# ---------------------------------------------------------------------------
def _encode_png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_clean_cnic_image(width: int = 800, height: int = 500) -> bytes:
    """Create a crisp, mid-tone patterned image that passes blur, glare, and size checks."""
    img = np.full((height, width, 3), 120, dtype=np.uint8)
    # Draw crisp high-contrast card border & synthetic text lines (high Laplacian variance, 0% glare)
    cv2.rectangle(img, (20, 20), (width - 20, height - 20), (35, 70, 55), 3)
    for y in range(60, height - 40, 36):
        cv2.putText(
            img,
            f"PAKISTAN NADRA SMART CNIC LINE {y}",
            (45, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (25, 25, 25),
            2,
            cv2.LINE_AA,
        )
    return _encode_png(img)


def _make_blurry_image(width: int = 800, height: int = 500) -> bytes:
    """Create a heavily blurred mid-tone image (Laplacian variance << 80)."""
    img = np.full((height, width, 3), 130, dtype=np.uint8)
    cv2.rectangle(img, (100, 100), (700, 400), (140, 140, 140), -1)
    blurred = cv2.GaussianBlur(img, (51, 51), 25)
    return _encode_png(blurred)


def _make_glared_image(width: int = 800, height: int = 500) -> bytes:
    """Create a sharp image with a 35% blown-out white flash reflection (> 8% glare)."""
    raw = cv2.imdecode(np.frombuffer(_make_clean_cnic_image(width, height), np.uint8), cv2.IMREAD_COLOR)
    assert raw is not None
    # Simulate direct phone flash spot covering ~35% of card surface
    raw[50:400, 100:650] = (255, 255, 255)
    return _encode_png(raw)


def _make_low_res_image() -> bytes:
    """Create a tiny sharp image below the 500x300 resolution floor."""
    return _make_clean_cnic_image(width=320, height=200)


# ---------------------------------------------------------------------------
# In-Memory Fake Supabase (Tables + Private Storage Bucket)
# ---------------------------------------------------------------------------
class FakeStorageBucket:
    def __init__(self, name: str) -> None:
        self.name = name
        self.objects: dict[str, bytes] = {}

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:  # noqa: ARG002
        self.objects[path] = file
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int) -> dict[str, str]:
        return {"signedURL": f"https://storage.rentillect.test/{self.name}/{path}?ttl={expires_in}"}


class FakeStorage:
    def __init__(self) -> None:
        self.buckets: dict[str, FakeStorageBucket] = {}

    def from_(self, bucket_name: str) -> FakeStorageBucket:
        return self.buckets.setdefault(bucket_name, FakeStorageBucket(bucket_name))


class FakeQuery:
    def __init__(self, db: FakeSupabase, table_name: str) -> None:
        self._db = db
        self._table = table_name
        self._op = "select"
        self._predicates: list[Any] = []
        self._payload: dict[str, Any] | None = None
        self._on_conflict: str | None = None
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None

    def select(self, *_args: Any, count: str | None = None, head: bool = False) -> FakeQuery:  # noqa: ARG002
        self._op = "select"
        return self

    def insert(self, payload: dict[str, Any]) -> FakeQuery:
        self._op = "insert"
        self._payload = dict(payload)
        return self

    def upsert(self, payload: dict[str, Any], on_conflict: str | None = None) -> FakeQuery:
        self._op = "upsert"
        self._payload = dict(payload)
        self._on_conflict = on_conflict
        return self

    def update(self, payload: dict[str, Any]) -> FakeQuery:
        self._op = "update"
        self._payload = dict(payload)
        return self

    def eq(self, col: str, val: Any) -> FakeQuery:
        self._predicates.append(lambda r: r.get(col) == val)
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

    def _matches(self, row: dict[str, Any]) -> bool:
        return all(pred(row) for pred in self._predicates)

    def execute(self) -> SimpleNamespace:
        rows = self._db.tables.setdefault(self._table, [])
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            for col, desc in reversed(self._orders):
                matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched, count=len(matched))

        if self._op == "insert" and self._payload is not None:
            record = dict(self._payload)
            record.setdefault("id", str(uuid.uuid4()))
            record.setdefault("created_at", now_iso)
            record.setdefault("updated_at", now_iso)
            rows.append(record)
            return SimpleNamespace(data=[dict(record)], count=1)

        if self._op == "upsert" and self._payload is not None:
            record = dict(self._payload)
            conflict_cols = [c.strip() for c in (self._on_conflict or "").split(",") if c.strip()]
            existing = None
            if conflict_cols:
                for row in rows:
                    if all(row.get(c) == record.get(c) for c in conflict_cols):
                        existing = row
                        break
            if existing is not None:
                existing.update(record)
                existing["updated_at"] = now_iso
                return SimpleNamespace(data=[dict(existing)], count=1)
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

        return SimpleNamespace(data=[], count=0)


class FakeSupabase:
    def __init__(self) -> None:
        self.storage = FakeStorage()
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [
                {
                    "id": "landlord-1",
                    "full_name": "Tariq Mahmood",
                    "father_or_husband_name": "Mahmood Ahmed",
                    "phone": "+923001112233",
                    "cnic": "37405-1111111-1",
                    "permanent_address": "House 12, Chaklala Scheme III, Rawalpindi",
                    "account_status": "active",
                    "suspension_reason": None,
                },
                {
                    "id": "tenant-1",
                    "full_name": "Muhammad Hamza Ali",
                    "father_or_husband_name": "Zafar Ali",
                    "phone": "+923337778899",
                    "cnic": "61101-1234567-1",
                    "permanent_address": "House 44, Sector E-11/2, Islamabad",
                    "account_status": "active",
                    "suspension_reason": None,
                },
                {
                    "id": "tenant-2",
                    "full_name": "Ayesha Siddiqui",
                    "father_or_husband_name": "Kamran Siddiqui",
                    "phone": "+923215556677",
                    "cnic": "42301-9876543-2",
                    "permanent_address": "Block 6, PECHS, Karachi",
                    "account_status": "active",
                    "suspension_reason": None,
                },
            ],
            "user_roles": [
                # Dual-role landlord-1 also has tenant role to verify self-dealing guard
                {"user_id": "landlord-1", "role": "landlord"},
                {"user_id": "landlord-1", "role": "tenant"},
                {"user_id": "tenant-1", "role": "tenant"},
                {"user_id": "tenant-2", "role": "tenant"},
            ],
            "cities": [
                {"id": 2, "name": "Rawalpindi", "province": "Punjab"},
            ],
            "areas": [
                {"id": 202, "city_id": 2, "name": "Rawalpindi Cantt", "jurisdiction": "cantonment"},
            ],
            "properties": [
                {
                    "id": "prop-cantt-1",
                    "owner_id": "landlord-1",
                    "title": "10 Marla Upper Portion Rawalpindi Cantt",
                    "property_type": "upper_portion",
                    "status": "active",
                    "city_id": 2,
                    "area_id": 202,
                    "jurisdiction": "cantonment",
                    "rent_amount": 100000,
                    "occupancy_preference": "family_only",
                },
            ],
            "property_images": [],
            "applications": [],
            "tenant_verifications": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _mint_jwt(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode({"sub": user_id, "exp": int(exp.timestamp())}, TEST_JWT_SECRET, algorithm="HS256")


def _valid_application_payload(property_id: str = "prop-cantt-1") -> dict[str, Any]:
    return {
        "property_id": property_id,
        "occupancy_type": "family",
        "household_size": 4,
        "income_source": "salaried",
        "occupation": "Software Engineer",
        "employer_or_institution": "Systems Limited",
        "monthly_income": 350000,
        "move_in_date": "2026-12-01",
        "intended_months": 11,
        "guarantors": [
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
        ],
        "additional_notes": "Looking for a quiet long-term family tenancy.",
    }


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeSupabase, list[str]]:
    """Wire FastAPI TestClient to FakeSupabase and record mocked Gemini Vision calls."""
    fake_db = FakeSupabase()
    gemini_calls: list[str] = []
    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.applications.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.verifications.get_supabase_admin", lambda: fake_db)

    def _fake_gemini(
        contents: Any,
        config: Any = None,
        models: Any = None,
        task: str = "default",
        **_kwargs: Any,
    ) -> tuple[Any, str]:  # noqa: ARG001
        assert task == "ocr"
        schema = getattr(config, "response_schema", None)
        gemini_calls.append(schema.__name__ if schema else "unknown")
        if schema is IncomeProofExtractionResult:
            parsed = IncomeProofExtractionResult(
                holder_name="Muhammad Hamza Ali",
                employer_or_issuer="Systems Limited",
                document_kind="salary_slip",
                monthly_income_pkr=350000.0,
                statement_period="Oct 2026",
                confidence=0.95,
            )
        else:
            parsed = CNICExtractionResult(
                full_name="Mohd Hamza Ali",
                father_or_husband_name="Zafar Ali",
                cnic_number="61101-1234567-1",
                date_of_birth="1995-04-12",
                date_of_expiry="2031-08-14",
                permanent_address="House 44, Sector E-11/2, Islamabad",
                confidence=0.97,
            )
        return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json()), "gemini-3.5-flash-lite"

    monkeypatch.setattr(
        "app.services.verification_service.generate_content_with_fallback",
        _fake_gemini,
    )
    return TestClient(create_app()), fake_db, gemini_calls


# ---------------------------------------------------------------------------
# 1. Parameterized Advisory Low-Potency Fit Score Tests
# ---------------------------------------------------------------------------
_TWO_GUARANTORS = [
    {"name": "Witness One", "cnic": "61101-2222222-3", "phone": "+923001234567", "relation": "Brother"},
    {"name": "Witness Two", "cnic": "37405-3333333-5", "phone": "+923007654321", "relation": "Friend"},
]


@pytest.mark.parametrize(
    (
        "rent",
        "income",
        "pref",
        "occ_type",
        "employer",
        "guarantors",
        "verifications",
        "expected_affordability",
        "expected_verification",
        "expected_refs",
        "expected_occupancy",
        "expected_total",
    ),
    [
        # Affordability brackets: <=0.30 (35), 0.35 (30), 0.45 (24), 0.55 (18), 0.70 (12), 0 income (12)
        (90000, 300000, "family_only", "family", "Systems Ltd", _TWO_GUARANTORS, [], 35, 12, 20, 20, 87),
        (105000, 300000, "family_only", "family", "Systems Ltd", _TWO_GUARANTORS, [], 30, 12, 20, 20, 82),
        (135000, 300000, "family_only", "family", "Systems Ltd", _TWO_GUARANTORS, [], 24, 12, 20, 20, 76),
        (165000, 300000, "family_only", "family", "Systems Ltd", _TWO_GUARANTORS, [], 18, 12, 20, 20, 70),
        (210000, 300000, "family_only", "family", "Systems Ltd", _TWO_GUARANTORS, [], 12, 12, 20, 20, 64),
        (100000, 0, "any", "individual", "Self", _TWO_GUARANTORS, [], 12, 12, 20, 20, 64),
        # Soft occupancy mismatch -> 10 pts (never 0)
        (90000, 300000, "family_only", "bachelors", "NUST", _TWO_GUARANTORS, [], 35, 12, 20, 10, 77),
        # Guarantor & employer completeness: 1 guarantor = 6 pts, 0 guarantors = 0 pts, missing employer = 0
        (90000, 300000, "any", "family", "Systems Ltd", _TWO_GUARANTORS[:1], [], 35, 12, 16, 20, 83),
        (90000, 300000, "any", "family", None, [], [], 35, 12, 0, 20, 67),
        # Identity verification states: verified (25), flagged (15), rejected (0), expired (0)
        (
            90000,
            300000,
            "family_only",
            "family",
            "Systems Ltd",
            _TWO_GUARANTORS,
            [
                {"document_type": "cnic_front", "status": "verified", "is_cnic_expired": False},
                {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
            ],
            35,
            25,
            20,
            20,
            100,
        ),
        (
            90000,
            300000,
            "family_only",
            "family",
            "Systems Ltd",
            _TWO_GUARANTORS,
            [{"document_type": "cnic_front", "status": "flagged", "is_cnic_expired": False}],
            35,
            15,
            20,
            20,
            90,
        ),
        (
            90000,
            300000,
            "family_only",
            "family",
            "Systems Ltd",
            _TWO_GUARANTORS,
            [{"document_type": "cnic_front", "status": "rejected", "is_cnic_expired": False}],
            35,
            0,
            20,
            20,
            75,
        ),
        (
            90000,
            300000,
            "family_only",
            "family",
            "Systems Ltd",
            _TWO_GUARANTORS,
            [{"document_type": "cnic_front", "status": "flagged", "is_cnic_expired": True}],
            35,
            0,
            20,
            20,
            75,
        ),
    ],
)
def test_advisory_fit_score_matrix(
    rent: float,
    income: float,
    pref: str,
    occ_type: str,
    employer: str | None,
    guarantors: list[dict[str, Any]],
    verifications: list[dict[str, Any]],
    expected_affordability: int,
    expected_verification: int,
    expected_refs: int,
    expected_occupancy: int,
    expected_total: int,
) -> None:
    """Confirm exact Advisory Low-Potency Fit Score weights across all Pakistani brackets."""
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=rent,
        monthly_income=income,
        occupancy_preference=pref,
        occupancy_type=occ_type,
        income_source="salaried",
        employer_or_institution=employer,
        guarantors=guarantors,
        verifications=verifications,
    )
    assert breakdown.affordability == expected_affordability
    assert breakdown.verification == expected_verification
    assert breakdown.refs_proof == expected_refs
    assert breakdown.occupancy_fit == expected_occupancy
    assert score == expected_total


# ---------------------------------------------------------------------------
# 2. Parameterized OpenCV Quality Gate Boundary Tests
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("label", "image_bytes", "expected_passed", "expected_issue_fragment"),
    [
        ("clean sharp CNIC photo", _make_clean_cnic_image(), True, None),
        ("blurry photo fails Laplacian gate", _make_blurry_image(), False, "too blurry"),
        ("flash-glared photo fails glare gate", _make_glared_image(), False, "Heavy glare"),
        ("low-resolution 320x200 fails size gate", _make_low_res_image(), False, "resolution is too low"),
        ("corrupt non-image bytes fail cleanly", b"not-an-image", False, "could not be read"),
        ("empty bytes fail cleanly", b"", False, "empty"),
    ],
)
def test_opencv_quality_gate_boundaries(
    label: str,  # noqa: ARG001
    image_bytes: bytes,
    expected_passed: bool,
    expected_issue_fragment: str | None,
) -> None:
    """Verify OpenCV blur, glare, and resolution checks before any Gemini Vision call."""
    res = evaluate_document_quality(image_bytes)
    assert res.passed is expected_passed
    if expected_issue_fragment:
        assert any(expected_issue_fragment in issue for issue in res.quality_issues)
    else:
        assert res.quality_issues == []
        assert res.blur_score >= 80.0
        assert res.glare_score <= 0.08


# ---------------------------------------------------------------------------
# 3. Parameterized RapidFuzz Verdict, Name Normalization & Expiry Tests
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw_name", "expected_normalized"),
    [
        ("Mohd. Hamza Ali", "muhammad hamza ali"),
        ("M. Hamza Ali", "muhammad hamza ali"),
        ("Muhammad Hamza Ali", "muhammad hamza ali"),
        ("Md. Usman Khan", "muhammad usman khan"),
    ],
)
def test_pakistani_name_normalization(raw_name: str, expected_normalized: str) -> None:
    assert normalize_pakistani_name(raw_name) == expected_normalized


@pytest.mark.parametrize(
    ("raw_expiry", "expected_expired"),
    [
        ("2030-08-14", False),
        ("14.08.2030", False),
        ("2020-01-15", True),
        ("15.01.2020", True),
        ("Lifetime", False),
    ],
)
def test_nadra_expiry_parsing(raw_expiry: str, expected_expired: bool) -> None:
    _, is_expired = parse_expiry_date(raw_expiry, today=date(2026, 11, 23))
    assert is_expired is expected_expired


@pytest.mark.parametrize(
    (
        "doc_type",
        "extracted_name",
        "extracted_cnic",
        "is_expired",
        "profile_name",
        "profile_cnic",
        "expected_status",
    ),
    [
        # >= 85% name + exact CNIC -> verified
        ("cnic_front", "Muhammad Hamza Ali", "61101-1234567-1", False, "Muhammad Hamza Ali", "61101-1234567-1", "verified"),
        # Pakistani abbreviation Mohd. -> Muhammad still verifies (>= 85%)
        ("cnic_front", "Mohd. Hamza Ali", "6110112345671", False, "Muhammad Hamza Ali", "61101-1234567-1", "verified"),
        # 60-84% partial name match + exact CNIC -> flagged for manual visual check
        ("cnic_front", "Hamza Ali", "61101-1234567-1", False, "Muhammad Hamza Ali", "61101-1234567-1", "flagged"),
        # < 60% name mismatch -> rejected
        ("cnic_front", "Salman Qureshi", "61101-1234567-1", False, "Muhammad Hamza Ali", "61101-1234567-1", "rejected"),
        # CNIC digits mismatch -> rejected
        ("cnic_front", "Muhammad Hamza Ali", "61101-9999999-9", False, "Muhammad Hamza Ali", "61101-1234567-1", "rejected"),
        # Expired CNIC -> rejected even when name & number match 100%
        ("cnic_front", "Muhammad Hamza Ali", "61101-1234567-1", True, "Muhammad Hamza Ali", "61101-1234567-1", "rejected"),
        # CNIC back without English name + exact CNIC -> verified
        ("cnic_back", None, "61101-1234567-1", False, "Muhammad Hamza Ali", "61101-1234567-1", "verified"),
    ],
)
def test_rapidfuzz_cnic_verdict_cutoffs(
    doc_type: str,
    extracted_name: str | None,
    extracted_cnic: str | None,
    is_expired: bool,
    profile_name: str,
    profile_cnic: str,
    expected_status: str,
) -> None:
    """Confirm exact RapidFuzz verified (>=85), flagged (60-84), rejected (<60/expired/CNIC mismatch) rules."""
    verdict, _scores = evaluate_cnic_verdict(
        document_type=doc_type,  # type: ignore[arg-type]
        extracted_full_name=extracted_name,
        extracted_cnic=extracted_cnic,
        extracted_father_name="Zafar Ali",
        is_cnic_expired=is_expired,
        profile_full_name=profile_name,
        profile_cnic=profile_cnic,
        profile_father_name="Zafar Ali",
    )
    assert verdict == expected_status


# ---------------------------------------------------------------------------
# 4. End-to-End API Integration Tests (Self-Dealing, Pipeline, Override, Acceptance)
# ---------------------------------------------------------------------------
def test_self_dealing_blocked_for_dual_role_landlord(
    env: tuple[TestClient, FakeSupabase, list[str]],
) -> None:
    """Dual-role user holding both landlord & tenant roles cannot apply to own property (HTTP 400)."""
    client, _, _ = env
    owner_token = _mint_jwt("landlord-1")
    res = client.post(
        "/api/v1/applications",
        headers={"Authorization": f"Bearer {owner_token}"},
        json=_valid_application_payload(),
    )
    assert res.status_code == 400
    assert "own property" in res.json()["detail"].lower()


def test_full_screening_verification_and_zero_gatekeeping_flow(
    env: tuple[TestClient, FakeSupabase, list[str]],
) -> None:
    """End-to-end M3 gate: apply -> blurry 422 (0 Gemini calls) -> clean CNIC front/back -> Fit Score 87->100 -> override -> accept."""
    client, fake_db, gemini_calls = env
    tenant_token = _mint_jwt("tenant-1")
    landlord_token = _mint_jwt("landlord-1")
    other_tenant_token = _mint_jwt("tenant-2")

    # 1. Submit tenancy application
    create_res = client.post(
        "/api/v1/applications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        json=_valid_application_payload(),
    )
    assert create_res.status_code == 201
    app_data = create_res.json()
    app_id = app_data["id"]
    assert app_data["status"] == "submitted"
    assert app_data["match_score"] == 87  # 35 afford + 12 pending CNIC + 20 refs + 20 family
    assert app_data["score_breakdown"]["verification"] == 12

    # Duplicate open application rejected with 409
    dup_res = client.post(
        "/api/v1/applications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        json=_valid_application_payload(),
    )
    assert dup_res.status_code == 409

    # 2. Upload blurry CNIC photo -> HTTP 422 with zero Gemini calls
    blur_res = client.post(
        f"/api/v1/applications/{app_id}/verifications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        data={"document_type": "cnic_front"},
        files={"file": ("blurry.png", _make_blurry_image(), "image/png")},
    )
    assert blur_res.status_code == 422
    assert "quality_issues" in blur_res.json()["detail"]
    assert len(gemini_calls) == 0

    # 3. Upload clean CNIC front -> verified, status advances to verifying_docs
    front_res = client.post(
        f"/api/v1/applications/{app_id}/verifications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        data={"document_type": "cnic_front"},
        files={"file": ("cnic_front.png", _make_clean_cnic_image(), "image/png")},
    )
    assert front_res.status_code == 201
    front_body = front_res.json()
    assert front_body["status"] == "verified"
    assert front_body["application_status"] == "verifying_docs"
    assert front_body["signed_url"] is not None
    assert len(gemini_calls) == 1

    # 4. Upload clean CNIC back -> both verified, Fit Score jumps 87 -> 100 (+13), status -> shortlisted
    back_res = client.post(
        f"/api/v1/applications/{app_id}/verifications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        data={"document_type": "cnic_back"},
        files={"file": ("cnic_back.png", _make_clean_cnic_image(), "image/png")},
    )
    assert back_res.status_code == 201
    back_body = back_res.json()
    assert back_body["status"] == "verified"
    assert back_body["application_match_score"] == 100
    assert back_body["application_status"] == "shortlisted"
    assert len(fake_db.storage.from_("verification-docs").objects) == 2

    # 5. Signed URL access control: owner & applicant allowed, unrelated tenant blocked (403)
    assert (
        client.get(
            f"/api/v1/applications/{app_id}/verifications",
            headers={"Authorization": f"Bearer {landlord_token}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/applications/{app_id}/verifications",
            headers={"Authorization": f"Bearer {other_tenant_token}"},
        ).status_code
        == 403
    )

    # 6. Landlord views applications sorted by match_score DESC
    landlord_list = client.get(
        "/api/v1/landlord/applications",
        headers={"Authorization": f"Bearer {landlord_token}"},
    )
    assert landlord_list.status_code == 200
    assert landlord_list.json()[0]["match_score"] == 100
    assert landlord_list.json()[0]["applicant"]["cnic"] == "61101-1234567-1"

    # 7. Landlord manually overrides CNIC front to rejected -> Fit Score drops 100 -> 75,
    #    yet application is NEVER auto-rejected and landlord can STILL accept it (Zero Gatekeeping)
    override_res = client.patch(
        f"/api/v1/verifications/{front_body['id']}/override",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={"status": "rejected", "review_notes": "Corner chipped, please bring original on move-in."},
    )
    assert override_res.status_code == 200
    assert override_res.json()["status"] == "rejected"
    assert override_res.json()["application_match_score"] == 75
    assert override_res.json()["application_status"] != "rejected"

    # Landlord can still accept without gatekeeping
    accept_res = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={"status": "accepted", "review_notes": "Accepted pending original CNIC check at signing."},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["status"] == "accepted"


def test_status_transition_authorization_matrix(
    env: tuple[TestClient, FakeSupabase, list[str]],
) -> None:
    """Tenant may only withdraw; landlord may shortlist/accept/reject and may not withdraw."""
    client, _, _ = env
    tenant_token = _mint_jwt("tenant-1")
    landlord_token = _mint_jwt("landlord-1")

    app_id = client.post(
        "/api/v1/applications",
        headers={"Authorization": f"Bearer {tenant_token}"},
        json=_valid_application_payload(),
    ).json()["id"]

    # Tenant cannot self-accept
    assert (
        client.patch(
            f"/api/v1/applications/{app_id}/status",
            headers={"Authorization": f"Bearer {tenant_token}"},
            json={"status": "accepted"},
        ).status_code
        == 403
    )

    # Landlord cannot withdraw on tenant's behalf
    assert (
        client.patch(
            f"/api/v1/applications/{app_id}/status",
            headers={"Authorization": f"Bearer {landlord_token}"},
            json={"status": "withdrawn"},
        ).status_code
        == 403
    )

    # Tenant withdraws cleanly
    withdraw = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers={"Authorization": f"Bearer {tenant_token}"},
        json={"status": "withdrawn"},
    )
    assert withdraw.status_code == 200
    assert withdraw.json()["status"] == "withdrawn"
