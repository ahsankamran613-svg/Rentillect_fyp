"""
Rentillect — Parameterized Lease & Dynamic Compliance Tests (Phase 4 / Milestone M4)

Verifies:
  1. All 6 Pakistani jurisdictions (`punjab`, `sindh`, `islamabad`, `kpk`,
     `balochistan`, `cantonment`) seed their exact statutory compliance steps
     and deadlines (`15d` Punjab, `2d` Sindh, `30d` ICT, `1d` KP, etc.).
  2. Automatic Registration Act, 1908 Sec. 17 (`sub_registrar_registration`)
     step for >= 12-month leases and exemption for < 12-month leases.
  3. Exact dynamic N-month `relativedelta` rent schedule generation (3-, 6-,
     11-, and 12-month leases including leap years and month-end dates).
  4. ReportLab PDF generation for all 4 templates (valid PDF bytes, "Lease"
     terminology with zero "Kiraya Nama", OCR-enriched father's name, IBAN,
     2 witnesses, and governing statute clause).
  5. Full API workflow: draft lease + competing app auto-rejection + chat room
     creation, signed PDF activation -> occupied property + N rent rows,
     official notices -> vault + chat `notice_card`, compliance step toggle +
     proof upload, private vault CRUD, and strict participant authorization.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
import uuid

import pymupdf  # PyMuPDF — used to extract & assert generated ReportLab PDF text
import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.compliance_service import build_compliance_steps
from app.services.lease_service import (
    compute_duration_months,
    compute_lease_end_date,
    generate_rent_schedule,
    should_queue_ai_background,
)
from app.services.pdf_generator import (
    generate_lease_draft_pdf,
    generate_notice_to_vacate_pdf,
    generate_police_registration_sheet_pdf,
    generate_renewal_offer_pdf,
)

TEST_JWT_SECRET = "rentillect-phase4-unit-test-secret-32b"


# ---------------------------------------------------------------------------
# In-Memory Fake Supabase (Tables + Multi-Bucket Private Storage)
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

    def remove(self, paths: list[str]) -> list[dict[str, str]]:
        removed = []
        for p in paths:
            self.objects.pop(p, None)
            removed.append({"name": p})
        return removed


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
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None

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
        return all(fn(row) for fn in self._predicates)

    def execute(self) -> SimpleNamespace:
        rows = self._db.tables.setdefault(self._table, [])
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._op == "insert":
            assert self._payload is not None
            new_row = dict(self._payload)
            new_row.setdefault("id", str(uuid.uuid4()))
            new_row.setdefault("created_at", now_iso)
            new_row.setdefault("updated_at", now_iso)
            rows.append(new_row)
            return SimpleNamespace(data=[dict(new_row)], count=1)

        if self._op == "update":
            assert self._payload is not None
            updated: list[dict[str, Any]] = []
            for row in rows:
                if self._matches(row):
                    row.update(self._payload)
                    row["updated_at"] = now_iso
                    updated.append(dict(row))
            return SimpleNamespace(data=updated, count=len(updated))

        if self._op == "delete":
            kept: list[dict[str, Any]] = []
            deleted: list[dict[str, Any]] = []
            for row in rows:
                if self._matches(row):
                    deleted.append(dict(row))
                else:
                    kept.append(row)
            self._db.tables[self._table] = kept
            return SimpleNamespace(data=deleted, count=len(deleted))

        matched = [dict(r) for r in rows if self._matches(r)]
        for col, desc in reversed(self._orders):
            matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
        if self._limit is not None:
            matched = matched[: self._limit]
        return SimpleNamespace(data=matched, count=len(matched))


class FakeSupabase:
    def __init__(self) -> None:
        self.storage = FakeStorage()
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [],
            "user_roles": [],
            "cities": [
                {"id": 1, "name": "Islamabad"},
                {"id": 2, "name": "Rawalpindi"},
                {"id": 3, "name": "Lahore"},
                {"id": 4, "name": "Karachi"},
                {"id": 5, "name": "Peshawar"},
                {"id": 6, "name": "Quetta"},
            ],
            "areas": [
                {"id": 10, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad"},
                {"id": 20, "city_id": 2, "name": "Rawalpindi Cantt", "jurisdiction": "cantonment"},
                {"id": 30, "city_id": 3, "name": "Gulberg", "jurisdiction": "punjab"},
                {"id": 40, "city_id": 4, "name": "PECHS", "jurisdiction": "sindh"},
                {"id": 50, "city_id": 5, "name": "Hayatabad", "jurisdiction": "kpk"},
                {"id": 60, "city_id": 6, "name": "Jinnah Town", "jurisdiction": "balochistan"},
            ],
            "properties": [],
            "property_images": [],
            "applications": [],
            "tenant_verifications": [],
            "leases": [],
            "compliance_checklists": [],
            "vault_documents": [],
            "rent_payments": [],
            "chat_rooms": [],
            "chat_messages": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _make_token(user_id: str, email: str = "user@rentillect.pk") -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    assert pdf_bytes[:4] == b"%PDF"
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


# ---------------------------------------------------------------------------
# 1. Parameterized Tests: All 6 Pakistani Jurisdictions & Statutory Deadlines
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("jurisdiction", "expected_keys", "expected_deadlines"),
    [
        (
            "punjab",
            [
                "estamp_challan_32a",
                "witness_signatures",
                "rent_registrar_filing",
                "punjab_police_app",
                "move_in_meters",
            ],
            {"rent_registrar_filing": 15, "punjab_police_app": 15},
        ),
        (
            "sindh",
            [
                "stamp_paper",
                "witness_signatures",
                "srpo_attestation",
                "sindh_trust_portal",
                "move_in_meters",
            ],
            {"sindh_trust_portal": 2},
        ),
        (
            "islamabad",
            [
                "stamp_paper",
                "witness_signatures",
                "ict_rent_controller",
                "ict_police_verification",
                "move_in_meters",
            ],
            {"ict_rent_controller": 30},
        ),
        (
            "kpk",
            [
                "estamp_kp",
                "two_cnic_references",
                "kp_police_24h",
                "move_in_meters",
            ],
            {"kp_police_24h": 1},
        ),
        (
            "balochistan",
            [
                "stamp_paper",
                "witness_signatures",
                "police_intimation",
                "move_in_meters",
            ],
            {},
        ),
        (
            "cantonment",
            [
                "stamp_paper",
                "witness_signatures",
                "cantt_board_intimation",
                "police_verification",
                "move_in_meters",
            ],
            {},
        ),
    ],
)
def test_jurisdiction_compliance_seed_map(
    jurisdiction: str,
    expected_keys: list[str],
    expected_deadlines: dict[str, int],
) -> None:
    """Every Pakistani jurisdiction seeds its exact statutory steps & deadlines."""
    steps = build_compliance_steps(jurisdiction, duration_months=11)
    assert [s.step_key for s in steps] == expected_keys
    assert "sub_registrar_registration" not in [s.step_key for s in steps]

    deadline_map = {s.step_key: s.deadline_days for s in steps if s.deadline_days is not None}
    assert deadline_map == expected_deadlines


# ---------------------------------------------------------------------------
# 2. Parameterized Tests: Registration Act, 1908 Sec. 17 (>= 12 Months)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("duration_months", "expect_sub_registrar"),
    [
        (1, False),
        (3, False),
        (6, False),
        (9, False),
        (11, False),
        (12, True),
        (18, True),
        (24, True),
        (36, True),
    ],
)
def test_sub_registrar_registration_warning_threshold(
    duration_months: int,
    expect_sub_registrar: bool,
) -> None:
    """Leases >= 12 months append Registration Act Sec. 17; shorter terms remain exempt."""
    steps = build_compliance_steps("punjab", duration_months=duration_months)
    keys = [s.step_key for s in steps]
    assert ("sub_registrar_registration" in keys) is expect_sub_registrar
    if expect_sub_registrar:
        sub_step = next(s for s in steps if s.step_key == "sub_registrar_registration")
        assert "Registration Act, 1908 Sec. 17" in sub_step.legal_reference
        assert sub_step.is_mandatory is True


# ---------------------------------------------------------------------------
# 3. Parameterized Tests: Dynamic N-Month `relativedelta` Rent Schedule
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("start_date", "duration_months", "payment_due_day", "expected_first_due", "expected_last_due"),
    [
        # Standard 11-month lease
        (date(2026, 1, 1), 11, 5, "2026-01-05", "2026-11-05"),
        # Short 3-month lease starting on month-end (Jan 31 -> Feb 28 non-leap year)
        (date(2026, 1, 31), 3, 28, "2026-01-28", "2026-03-28"),
        # 6-month lease crossing a leap year February (2024-01-31 -> 2024-07-31)
        (date(2024, 1, 31), 6, 10, "2024-01-10", "2024-06-10"),
        # 12-month lease crossing leap year 2028
        (date(2027, 9, 30), 12, 5, "2027-09-05", "2028-08-05"),
        # 1-month short stay
        (date(2026, 8, 31), 1, 1, "2026-08-01", "2026-08-01"),
    ],
)
def test_dynamic_rent_schedule_generation(
    start_date: date,
    duration_months: int,
    payment_due_day: int,
    expected_first_due: str,
    expected_last_due: str,
) -> None:
    """`relativedelta` generates exact N unique monthly rows including leap years & month-ends."""
    end_date = compute_lease_end_date(start_date, duration_months)
    assert compute_duration_months(start_date, end_date) == duration_months

    rows = generate_rent_schedule(
        lease_id="lease-test-1",
        start_date=start_date,
        duration_months=duration_months,
        monthly_rent=95000.0,
        payment_due_day=payment_due_day,
    )
    assert len(rows) == duration_months
    assert rows[0]["due_date"] == expected_first_due
    assert rows[-1]["due_date"] == expected_last_due
    assert all(r["status"] == "unpaid" and r["amount"] == 95000.0 for r in rows)

    # Confirm strictly unique (period_year, period_month) matching DB unique constraint
    periods = [(r["period_year"], r["period_month"]) for r in rows]
    assert len(periods) == len(set(periods))


# ---------------------------------------------------------------------------
# 4. Parameterized Tests: ReportLab PDF Templates (Lease Terminology & Content)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("jurisdiction", "expected_statute_snippet", "duration_months"),
    [
        ("punjab", "Punjab Rented Premises Act, 2009", 11),
        ("sindh", "Sindh Rented Premises Ordinance, 1979", 6),
        ("islamabad", "Islamabad Rent Restriction Ordinance, 2001", 12),
        ("kpk", "Security", 11),
        ("balochistan", "Balochistan Urban Rent Restriction Ordinance, 1959", 3),
        ("cantonment", "Cantonments Rent Restriction Act, 1963", 11),
    ],
)
def test_lease_draft_pdf_content_and_terminology(
    jurisdiction: str,
    expected_statute_snippet: str,
    duration_months: int,
) -> None:
    """Generated Draft PDF uses 'Lease' (never 'Kiraya Nama') and pre-fills all Pakistani fields."""
    pdf_bytes = generate_lease_draft_pdf(
        lease_id="12345678-abcd-ef00-0000-000000000001",
        jurisdiction=jurisdiction,
        duration_months=duration_months,
        start_date=date(2026, 2, 1),
        end_date=compute_lease_end_date(date(2026, 2, 1), duration_months),
        monthly_rent=115000,
        security_deposit=230000,
        advance_rent=115000,
        annual_increment_pct=10.0,
        payment_due_day=5,
        notice_period_days=30,
        landlord={
            "full_name": "Tariq Mahmood",
            "father_or_husband_name": "Abdul Rehman",
            "cnic": "37405-1111111-1",
            "phone": "+923001112222",
            "permanent_address": "House 12, Sector F-10/3, Islamabad",
            "bank_name": "Meezan Bank",
            "iban": "PK36MEZN0002110101234567",
        },
        tenant={
            "full_name": "Usman Ali",
            "father_or_husband_name": "Muhammad Akram",
            "cnic": "61101-2222222-3",
            "phone": "+923215556666",
            "permanent_address": "Street 4, Chaklala Scheme III, Rawalpindi",
        },
        prop={
            "title": "10 Marla Upper Portion",
            "property_type": "upper_portion",
            "street_address": "House 9, Street 14",
            "area_name": "Rawalpindi Cantt",
            "city_name": "Rawalpindi",
            "area_size": 10,
            "area_unit": "marla",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "society_maintenance_fee": 3500,
        },
        guarantors=[
            {"name": "Bilal Hassan", "cnic": "37405-3333333-5", "phone": "+923331110000", "relation": "Brother"},
            {"name": "Salman Raza", "cnic": "37405-4444444-7", "phone": "+923342220000", "relation": "Colleague"},
        ],
    )

    text = _extract_pdf_text(pdf_bytes)
    assert f"{duration_months}-Month Residential Lease Agreement" in text
    assert "kiraya" not in text.lower()
    assert expected_statute_snippet in text
    assert "PK36MEZN0002110101234567" in text
    assert "Muhammad Akram" in text
    assert "Bilal Hassan" in text
    assert "Salman Raza" in text
    if duration_months >= 12:
        assert "Registration Act, 1908 Sec. 17" in text


def test_secondary_notice_pdf_templates() -> None:
    """Police Registration Sheet, Notice to Vacate, and Renewal Offer generate valid PDFs."""
    common_landlord = {"full_name": "Tariq Mahmood", "cnic": "37405-1111111-1", "phone": "+923001112222"}
    common_tenant = {"full_name": "Usman Ali", "cnic": "61101-2222222-3", "phone": "+923215556666"}
    common_prop = {"title": "E-11 Apartment", "area_name": "E-11", "city_name": "Islamabad"}

    police_text = _extract_pdf_text(
        generate_police_registration_sheet_pdf(
            lease_id="lease-abc",
            jurisdiction="islamabad",
            start_date="2026-01-01",
            end_date="2026-12-01",
            landlord=common_landlord,
            tenant=common_tenant,
            prop=common_prop,
            guarantors=[{"name": "Bilal", "cnic": "37405-3333333-5", "phone": "+923001234567", "relation": "Friend"}],
        )
    )
    assert "Police Tenant Registration Data Sheet" in police_text
    assert "kiraya" not in police_text.lower()

    vacate_text = _extract_pdf_text(
        generate_notice_to_vacate_pdf(
            lease_id="lease-abc",
            jurisdiction="punjab",
            start_date="2026-01-01",
            end_date="2026-12-01",
            notice_period_days=30,
            security_deposit=200000,
            sender_role="landlord",
            landlord=common_landlord,
            tenant=common_tenant,
            prop=common_prop,
            reason="Owner relocating back to Lahore",
        )
    )
    assert "Notice to Vacate" in vacate_text
    assert "Owner relocating back to Lahore" in vacate_text

    renewal_text = _extract_pdf_text(
        generate_renewal_offer_pdf(
            lease_id="lease-abc",
            jurisdiction="cantonment",
            current_end_date="2026-12-01",
            current_rent=100000,
            renewal_months=11,
            increment_pct=10.0,
            landlord=common_landlord,
            tenant=common_tenant,
            prop=common_prop,
        )
    )
    assert "11-Month Lease Renewal" in renewal_text
    assert "PKR 110,000" in renewal_text


# ---------------------------------------------------------------------------
# 5. End-to-End API Tests (Leases, Signed Upload, Notices, Compliance & Vault)
# ---------------------------------------------------------------------------
@pytest.fixture()
def phase4_env(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeSupabase, dict[str, str]]:
    """Spin up FastAPI TestClient wired to an in-memory FakeSupabase."""
    fake_db = FakeSupabase()
    test_settings = Settings(
        env="test",
        supabase_url="https://test.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )

    monkeypatch.setattr("app.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.lease_service.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.leases.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.compliance.get_supabase_admin", lambda: fake_db)

    ids = {
        "landlord_id": str(uuid.uuid4()),
        "tenant_id": str(uuid.uuid4()),
        "rival_tenant_id": str(uuid.uuid4()),
        "outsider_id": str(uuid.uuid4()),
        "property_id": str(uuid.uuid4()),
        "app_id": str(uuid.uuid4()),
        "rival_app_id": str(uuid.uuid4()),
    }

    fake_db.tables["profiles"].extend(
        [
            {
                "id": ids["landlord_id"],
                "full_name": "Tariq Mahmood",
                "father_or_husband_name": "Abdul Rehman",
                "phone": "+923001112222",
                "cnic": "37405-1111111-1",
                "permanent_address": "House 12, Rawalpindi Cantt",
                "bank_name": "Meezan Bank",
                "iban": "PK36MEZN0002110101234567",
                "account_status": "active",
            },
            {
                "id": ids["tenant_id"],
                "full_name": "Usman Ali",
                # Intentionally omitted so M4 OCR backfill is verified!
                "father_or_husband_name": None,
                "phone": "+923215556666",
                "cnic": "61101-2222222-3",
                "permanent_address": None,
                "account_status": "active",
            },
            {
                "id": ids["rival_tenant_id"],
                "full_name": "Hamza Khan",
                "account_status": "active",
            },
            {
                "id": ids["outsider_id"],
                "full_name": "Outsider User",
                "account_status": "active",
            },
        ]
    )
    fake_db.tables["user_roles"].extend(
        [
            {"user_id": ids["landlord_id"], "role": "landlord"},
            {"user_id": ids["tenant_id"], "role": "tenant"},
            {"user_id": ids["rival_tenant_id"], "role": "tenant"},
            {"user_id": ids["outsider_id"], "role": "tenant"},
        ]
    )

    fake_db.tables["properties"].append(
        {
            "id": ids["property_id"],
            "owner_id": ids["landlord_id"],
            "title": "10 Marla Upper Portion — Rawalpindi Cantt",
            "property_type": "upper_portion",
            "status": "active",
            "city_id": 2,
            "area_id": 20,
            "jurisdiction": "cantonment",
            "street_address": "House 14, Street 6",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 115000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 2500,
            "electricity_meter": "separate",
            "gas_meter": "separate",
        }
    )

    guarantors = [
        {"name": "Bilal Hassan", "cnic": "37405-3333333-5", "phone": "+923331110000", "relation": "Brother"},
        {"name": "Salman Raza", "cnic": "37405-4444444-7", "phone": "+923342220000", "relation": "Colleague"},
    ]
    fake_db.tables["applications"].extend(
        [
            {
                "id": ids["app_id"],
                "property_id": ids["property_id"],
                "applicant_id": ids["tenant_id"],
                "status": "shortlisted",
                "occupancy_type": "family",
                "household_size": 4,
                "income_source": "salaried",
                "monthly_income": 380000,
                "move_in_date": "2026-01-31",
                "intended_months": 6,
                "guarantors": guarantors,
            },
            {
                "id": ids["rival_app_id"],
                "property_id": ids["property_id"],
                "applicant_id": ids["rival_tenant_id"],
                "status": "submitted",
                "occupancy_type": "family",
                "household_size": 3,
                "income_source": "salaried",
                "monthly_income": 300000,
                "move_in_date": "2026-02-01",
                "intended_months": 11,
                "guarantors": guarantors,
            },
        ]
    )

    # Verified M4 OCR extraction supplying father's name & permanent address
    fake_db.tables["tenant_verifications"].append(
        {
            "id": str(uuid.uuid4()),
            "application_id": ids["app_id"],
            "tenant_id": ids["tenant_id"],
            "document_type": "cnic_front",
            "status": "verified",
            "extracted_data": {
                "full_name": "Usman Ali",
                "father_or_husband_name": "Muhammad Akram (OCR)",
                "cnic_number": "61101-2222222-3",
                "permanent_address": "Chaklala Scheme III, Rawalpindi",
            },
        }
    )

    client = TestClient(create_app())
    return client, fake_db, ids


def test_full_lease_lifecycle_draft_activate_notices_compliance_and_vault(
    phase4_env: tuple[TestClient, FakeSupabase, dict[str, str]],
) -> None:
    """Exercise the complete Phase 4 backend flow across leases, compliance, notices, and vault."""
    client, db, ids = phase4_env
    landlord_hdr = {"Authorization": f"Bearer {_make_token(ids['landlord_id'])}"}
    tenant_hdr = {"Authorization": f"Bearer {_make_token(ids['tenant_id'])}"}
    outsider_hdr = {"Authorization": f"Bearer {_make_token(ids['outsider_id'])}"}

    # 1. Draft a 6-month lease (uses application's intended_months=6 and move_in_date=2026-01-31)
    create_res = client.post(
        "/api/v1/leases",
        headers=landlord_hdr,
        json={"application_id": ids["app_id"]},
    )
    assert create_res.status_code == 201, create_res.text
    lease = create_res.json()
    lease_id = lease["id"]

    assert lease["status"] == "draft"
    assert lease["jurisdiction"] == "cantonment"
    assert lease["duration_months"] == 6
    assert lease["end_date"] == "2026-07-31"
    assert lease["requires_sub_registrar"] is False
    assert lease["draft_pdf_url"] is not None
    assert lease["chat_room_id"] is not None
    # Verify M4 OCR backfill populated father's name onto tenant summary & PDF
    assert lease["tenant"]["father_or_husband_name"] == "Muhammad Akram (OCR)"
    draft_pdf_bytes = db.storage.from_("leases").objects[lease["draft_pdf_path"]]
    draft_text = _extract_pdf_text(draft_pdf_bytes)
    assert "6-Month Residential Lease Agreement" in draft_text
    assert "Muhammad Akram (OCR)" in draft_text
    assert "Cantonments Rent Restriction Act, 1963" in draft_text
    assert "kiraya" not in draft_text.lower()

    # Competing open application was automatically rejected
    rival = next(a for a in db.tables["applications"] if a["id"] == ids["rival_app_id"])
    assert rival["status"] == "rejected"

    # Cantonment checklist seeded (5 steps, no Sub-Registrar for 6-month term)
    assert len(lease["compliance_checklist"]) == 5
    assert [s["step_key"] for s in lease["compliance_checklist"]] == [
        "stamp_paper",
        "witness_signatures",
        "cantt_board_intimation",
        "police_verification",
        "move_in_meters",
    ]

    # 2. Outsider cannot inspect lease or vault
    assert client.get(f"/api/v1/leases/{lease_id}", headers=outsider_hdr).status_code == 403
    assert client.get(f"/api/v1/leases/{lease_id}/vault", headers=outsider_hdr).status_code == 403

    # Tenant CAN read the lease
    tenant_view = client.get(f"/api/v1/leases/{lease_id}", headers=tenant_hdr)
    assert tenant_view.status_code == 200
    assert tenant_view.json()["id"] == lease_id

    # 3. Tenant cannot upload signed lease (landlord role required -> 403)
    bad_role = client.post(
        f"/api/v1/leases/{lease_id}/upload-signed",
        headers=tenant_hdr,
        files={"file": ("signed.pdf", b"%PDF-1.4 dummy", "application/pdf")},
    )
    assert bad_role.status_code == 403

    # Non-PDF rejected with 422
    bad_file = client.post(
        f"/api/v1/leases/{lease_id}/upload-signed",
        headers=landlord_hdr,
        files={"file": ("photo.jpg", b"not-a-pdf", "image/jpeg")},
    )
    assert bad_file.status_code == 422

    # 4. Landlord uploads signed E-Stamp PDF -> activates lease, marks property occupied, creates 6 rent rows
    signed_res = client.post(
        f"/api/v1/leases/{lease_id}/upload-signed",
        headers=landlord_hdr,
        files={"file": ("signed_estamp.pdf", b"%PDF-1.4 signed lease bytes", "application/pdf")},
    )
    assert signed_res.status_code == 200, signed_res.text
    signed_body = signed_res.json()
    assert signed_body["rent_payments_generated"] == 6
    assert signed_body["ai_ingestion_queued"] is True
    assert signed_body["lease"]["status"] == "active"
    assert signed_body["lease"]["signed_pdf_url"] is not None
    assert len(db.tables["rent_payments"]) == 6
    prop_row = next(p for p in db.tables["properties"] if p["id"] == ids["property_id"])
    assert prop_row["status"] == "occupied"

    # 5. Generate all 3 notice types -> saved to vault + `notice_card` posted into chat_messages
    for notice_type in ("police_registration_sheet", "notice_to_vacate", "renewal_offer"):
        n_res = client.post(
            f"/api/v1/leases/{lease_id}/notices",
            headers=landlord_hdr,
            json={"notice_type": notice_type},
        )
        assert n_res.status_code == 201, n_res.text
        n_body = n_res.json()
        assert n_body["document"]["signed_url"] is not None
        assert n_body["chat_message_id"] is not None

    notice_cards = [m for m in db.tables["chat_messages"] if m["message_type"] == "notice_card"]
    assert len(notice_cards) == 3

    # 6. Compliance checklist: JSON toggle + multipart proof upload
    first_step_id = lease["compliance_checklist"][0]["id"]
    toggle_res = client.patch(
        f"/api/v1/compliance/{first_step_id}",
        headers=tenant_hdr,
        json={"is_completed": True},
    )
    assert toggle_res.status_code == 200
    assert toggle_res.json()["is_completed"] is True

    second_step_id = lease["compliance_checklist"][1]["id"]
    proof_res = client.patch(
        f"/api/v1/compliance/{second_step_id}",
        headers=landlord_hdr,
        data={"is_completed": "true"},
        files={"file": ("police_receipt.pdf", b"%PDF-1.4 receipt", "application/pdf")},
    )
    assert proof_res.status_code == 200, proof_res.text
    assert proof_res.json()["is_completed"] is True
    assert proof_res.json()["proof_document"]["signed_url"] is not None

    # Outsider blocked from updating compliance step
    assert (
        client.patch(
            f"/api/v1/compliance/{first_step_id}",
            headers=outsider_hdr,
            json={"is_completed": False},
        ).status_code
        == 403
    )

    # 7. Private Vault Manager: Upload, List, Delete
    v_up = client.post(
        f"/api/v1/leases/{lease_id}/vault",
        headers=tenant_hdr,
        data={"category": "utility_handover_photo", "title": "IESCO Move-In Meter"},
        files={"file": ("meter.jpg", b"\xff\xd8\xff\xe0meter", "image/jpeg")},
    )
    assert v_up.status_code == 201, v_up.text
    uploaded_doc_id = v_up.json()["id"]

    v_list = client.get(f"/api/v1/leases/{lease_id}/vault", headers=tenant_hdr)
    assert v_list.status_code == 200
    assert any(d["id"] == uploaded_doc_id for d in v_list.json())

    v_del = client.delete(
        f"/api/v1/leases/{lease_id}/vault/{uploaded_doc_id}",
        headers=tenant_hdr,
    )
    assert v_del.status_code == 200
    assert v_del.json()["deleted"] is True


def test_twelve_month_lease_seeds_sub_registrar_warning_and_12_rent_rows(
    phase4_env: tuple[TestClient, FakeSupabase, dict[str, str]],
) -> None:
    """Explicit 12-month lease adds Registration Act Sec. 17 step and 12 monthly rent rows."""
    client, db, ids = phase4_env
    landlord_hdr = {"Authorization": f"Bearer {_make_token(ids['landlord_id'])}"}

    create_res = client.post(
        "/api/v1/leases",
        headers=landlord_hdr,
        json={"application_id": ids["app_id"], "duration_months": 12, "start_date": "2026-03-01"},
    )
    assert create_res.status_code == 201
    lease = create_res.json()
    assert lease["duration_months"] == 12
    assert lease["requires_sub_registrar"] is True
    assert any(
        s["step_key"] == "sub_registrar_registration"
        for s in lease["compliance_checklist"]
    )

    signed_res = client.post(
        f"/api/v1/leases/{lease['id']}/upload-signed",
        headers=landlord_hdr,
        files={"file": ("signed_12m.pdf", b"%PDF-1.4 12-month lease", "application/pdf")},
    )
    assert signed_res.status_code == 200
    assert signed_res.json()["rent_payments_generated"] == 12
    assert len(db.tables["rent_payments"]) == 12


# ---------------------------------------------------------------------------
# 6. Phase 8A Parameterized Tests: Serverless-Safe Signed Lease AI Ingestion
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("env_name", "defer_ai", "expected_queued"),
    [
        ("development", False, True),
        ("test", False, True),
        ("production", False, False),
        ("PRODUCTION", False, False),
        ("development", True, False),
        ("test", True, False),
        ("production", True, False),
    ],
)
def test_should_queue_ai_background_matrix(
    env_name: str,
    defer_ai: bool,
    expected_queued: bool,
) -> None:
    """Production and explicit defer_ai skip post-response BackgroundTasks."""
    assert should_queue_ai_background(env=env_name, defer_ai=defer_ai) is expected_queued


@pytest.mark.parametrize(
    ("env_name", "query_string", "expected_queued"),
    [
        ("production", "", False),
        ("development", "?defer_ai=true", False),
        ("development", "", True),
    ],
)
def test_upload_signed_lease_serverless_ai_flag(
    phase4_env: tuple[TestClient, FakeSupabase, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
    env_name: str,
    query_string: str,
    expected_queued: bool,
) -> None:
    """Signed upload atomically activates lease and only queues BackgroundTasks when safe."""
    client, db, ids = phase4_env
    landlord_hdr = {"Authorization": f"Bearer {_make_token(ids['landlord_id'])}"}

    override_settings = Settings(
        env=env_name,
        supabase_url="https://test.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.services.lease_service.get_settings", lambda: override_settings)

    hook_calls: list[str] = []
    monkeypatch.setattr(
        "app.services.lease_service.trigger_lease_ai_ingestion_hook",
        lambda lease_id: hook_calls.append(lease_id),
    )

    create_res = client.post(
        "/api/v1/leases",
        headers=landlord_hdr,
        json={"application_id": ids["app_id"], "duration_months": 3, "start_date": "2026-04-01"},
    )
    assert create_res.status_code == 201
    lease_id = create_res.json()["id"]

    signed_res = client.post(
        f"/api/v1/leases/{lease_id}/upload-signed{query_string}",
        headers=landlord_hdr,
        files={"file": ("signed_3m.pdf", b"%PDF-1.4 serverless test", "application/pdf")},
    )
    assert signed_res.status_code == 200, signed_res.text
    body = signed_res.json()
    assert body["lease"]["status"] == "active"
    assert body["rent_payments_generated"] == 3
    assert body["ai_ingestion_queued"] is expected_queued
    assert len(hook_calls) == (1 if expected_queued else 0)
    prop_row = next(p for p in db.tables["properties"] if p["id"] == ids["property_id"])
    assert prop_row["status"] == "occupied"


def test_inclusive_lease_duration_and_compliance_canonical_order() -> None:
    """Inclusive 11-month term (Sep 1 -> Jul 31) equals 11 months and checklist sorts canonically."""
    from app.services.compliance_service import hydrate_compliance_steps

    assert compute_duration_months(date(2026, 9, 1), date(2027, 7, 31)) == 11
    assert compute_duration_months(date(2026, 9, 1), date(2027, 8, 1)) == 11

    # Simulate scrambled Postgres MVCC row order (after partial step updates)
    scrambled = [
        {"id": "5", "lease_id": "l1", "jurisdiction": "islamabad", "step_key": "move_in_meters", "title": "Meters", "is_completed": False},
        {"id": "2", "lease_id": "l1", "jurisdiction": "islamabad", "step_key": "ict_rent_controller", "title": "Rent Controller", "is_completed": False},
        {"id": "1", "lease_id": "l1", "jurisdiction": "islamabad", "step_key": "stamp_paper", "title": "Stamp Paper", "is_completed": True},
        {"id": "4", "lease_id": "l1", "jurisdiction": "islamabad", "step_key": "ict_police_verification", "title": "Police", "is_completed": False},
        {"id": "3", "lease_id": "l1", "jurisdiction": "islamabad", "step_key": "witness_signatures", "title": "Witnesses", "is_completed": True},
    ]
    ordered = hydrate_compliance_steps(FakeSupabase(), scrambled)
    assert [s.step_key for s in ordered] == [
        "stamp_paper",
        "witness_signatures",
        "ict_rent_controller",
        "ict_police_verification",
        "move_in_meters",
    ]
