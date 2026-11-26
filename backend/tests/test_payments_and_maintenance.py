"""
Rentillect — Parameterized Rent Ledger, Handover, Settlement & Maintenance Agent Tests
(Phase 6 / Milestone M6)

Verifies:
  1. Parameterized Security Deposit Settlement calculator edge cases (zero deductions,
     partial deductions, exact match, deductions exceeding deposit clamped at PKR 0
     with shortfall tracking).
  2. Parameterized Rent Payment state machine transitions (`unpaid`/`overdue` ->
     `pending_verification` -> `paid`/`unpaid`) and conflict rejection.
  3. Parameterized Maintenance Agent sector-aware vendor ranking (`service_areas`
     priority -> `rating DESC` -> `visit_fee_pkr ASC`, excluding unavailable vendors)
     and responsibility-to-deduction sync rules.
  4. Full API lifecycle:
     - Tenant IBFT proof upload -> Landlord verify -> Official Statutory Rent Receipt
       PDF verified via PyMuPDF + `payment_card` in Chat.
     - Landlord reject slip with reason -> returns to `unpaid`.
     - Move-In & Move-Out utility meter handovers + consumption deltas + counter-party
       confirmation (and self-confirmation blocked with 403).
     - Chained Lease Renewal (`parent_lease_id`, rent escalation, compliance seed).
     - Autonomous Maintenance Agent: Roman Urdu complaint ("ceiling se pani tapak raha hai")
       -> cross-module `match_lease_clauses` + `retrieve_statutes` + Gemini forced JSON
       -> sector technician match -> 1-click Landlord approve -> completion + automatic
       tenant-liable deduction sync into Move-Out Security Settlement & Statement PDF.
     - Tenant accept / escalate settlement to Admin `disputes` + Landlord settle.
     - Zero-fake-fallback 503 enforcement when Modal/Gemini are unavailable.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any
import uuid

import jwt
import pymupdf
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models.lease_ai import RetrievedLawProvision
from app.models.maintenance import MaintenanceTriageResult
from app.services.maintenance_agent import rank_vendors, should_deduct_from_security
from app.services.modal_client import ModalMLUnavailableError
from app.services.payment_service import (
    compute_settlement_totals,
    validate_payment_transition,
)

TEST_JWT_SECRET = "rentillect-phase6-unit-test-secret-32b"


# ---------------------------------------------------------------------------
# In-Memory Fake Supabase (Tables + Multi-Bucket Private Storage + RPCs)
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
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None

    def select(self, *_args: Any, **_kwargs: Any) -> FakeQuery:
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
            kept, deleted = [], []
            for row in rows:
                (deleted if self._matches(row) else kept).append(row)
            self._db.tables[self._table] = kept
            return SimpleNamespace(data=deleted, count=len(deleted))

        matched = [dict(r) for r in rows if self._matches(r)]
        for col, desc in reversed(self._orders):
            matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
        if self._limit is not None:
            matched = matched[: self._limit]
        return SimpleNamespace(data=matched, count=len(matched))


class FakeRpcCall:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self._data = data

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(data=list(self._data))


class FakeSupabase:
    def __init__(self) -> None:
        self.storage = FakeStorage()
        self.rpc_handlers: dict[str, list[dict[str, Any]]] = {}
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [],
            "user_roles": [],
            "cities": [{"id": 1, "name": "Islamabad"}, {"id": 2, "name": "Rawalpindi"}],
            "areas": [
                {"id": 10, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad"},
                {"id": 20, "city_id": 2, "name": "Rawalpindi Cantt", "jurisdiction": "cantonment"},
            ],
            "properties": [],
            "property_images": [],
            "applications": [],
            "leases": [],
            "compliance_checklists": [],
            "vault_documents": [],
            "rent_payments": [],
            "utility_handovers": [],
            "security_settlements": [],
            "vendors": [],
            "maintenance_tickets": [],
            "chat_rooms": [],
            "chat_messages": [],
            "disputes": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)

    def rpc(self, fn_name: str, params: dict[str, Any]) -> FakeRpcCall:  # noqa: ARG002
        return FakeRpcCall(self.rpc_handlers.get(fn_name, []))


def _make_token(user_id: str, email: str = "user@rentillect.pk") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "aud": "authenticated",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


# ---------------------------------------------------------------------------
# 1. Parameterized Unit Tests: Security Settlement Edge Cases
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "held,unpaid,utility,maint,others,expected_total,expected_refund,expected_shortfall",
    [
        # Zero deductions -> full deposit refunded
        (230_000, 0, 0, 0, [], 0, 230_000, 0),
        # Partial deductions across all buckets
        (
            230_000,
            115_000,
            8_500,
            4_500,
            [{"reason": "Broken bedroom door lock", "amount": 2_000}],
            130_000,
            100_000,
            0,
        ),
        # Exact match -> net refundable is 0, shortfall is 0
        (100_000, 80_000, 12_000, 8_000, [], 100_000, 0, 0),
        # Deductions exceeding held deposit -> clamped strictly at 0 with shortfall recorded
        (
            150_000,
            115_000,
            25_000,
            18_000,
            [{"reason": "Wall repainting", "amount": 12_000}],
            170_000,
            0,
            20_000,
        ),
        # Zero held deposit with deductions
        (0, 50_000, 5_000, 0, [], 55_000, 0, 55_000),
    ],
)
def test_compute_settlement_totals_parameterized(
    held: float,
    unpaid: float,
    utility: float,
    maint: float,
    others: list[dict[str, Any]],
    expected_total: float,
    expected_refund: float,
    expected_shortfall: float,
) -> None:
    res = compute_settlement_totals(
        held_deposit=held,
        unpaid_rent=unpaid,
        utility_dues=utility,
        maintenance_deduction=maint,
        other_deductions=others,
    )
    assert res["total_deductions"] == expected_total
    assert res["net_refundable"] == expected_refund
    assert res["shortfall_amount"] == expected_shortfall


# ---------------------------------------------------------------------------
# 2. Parameterized Unit Tests: Rent Payment State Transitions
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "current_status,action,expected_next",
    [
        ("unpaid", "submit_proof", "pending_verification"),
        ("overdue", "submit_proof", "pending_verification"),
        ("pending_verification", "approve", "paid"),
        ("pending_verification", "reject", "unpaid"),
        ("paid", "submit_proof", None),
        ("pending_verification", "submit_proof", None),
        ("unpaid", "approve", None),
        ("paid", "reject", None),
        ("waived", "submit_proof", None),
    ],
)
def test_payment_state_transitions_parameterized(
    current_status: str,
    action: str,
    expected_next: str | None,
) -> None:
    if expected_next is None:
        with pytest.raises(HTTPException) as exc:
            validate_payment_transition(current_status, action)
        assert exc.value.status_code == 409
    else:
        assert validate_payment_transition(current_status, action) == expected_next


# ---------------------------------------------------------------------------
# 3. Parameterized Unit Tests: Vendor Ranking & Security Deduction Sync
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "area_name,expected_first_name,expected_serves_area",
    [
        ("E-11", "Pak Waterproofing E-11", True),
        ("e-11", "Pak Waterproofing E-11", True),
        ("F-10", "Margalla Seepage Shield", True),
        ("G-13", "Margalla Seepage Shield", False),  # Neither serves G-13 -> highest rating wins
    ],
)
def test_rank_vendors_prioritizes_sector_then_rating(
    area_name: str,
    expected_first_name: str,
    expected_serves_area: bool,
) -> None:
    vendors = [
        {
            "id": "v1",
            "name": "Margalla Seepage Shield",
            "phone": "+923001110001",
            "specialty": "structural_seepage",
            "city_id": 1,
            "service_areas": ["F-10", "F-11"],
            "visit_fee_pkr": 1500,
            "rating": 4.9,
            "is_available": True,
        },
        {
            "id": "v2",
            "name": "Pak Waterproofing E-11",
            "phone": "+923001110002",
            "specialty": "structural_seepage",
            "city_id": 1,
            "service_areas": ["E-11", "D-12"],
            "visit_fee_pkr": 1200,
            "rating": 4.6,
            "is_available": True,
        },
        {
            "id": "v3",
            "name": "Offline Techs",
            "phone": "+923001110003",
            "specialty": "structural_seepage",
            "city_id": 1,
            "service_areas": ["E-11"],
            "visit_fee_pkr": 500,
            "rating": 5.0,
            "is_available": False,
        },
    ]
    ranked = rank_vendors(vendors, area_name=area_name, specialty="structural_seepage", top_k=3)
    assert len(ranked) == 2  # Unavailable vendor excluded
    assert ranked[0].name == expected_first_name
    assert ranked[0].serves_property_area is expected_serves_area


@pytest.mark.parametrize(
    "responsibility,explicit_flag,expected",
    [
        ("tenant", None, True),
        ("landlord", None, False),
        ("shared", None, False),
        ("tenant", False, False),
        ("landlord", True, True),
        ("shared", True, True),
    ],
)
def test_should_deduct_from_security_parameterized(
    responsibility: str,
    explicit_flag: bool | None,
    expected: bool,
) -> None:
    assert (
        should_deduct_from_security(
            responsibility=responsibility,
            explicit_flag=explicit_flag,
        )
        is expected
    )


# ---------------------------------------------------------------------------
# 4. Fixture: Seeded Active Lease with Rent Schedule & Vendors
# ---------------------------------------------------------------------------
@pytest.fixture()
def phase6_env(monkeypatch: pytest.MonkeyPatch):
    fake_db = FakeSupabase()
    settings = Settings(
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role-key",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )

    monkeypatch.setattr("app.dependencies.get_settings", lambda: settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.payments.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.maintenance.get_supabase_admin", lambda: fake_db)

    landlord_id = str(uuid.uuid4())
    tenant_id = str(uuid.uuid4())
    outsider_id = str(uuid.uuid4())
    prop_id = str(uuid.uuid4())
    lease_id = str(uuid.uuid4())
    pay_1_id = str(uuid.uuid4())
    pay_2_id = str(uuid.uuid4())
    vendor_e11_id = str(uuid.uuid4())
    vendor_f10_id = str(uuid.uuid4())
    vendor_plumb_id = str(uuid.uuid4())

    fake_db.tables["profiles"].extend(
        [
            {
                "id": landlord_id,
                "full_name": "Tariq Mahmood",
                "father_or_husband_name": "Abdul Rashid",
                "phone": "+923001234567",
                "cnic": "61101-1111111-1",
                "permanent_address": "House 14, Street 6, E-11/2, Islamabad",
                "bank_name": "Meezan Bank",
                "iban": "PK36MEZN0002130104567890",
                "account_status": "active",
            },
            {
                "id": tenant_id,
                "full_name": "Ahsan Raza",
                "father_or_husband_name": "Muhammad Saleem",
                "phone": "+923219876543",
                "cnic": "61101-2222222-3",
                "permanent_address": "Flat 4B, Sector G-10/4, Islamabad",
                "account_status": "active",
            },
            {
                "id": outsider_id,
                "full_name": "Stranger User",
                "account_status": "active",
            },
        ]
    )
    fake_db.tables["user_roles"].extend(
        [
            {"user_id": landlord_id, "role": "landlord"},
            {"user_id": tenant_id, "role": "tenant"},
            {"user_id": outsider_id, "role": "tenant"},
            {"user_id": outsider_id, "role": "landlord"},
        ]
    )
    fake_db.tables["properties"].append(
        {
            "id": prop_id,
            "owner_id": landlord_id,
            "title": "10 Marla Upper Portion E-11/3",
            "property_type": "upper_portion",
            "status": "occupied",
            "city_id": 1,
            "area_id": 10,
            "jurisdiction": "islamabad",
            "street_address": "House 22, Street 8, E-11/3",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 115_000,
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "society_maintenance_fee": 3500,
        }
    )
    fake_db.tables["leases"].append(
        {
            "id": lease_id,
            "property_id": prop_id,
            "application_id": None,
            "landlord_id": landlord_id,
            "tenant_id": tenant_id,
            "parent_lease_id": None,
            "jurisdiction": "islamabad",
            "status": "active",
            "start_date": "2026-01-01",
            "end_date": "2026-12-01",
            "monthly_rent": 115_000,
            "security_deposit": 230_000,
            "advance_rent": 115_000,
            "annual_increment_pct": 10.0,
            "payment_due_day": 5,
            "notice_period_days": 30,
        }
    )
    fake_db.tables["rent_payments"].extend(
        [
            {
                "id": pay_1_id,
                "lease_id": lease_id,
                "period_month": 1,
                "period_year": 2026,
                "due_date": "2026-01-05",
                "amount": 115_000,
                "status": "unpaid",
            },
            {
                "id": pay_2_id,
                "lease_id": lease_id,
                "period_month": 2,
                "period_year": 2026,
                "due_date": "2026-02-05",
                "amount": 115_000,
                "status": "unpaid",
            },
        ]
    )
    fake_db.tables["vendors"].extend(
        [
            {
                "id": vendor_e11_id,
                "name": "Pak Waterproofing & Seepage Care",
                "phone": "+923005110104",
                "specialty": "structural_seepage",
                "city_id": 1,
                "service_areas": ["E-11", "G-11", "I-10"],
                "visit_fee_pkr": 1500,
                "rating": 4.6,
                "is_available": True,
            },
            {
                "id": vendor_f10_id,
                "name": "Capital Roof Shield",
                "phone": "+923005110199",
                "specialty": "structural_seepage",
                "city_id": 1,
                "service_areas": ["F-6", "F-7"],
                "visit_fee_pkr": 1800,
                "rating": 4.9,
                "is_available": True,
            },
            {
                "id": vendor_plumb_id,
                "name": "Ustad Tariq Plumbing Works",
                "phone": "+923005110101",
                "specialty": "plumbing",
                "city_id": 1,
                "service_areas": ["E-11", "F-10", "F-11"],
                "visit_fee_pkr": 1000,
                "rating": 4.8,
                "is_available": True,
            },
        ]
    )

    client = TestClient(create_app())
    return SimpleNamespace(
        client=client,
        db=fake_db,
        landlord_id=landlord_id,
        tenant_id=tenant_id,
        outsider_id=outsider_id,
        landlord_headers={"Authorization": f"Bearer {_make_token(landlord_id)}"},
        tenant_headers={"Authorization": f"Bearer {_make_token(tenant_id)}"},
        outsider_headers={"Authorization": f"Bearer {_make_token(outsider_id)}"},
        lease_id=lease_id,
        pay_1_id=pay_1_id,
        pay_2_id=pay_2_id,
        vendor_e11_id=vendor_e11_id,
        vendor_plumb_id=vendor_plumb_id,
    )


# ---------------------------------------------------------------------------
# 5. End-to-End API Tests: Rent Ledger, Receipts, Handovers & Renewal
# ---------------------------------------------------------------------------
def test_rent_proof_verify_generates_statutory_receipt_and_reject_flow(phase6_env) -> None:
    env = phase6_env

    # Outsider is blocked from viewing ledger
    r_unauth = env.client.get(
        f"/api/v1/leases/{env.lease_id}/payments", headers=env.outsider_headers
    )
    assert r_unauth.status_code == 403

    # Tenant uploads IBFT slip for Month 1
    r_submit = env.client.post(
        f"/api/v1/payments/{env.pay_1_id}/submit-proof",
        headers=env.tenant_headers,
        data={
            "payment_method": "ibft",
            "transaction_ref": "IBFT-MZN-994821",
            "notes": "Paid from Meezan mobile app",
        },
        files={"file": ("ibft_jan.jpg", b"\xff\xd8\xff\xe0fake-jpeg-bytes", "image/jpeg")},
    )
    assert r_submit.status_code == 200
    body = r_submit.json()
    assert body["status"] == "pending_verification"
    assert body["transaction_ref"] == "IBFT-MZN-994821"
    assert body["proof_slip_url"] is not None

    # Landlord verifies Month 1 -> Official Statutory Rent Receipt PDF generated
    r_verify = env.client.post(
        f"/api/v1/payments/{env.pay_1_id}/verify",
        headers=env.landlord_headers,
        json={"action": "approve", "notes": "Credited in Meezan statement"},
    )
    assert r_verify.status_code == 200
    v_body = r_verify.json()
    assert v_body["payment"]["status"] == "paid"
    assert v_body["receipt_document_id"] is not None
    assert v_body["receipt_pdf_url"] is not None

    # Inspect stored PDF text via PyMuPDF
    receipt_doc = next(
        d for d in env.db.tables["vault_documents"] if d["id"] == v_body["receipt_document_id"]
    )
    pdf_bytes = env.db.storage.from_("vault").objects[receipt_doc["storage_path"]]
    pdf_text = _extract_pdf_text(pdf_bytes)
    assert "OFFICIAL STATUTORY RENT RECEIPT" in pdf_text
    assert "IBFT-MZN-994821" in pdf_text
    assert "PKR 115,000" in pdf_text
    assert "Islamabad Rent Restriction Ordinance, 2001" in pdf_text
    assert "kiraya" not in pdf_text.lower()

    # Tenant submits Month 2 -> Landlord rejects -> returns to unpaid
    r_submit_2 = env.client.post(
        f"/api/v1/payments/{env.pay_2_id}/submit-proof",
        headers=env.tenant_headers,
        data={"payment_method": "raast", "transaction_ref": "RAAST-WRONG-01"},
        files={"file": ("raast_feb.png", b"\x89PNG\r\n\x1a\nfake-png", "image/png")},
    )
    assert r_submit_2.status_code == 200

    r_reject = env.client.post(
        f"/api/v1/payments/{env.pay_2_id}/verify",
        headers=env.landlord_headers,
        json={"action": "reject", "notes": "Slip screenshot is cropped; reference unreadable."},
    )
    assert r_reject.status_code == 200
    assert r_reject.json()["payment"]["status"] == "unpaid"

    # Ledger summary reflects 1 paid (115k) and 1 unpaid (115k)
    r_ledger = env.client.get(
        f"/api/v1/leases/{env.lease_id}/payments", headers=env.landlord_headers
    )
    assert r_ledger.status_code == 200
    ledger = r_ledger.json()
    assert ledger["paid_count"] == 1
    assert ledger["total_paid"] == 115_000
    assert ledger["total_unpaid"] == 115_000
    assert any(m["message_type"] == "payment_card" for m in env.db.tables["chat_messages"])


def test_utility_handover_deltas_and_counterparty_confirmation(phase6_env) -> None:
    env = phase6_env

    # Landlord records Move-In readings
    r_in = env.client.post(
        f"/api/v1/leases/{env.lease_id}/handovers",
        headers=env.landlord_headers,
        data={
            "handover_type": "move_in",
            "electricity_meter_reading": "14200",
            "gas_meter_reading": "3850",
            "pending_utility_dues": "0",
            "property_condition_notes": "Fresh paint, all fans working.",
        },
        files={"electricity_photo": ("iesco_in.jpg", b"\xff\xd8\xff\xe0meter", "image/jpeg")},
    )
    assert r_in.status_code == 201
    move_in_id = r_in.json()["id"]
    assert r_in.json()["electricity_photo_url"] is not None

    # Landlord cannot self-confirm
    r_self = env.client.patch(
        f"/api/v1/handovers/{move_in_id}/confirm", headers=env.landlord_headers
    )
    assert r_self.status_code == 403

    # Tenant confirms Move-In readings
    r_confirm = env.client.patch(
        f"/api/v1/handovers/{move_in_id}/confirm", headers=env.tenant_headers
    )
    assert r_confirm.status_code == 200
    assert r_confirm.json()["confirmed_by"] == env.tenant_id

    # Tenant records Move-Out readings with pending IESCO dues
    r_out = env.client.post(
        f"/api/v1/leases/{env.lease_id}/handovers",
        headers=env.tenant_headers,
        data={
            "handover_type": "move_out",
            "electricity_meter_reading": "15950",
            "gas_meter_reading": "4100",
            "pending_utility_dues": "9500",
            "property_condition_notes": "Keys handed over.",
        },
    )
    assert r_out.status_code == 201

    # Handovers endpoint computes consumption deltas cleanly
    r_list = env.client.get(
        f"/api/v1/leases/{env.lease_id}/handovers", headers=env.landlord_headers
    )
    assert r_list.status_code == 200
    data = r_list.json()
    assert data["electricity_units_consumed"] == 1750.0
    assert data["gas_units_consumed"] == 250.0
    assert data["move_out"]["pending_utility_dues"] == 9500.0


def test_lease_renewal_chains_parent_and_escalates_rent(phase6_env) -> None:
    env = phase6_env

    r_renew = env.client.post(
        f"/api/v1/leases/{env.lease_id}/renew",
        headers=env.landlord_headers,
        json={"duration_months": 11, "annual_increment_pct": 10.0},
    )
    assert r_renew.status_code == 201
    new_lease = r_renew.json()
    assert new_lease["parent_lease_id"] == env.lease_id
    assert new_lease["monthly_rent"] == 126_500.0  # 115,000 * 1.10
    assert new_lease["duration_months"] == 11
    assert new_lease["status"] == "draft"
    assert len(new_lease["compliance_checklist"]) >= 4

    # Parent lease marked renewed
    old = next(l for l in env.db.tables["leases"] if l["id"] == env.lease_id)
    assert old["status"] == "renewed"


# ---------------------------------------------------------------------------
# 6. End-to-End API Tests: Autonomous Maintenance Agent -> M7 Settlement Sync
# ---------------------------------------------------------------------------
def test_maintenance_agent_roman_urdu_triage_and_security_settlement_sync(
    phase6_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = phase6_env

    # Wire mock Modal `/embed`, `match_lease_clauses`, `retrieve_statutes`, and Gemini structured JSON
    env.db.rpc_handlers["match_lease_clauses"] = [
        {
            "id": str(uuid.uuid4()),
            "clause_index": 6,
            "clause_heading": "Repairs and Structural Maintenance",
            "page_number": 2,
            "anonymized_text": (
                "Major structural, roof seepage, and concealed plumbing defects remain "
                "the Landlord's responsibility; tenant-caused breakage is the Tenant's responsibility."
            ),
            "similarity": 0.92,
        }
    ]

    monkeypatch.setattr(
        "app.services.maintenance_agent.embed_texts",
        lambda texts, mode="query": [[0.1] * 768 for _ in texts],
    )
    monkeypatch.setattr(
        "app.services.maintenance_agent.retrieve_statutes",
        lambda query, jurisdiction, stage1_k=10, top_k=2: [
            RetrievedLawProvision(
                id=101,
                jurisdiction="islamabad",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 12",
                title="Landlord duty for structural repairs",
                category="maintenance",
                content="The landlord shall keep the premises in good structural and wind-and-water-tight repair.",
                is_precedent=False,
                similarity=0.89,
                rerank_score=0.95,
            )
        ],
    )

    triage_queue = [
        MaintenanceTriageResult(
            category="structural_seepage",
            urgency="high",
            responsibility="landlord",
            responsibility_reasoning=(
                "Clause 6 of the lease and Islamabad Rent Restriction Ordinance, 2001 Section 12 "
                "assign ceiling/roof water seepage repairs to the Landlord."
            ),
            estimated_cost_min=6000,
            estimated_cost_max=14000,
            approval_draft=(
                "Dear Landlord, your tenant reported ceiling water seepage in the E-11/3 upper portion. "
                "Under Clause 6 & IRRO 2001 Sec. 12 this is a landlord structural repair (est. PKR 6,000–14,000)."
            ),
        ),
        MaintenanceTriageResult(
            category="plumbing",
            urgency="medium",
            responsibility="tenant",
            responsibility_reasoning=(
                "Clause 6 assigns tenant-damaged bathroom tap fittings and consumables to the Tenant."
            ),
            estimated_cost_min=2000,
            estimated_cost_max=4500,
            approval_draft=(
                "Dear Landlord, tenant reported a broken sink mixer tap. Under Clause 6 this is a "
                "tenant-liable minor repair (est. PKR 2,000–4,500)."
            ),
        ),
    ]

    def fake_gemini(*_args: Any, **_kwargs: Any):
        parsed = triage_queue.pop(0)
        return SimpleNamespace(text=parsed.model_dump_json(), parsed=parsed), "gemini-3.5-flash-lite"

    monkeypatch.setattr(
        "app.services.maintenance_agent.generate_content_with_fallback",
        fake_gemini,
    )

    # Ticket 1: Roman Urdu ceiling seepage complaint -> Landlord-liable, E-11 vendor recommended
    r_t1 = env.client.post(
        f"/api/v1/leases/{env.lease_id}/tickets",
        headers=env.tenant_headers,
        data={"description": "Master bedroom ki ceiling se pani tapak raha hai barish ke baad."},
        files=[("photos", ("seepage.jpg", b"\xff\xd8\xff\xe0img", "image/jpeg"))],
    )
    assert r_t1.status_code == 201
    t1 = r_t1.json()
    assert t1["category"] == "structural_seepage"
    assert t1["responsibility"] == "landlord"
    assert t1["status"] == "awaiting_approval"
    assert t1["recommended_vendor"]["id"] == env.vendor_e11_id
    assert t1["recommended_vendor"]["serves_property_area"] is True
    assert len(t1["cited_clauses"]) == 1
    assert len(t1["cited_statutes"]) == 1
    assert len(t1["photo_urls"]) == 1

    # Landlord approves Ticket 1 in 1 click (uses recommended vendor)
    r_app1 = env.client.patch(
        f"/api/v1/tickets/{t1['id']}/decision",
        headers=env.landlord_headers,
        json={"action": "approve"},
    )
    assert r_app1.status_code == 200
    assert r_app1.json()["status"] == "approved"
    assert r_app1.json()["assigned_vendor_id"] == env.vendor_e11_id

    # Complete Ticket 1 (landlord-liable -> deduct_from_security defaults False)
    r_comp1 = env.client.patch(
        f"/api/v1/tickets/{t1['id']}/decision",
        headers=env.landlord_headers,
        json={"action": "complete", "actual_cost": 9500},
    )
    assert r_comp1.status_code == 200
    assert r_comp1.json()["deduct_from_security"] is False

    # Ticket 2: Tenant-liable minor plumbing repair
    r_t2 = env.client.post(
        f"/api/v1/leases/{env.lease_id}/tickets",
        headers=env.tenant_headers,
        data={"description": "Washroom sink mixer tap handle toot gaya hai."},
    )
    assert r_t2.status_code == 201
    t2 = r_t2.json()
    assert t2["responsibility"] == "tenant"

    # Landlord approves -> starts work -> completes (auto-sets deduct_from_security=True!)
    assert (
        env.client.patch(
            f"/api/v1/tickets/{t2['id']}/decision",
            headers=env.landlord_headers,
            json={"action": "approve"},
        ).status_code
        == 200
    )
    assert (
        env.client.patch(
            f"/api/v1/tickets/{t2['id']}/decision",
            headers=env.landlord_headers,
            json={"action": "start_work"},
        ).status_code
        == 200
    )
    r_comp2 = env.client.patch(
        f"/api/v1/tickets/{t2['id']}/decision",
        headers=env.landlord_headers,
        json={"action": "complete", "actual_cost": 3500},
    )
    assert r_comp2.status_code == 200
    assert r_comp2.json()["deduct_from_security"] is True

    # Mark both rent rows paid so unpaid_rent = 0, add Move-Out utility dues = 6500
    for p in env.db.tables["rent_payments"]:
        p["status"] = "paid"
    env.db.tables["utility_handovers"].append(
        {
            "id": str(uuid.uuid4()),
            "lease_id": env.lease_id,
            "handover_type": "move_out",
            "electricity_meter_reading": 16000,
            "gas_meter_reading": 4200,
            "pending_utility_dues": 6500,
            "recorded_by": env.landlord_id,
        }
    )

    # Preview settlement -> auto-populates maintenance_deduction = 3500 (Ticket 1's 9500 excluded!)
    r_prev = env.client.get(
        f"/api/v1/leases/{env.lease_id}/settlement", headers=env.landlord_headers
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    assert prev["held_deposit"] == 230_000
    assert prev["unpaid_rent_deduction"] == 0
    assert prev["utility_dues_deduction"] == 6500
    assert prev["maintenance_deduction"] == 3500
    assert prev["net_refundable_preview"] == 220_000

    # Landlord proposes Settlement -> generates Settlement Statement PDF
    r_settle_create = env.client.post(
        f"/api/v1/leases/{env.lease_id}/settlement",
        headers=env.landlord_headers,
        json={
            "other_deductions": [{"reason": "Missing gate remote", "amount": 2000}],
            "status": "proposed",
        },
    )
    assert r_settle_create.status_code == 201
    settlement = r_settle_create.json()
    assert settlement["total_deductions"] == 12_000  # 6500 + 3500 + 2000
    assert settlement["net_refundable"] == 218_000
    assert settlement["settlement_pdf_url"] is not None

    # Verify Settlement PDF text via PyMuPDF
    pdf_doc = next(
        d for d in env.db.tables["vault_documents"] if d["id"] == settlement["settlement_pdf_id"]
    )
    pdf_text = _extract_pdf_text(env.db.storage.from_("vault").objects[pdf_doc["storage_path"]])
    assert "Security Deposit Settlement Statement" in pdf_text
    assert "PKR 218,000" in pdf_text
    assert "Missing gate remote" in pdf_text

    # Tenant escalates settlement to Admin Mediation -> creates disputes row with PDF attached
    r_esc = env.client.patch(
        f"/api/v1/settlements/{settlement['id']}/respond",
        headers=env.tenant_headers,
        json={
            "action": "escalate",
            "reason": "The gate remote was already broken at move-in; disputing PKR 2,000 deduction.",
        },
    )
    assert r_esc.status_code == 200
    assert r_esc.json()["dispute_id"] is not None
    assert len(env.db.tables["disputes"]) == 1
    assert env.db.tables["disputes"][0]["evidence_pdf_path"] == pdf_doc["storage_path"]

    # Tenant later accepts -> Landlord cannot settle while dispute is still open (409)
    r_acc = env.client.patch(
        f"/api/v1/settlements/{settlement['id']}/respond",
        headers=env.tenant_headers,
        json={"action": "accept"},
    )
    assert r_acc.status_code == 200
    assert r_acc.json()["status"] == "accepted"

    r_blocked = env.client.patch(
        f"/api/v1/settlements/{settlement['id']}/respond",
        headers=env.landlord_headers,
        json={"action": "settle"},
    )
    assert r_blocked.status_code == 409

    # Once Admin mediation resolves the dispute, Landlord can finalize settlement
    env.db.tables["disputes"][0]["status"] = "resolved"
    r_done = env.client.patch(
        f"/api/v1/settlements/{settlement['id']}/respond",
        headers=env.landlord_headers,
        json={"action": "settle"},
    )
    assert r_done.status_code == 200
    assert r_done.json()["status"] == "settled"
    assert r_done.json()["settled_at"] is not None


def test_maintenance_agent_returns_503_when_modal_unavailable(
    phase6_env,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Zero-Fake-Fallback check: Modal outage returns HTTP 503 cleanly."""
    env = phase6_env

    def fail_embed(*_args: Any, **_kwargs: Any):
        raise ModalMLUnavailableError("Modal endpoint unreachable")

    monkeypatch.setattr("app.services.maintenance_agent.embed_texts", fail_embed)

    resp = env.client.post(
        f"/api/v1/leases/{env.lease_id}/tickets",
        headers=env.tenant_headers,
        data={"description": "Kitchen geyser pilot light is not igniting."},
    )
    assert resp.status_code == 503
    assert "unavailable" in resp.json()["detail"].lower()


def test_mid_lease_settlement_excludes_future_rent_and_pending_verification(phase6_env) -> None:
    """Future scheduled rent months & pending_verification slips must NOT be deducted mid-lease."""
    env = phase6_env
    # Replace rent_payments with: 1 paid past, 1 pending_verification today/past, 2 future unpaid
    env.db.tables["rent_payments"][:] = [
        {
            "id": str(uuid.uuid4()),
            "lease_id": env.lease_id,
            "period_month": 9,
            "period_year": 2026,
            "due_date": "2026-09-05",
            "amount": 115_000,
            "status": "paid",
        },
        {
            "id": str(uuid.uuid4()),
            "lease_id": env.lease_id,
            "period_month": 10,
            "period_year": 2026,
            "due_date": "2026-10-05",
            "amount": 115_000,
            "status": "pending_verification",
        },
        {
            "id": str(uuid.uuid4()),
            "lease_id": env.lease_id,
            "period_month": 1,
            "period_year": 2099,
            "due_date": "2099-01-05",
            "amount": 115_000,
            "status": "unpaid",
        },
    ]

    r_prev = env.client.get(
        f"/api/v1/leases/{env.lease_id}/settlement", headers=env.tenant_headers
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    assert prev["unpaid_rent_deduction"] == 0
    assert prev["unpaid_periods_count"] == 0
    assert prev["net_refundable_preview"] == 230_000


def test_inclusive_lease_renewal_starts_next_day_without_overlap(phase6_env) -> None:
    """Renewing 2026-09-01..2027-07-31 must start on 2027-08-01 (no overlapping end date)."""
    env = phase6_env
    lease = next(l for l in env.db.tables["leases"] if l["id"] == env.lease_id)
    lease["start_date"] = "2026-09-01"
    lease["end_date"] = "2027-07-31"

    r_renew = env.client.post(
        f"/api/v1/leases/{env.lease_id}/renew",
        headers=env.landlord_headers,
        json={"duration_months": 11, "annual_increment_pct": 10.0},
    )
    assert r_renew.status_code == 201
    new_lease = r_renew.json()
    assert new_lease["start_date"] == "2027-08-01"
    assert new_lease["end_date"] == "2028-06-30"
    assert new_lease["duration_months"] == 11
