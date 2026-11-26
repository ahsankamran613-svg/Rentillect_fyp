"""
Rentillect — Parameterized Chat, Evidence PDF, Disputes & Admin Console Tests
(Phase 7 / Milestone M7)

Verifies:
  1. Parameterized chat room participant authorization (blocking non-participants
     and self-chat at both unit and API levels).
  2. Parameterized full-text search queries across English & Roman Urdu messages.
  3. Chronological Tenancy & Dispute Evidence PDF compilation (verified with PyMuPDF)
     covering Lease Summary, Compliance Checklist, Rent Ledger, Maintenance Log,
     and Timestamped Chat History.
  4. Dispute escalation access control and automatic Evidence PDF attachment.
  5. Parameterized Admin RBAC enforcement (`landlord`/`tenant` -> 403, `admin` -> 200/201)
     across all moderation, mediation, vendor catalog, and legal catalog routes.
  6. End-to-end Admin workflows: dispute resolution, user suspend/reinstate, listing
     delist, vendor CRUD -> immediate Module 8 availability, and statutory law CRUD
     with automatic Modal `/embed` sync + 503 enforcement on Modal outage.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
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
from app.services.chat_service import assert_room_participant, validate_room_parties
from app.services.modal_client import ModalMLUnavailableError

TEST_JWT_SECRET = "rentillect-phase7-unit-test-secret-32b"


# ---------------------------------------------------------------------------
# In-Memory Fake Supabase (Tables + Private Storage + Full-Text Search)
# ---------------------------------------------------------------------------
class FakeStorageBucket:
    def __init__(self, name: str) -> None:
        self.name = name
        self.objects: dict[str, bytes] = {}

    def upload(
        self,
        path: str,
        file: bytes,
        file_options: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> dict[str, Any]:
        self.objects[path] = file
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int) -> dict[str, str]:
        return {
            "signedURL": f"https://storage.rentillect.test/{self.name}/{path}?ttl={expires_in}"
        }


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

    def text_search(
        self,
        col: str,
        query: str,
        options: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> FakeQuery:
        terms = [t.strip().lower() for t in query.split() if t.strip()]

        def _fts_match(row: dict[str, Any]) -> bool:
            haystack = str(row.get(col) or "").lower()
            return all(term in haystack for term in terms)

        self._predicates.append(_fts_match)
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
            if self._table == "rental_law_provisions":
                next_id = max((int(r.get("id", 0)) for r in rows), default=0) + 1
                new_row.setdefault("id", next_id)
            else:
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


class FakeSupabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.storage = FakeStorage()

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _make_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def _auth_header(user_id: str, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(user_id, email)}"}


@pytest.fixture()
def seeded_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Create a seeded FakeSupabase with Landlord, Tenant, Outsider, Admin, Lease, and Room."""
    fake_sb = FakeSupabase()

    landlord_id = "11111111-1111-1111-1111-111111111111"
    tenant_id = "22222222-2222-2222-2222-222222222222"
    outsider_id = "33333333-3333-3333-3333-333333333333"
    admin_id = "44444444-4444-4444-4444-444444444444"
    property_id = "aaaa1111-aaaa-1111-aaaa-111111111111"
    lease_id = "bbbb2222-bbbb-2222-bbbb-222222222222"
    room_id = "cccc3333-cccc-3333-cccc-333333333333"
    dispute_id = "dddd4444-dddd-4444-dddd-444444444444"
    vendor_id = "eeee5555-eeee-5555-eeee-555555555555"

    fake_sb.tables["profiles"] = [
        {
            "id": landlord_id,
            "full_name": "Tariq Mahmood",
            "father_or_husband_name": "Abdul Rasheed",
            "phone": "+923001112233",
            "cnic": "37405-1112233-1",
            "permanent_address": "House 14, Street 6, Rawalpindi Cantt",
            "bank_name": "Meezan Bank",
            "iban": "PK36MEZN0002010101234567",
            "account_status": "active",
            "suspension_reason": None,
            "created_at": "2026-01-01T00:00:00Z",
        },
        {
            "id": tenant_id,
            "full_name": "Bilal Siddiqui",
            "father_or_husband_name": "Khalid Siddiqui",
            "phone": "+923215556677",
            "cnic": "61101-7778899-3",
            "permanent_address": "House 9, Sector G-10/2, Islamabad",
            "account_status": "active",
            "suspension_reason": None,
            "created_at": "2026-01-02T00:00:00Z",
        },
        {
            "id": outsider_id,
            "full_name": "Kamran Qureshi",
            "phone": "+923339998877",
            "cnic": "35202-4445566-9",
            "account_status": "active",
            "suspension_reason": None,
            "created_at": "2026-01-03T00:00:00Z",
        },
        {
            "id": admin_id,
            "full_name": "Amina Farooq (Admin)",
            "phone": "+923000000001",
            "account_status": "active",
            "suspension_reason": None,
            "created_at": "2026-01-01T00:00:00Z",
        },
    ]
    fake_sb.tables["user_roles"] = [
        {"user_id": landlord_id, "role": "landlord"},
        {"user_id": tenant_id, "role": "tenant"},
        {"user_id": outsider_id, "role": "tenant"},
        {"user_id": admin_id, "role": "admin"},
    ]
    fake_sb.tables["cities"] = [
        {"id": 1, "name": "Islamabad", "province": "ICT", "center_lat": 33.68, "center_lng": 73.04},
        {"id": 2, "name": "Rawalpindi", "province": "Punjab", "center_lat": 33.60, "center_lng": 73.06},
    ]
    fake_sb.tables["areas"] = [
        {"id": 10, "city_id": 2, "name": "Rawalpindi Cantt", "jurisdiction": "cantonment"},
        {"id": 11, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad"},
    ]
    fake_sb.tables["properties"] = [
        {
            "id": property_id,
            "owner_id": landlord_id,
            "title": "10 Marla Upper Portion in Rawalpindi Cantt",
            "property_type": "upper_portion",
            "status": "occupied",
            "city_id": 2,
            "area_id": 10,
            "jurisdiction": "cantonment",
            "street_address": "Street 4, Chaklala Road",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 115000,
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "society_maintenance_fee": 2500,
            "created_at": "2026-01-05T00:00:00Z",
        }
    ]
    fake_sb.tables["property_images"] = []
    fake_sb.tables["leases"] = [
        {
            "id": lease_id,
            "property_id": property_id,
            "landlord_id": landlord_id,
            "tenant_id": tenant_id,
            "jurisdiction": "cantonment",
            "status": "active",
            "start_date": "2026-02-01",
            "end_date": "2027-01-01",
            "monthly_rent": 115000,
            "security_deposit": 230000,
            "advance_rent": 115000,
            "annual_increment_pct": 10.0,
            "payment_due_day": 5,
            "notice_period_days": 30,
            "created_at": "2026-01-28T00:00:00Z",
        }
    ]
    fake_sb.tables["compliance_checklists"] = [
        {
            "id": "comp-1",
            "lease_id": lease_id,
            "step_key": "cantt_board_intimation",
            "title": "Cantonment Board Record Filing",
            "legal_reference": "Cantonments Rent Restriction Act, 1963",
            "is_completed": True,
            "completed_at": "2026-02-05T10:00:00Z",
        },
        {
            "id": "comp-2",
            "lease_id": lease_id,
            "step_key": "police_verification",
            "title": "Local Cantt Police Station Verification",
            "legal_reference": "Cantt Police Verification Directive",
            "is_completed": False,
            "completed_at": None,
        },
    ]
    fake_sb.tables["rent_payments"] = [
        {
            "id": "pay-1",
            "lease_id": lease_id,
            "period_month": 2,
            "period_year": 2026,
            "due_date": "2026-02-05",
            "amount": 115000,
            "status": "paid",
            "payment_method": "ibft",
            "transaction_ref": "IBFT-994821",
        }
    ]
    fake_sb.tables["maintenance_tickets"] = [
        {
            "id": "tkt-1",
            "lease_id": lease_id,
            "property_id": property_id,
            "reported_by": tenant_id,
            "description": "Bedroom ceiling seepage after monsoon rain",
            "category": "structural_seepage",
            "responsibility": "landlord",
            "status": "completed",
            "actual_cost": 8500,
            "deduct_from_security": False,
            "created_at": "2026-03-10T09:00:00Z",
        }
    ]
    fake_sb.tables["chat_rooms"] = [
        {
            "id": room_id,
            "property_id": property_id,
            "lease_id": lease_id,
            "landlord_id": landlord_id,
            "tenant_id": tenant_id,
            "last_message_at": "2026-03-11T12:00:00Z",
            "created_at": "2026-01-28T00:00:00Z",
        }
    ]
    fake_sb.tables["chat_messages"] = [
        {
            "id": "msg-1",
            "room_id": room_id,
            "sender_id": tenant_id,
            "message_type": "text",
            "content": "Assalam-o-Alaikum, I uploaded the IBFT receipt for February rent.",
            "is_read": False,
            "created_at": "2026-02-04T09:00:00Z",
        },
        {
            "id": "msg-2",
            "room_id": room_id,
            "sender_id": tenant_id,
            "message_type": "text",
            "content": "Master bedroom ceiling se seepage aa rahi hai and bijli meter reading is 4410.",
            "is_read": False,
            "created_at": "2026-03-10T10:30:00Z",
        },
        {
            "id": "msg-3",
            "room_id": room_id,
            "sender_id": landlord_id,
            "message_type": "payment_card",
            "content": "Rent payment verified for February 2026 (RCP-BBBB22-202602).",
            "action_payload": {"payment_id": "pay-1", "lease_id": lease_id, "status": "paid"},
            "is_read": True,
            "created_at": "2026-02-04T12:00:00Z",
        },
    ]
    fake_sb.tables["vault_documents"] = []
    fake_sb.tables["disputes"] = [
        {
            "id": dispute_id,
            "lease_id": lease_id,
            "property_id": property_id,
            "raised_by": tenant_id,
            "against_user_id": landlord_id,
            "category": "security_deposit",
            "description": "Disputing PKR 25,000 deduction claimed for pre-existing seepage damage.",
            "evidence_pdf_path": f"{lease_id}/settlements/security_settlement_seed.pdf",
            "status": "open",
            "assigned_admin_id": None,
            "resolution_notes": None,
            "resolved_at": None,
            "created_at": "2026-03-15T10:00:00Z",
        }
    ]
    fake_sb.tables["vendors"] = [
        {
            "id": vendor_id,
            "name": "Ustad Rashid Plumbing",
            "phone": "+923015554433",
            "specialty": "plumbing",
            "city_id": 2,
            "service_areas": ["Rawalpindi Cantt", "Chaklala Scheme III"],
            "visit_fee_pkr": 1200,
            "rating": 4.7,
            "is_available": True,
            "created_at": "2026-01-01T00:00:00Z",
        }
    ]
    fake_sb.tables["rental_law_provisions"] = [
        {
            "id": 1,
            "jurisdiction": "cantonment",
            "statute_name": "Cantonments Rent Restriction Act, 1963",
            "section_number": "17",
            "title": "Eviction of tenant",
            "category": "eviction",
            "content": "A tenant in possession of a building in a Cantonment area shall not be evicted except in accordance with Section 17.",
            "is_precedent": False,
            "embedding": "[0.1,0.2]",
        }
    ]

    test_settings = Settings(
        supabase_url="https://test.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_sb)
    monkeypatch.setattr("app.routers.chat.get_supabase_admin", lambda: fake_sb)
    monkeypatch.setattr("app.routers.disputes.get_supabase_admin", lambda: fake_sb)
    monkeypatch.setattr("app.routers.admin.get_supabase_admin", lambda: fake_sb)
    monkeypatch.setattr("app.routers.maintenance.get_supabase_admin", lambda: fake_sb)
    monkeypatch.setattr("app.routers.profiles.get_supabase_admin", lambda: fake_sb)

    client = TestClient(create_app())
    return {
        "client": client,
        "sb": fake_sb,
        "landlord_id": landlord_id,
        "tenant_id": tenant_id,
        "outsider_id": outsider_id,
        "admin_id": admin_id,
        "property_id": property_id,
        "lease_id": lease_id,
        "room_id": room_id,
        "dispute_id": dispute_id,
        "vendor_id": vendor_id,
    }


# ---------------------------------------------------------------------------
# 1. Parameterized Unit Tests: Self-Chat & Participant Guards
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("landlord_id", "tenant_id", "expected_status"),
    [
        ("user-a", "user-b", None),
        ("user-a", "user-a", 400),
        ("", "user-b", 422),
        ("user-a", "", 422),
    ],
)
def test_validate_room_parties_parametrized(
    landlord_id: str,
    tenant_id: str,
    expected_status: int | None,
) -> None:
    if expected_status is None:
        validate_room_parties(landlord_id, tenant_id)
    else:
        with pytest.raises(HTTPException) as exc:
            validate_room_parties(landlord_id, tenant_id)
        assert exc.value.status_code == expected_status


@pytest.mark.parametrize(
    ("caller_id", "allowed"),
    [
        ("landlord-1", True),
        ("tenant-1", True),
        ("outsider-1", False),
        ("admin-1", False),
    ],
)
def test_assert_room_participant_parametrized(caller_id: str, allowed: bool) -> None:
    room = {"landlord_id": "landlord-1", "tenant_id": "tenant-1"}
    if allowed:
        assert_room_participant(room, caller_id)
    else:
        with pytest.raises(HTTPException) as exc:
            assert_room_participant(room, caller_id)
        assert exc.value.status_code == 403


# ---------------------------------------------------------------------------
# 2. Parameterized API Tests: Chat Authorization & Self-Chat
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path_suffix", "json_body"),
    [
        ("GET", "/messages", None),
        ("POST", "/messages", {"content": "Trying to snoop"}),
        ("GET", "/search?q=seepage", None),
        ("POST", "/export-evidence", None),
    ],
)
def test_chat_room_blocks_non_participants(
    seeded_env: dict[str, Any],
    method: str,
    path_suffix: str,
    json_body: dict[str, Any] | None,
) -> None:
    client: TestClient = seeded_env["client"]
    url = f"/api/v1/chat/rooms/{seeded_env['room_id']}{path_suffix}"
    headers = _auth_header(seeded_env["outsider_id"], "outsider@test.pk")
    resp = client.request(method, url, headers=headers, json=json_body)
    assert resp.status_code == 403


def test_chat_room_blocks_self_chat_and_supports_messaging_with_attachments(
    seeded_env: dict[str, Any],
) -> None:
    client: TestClient = seeded_env["client"]
    sb: FakeSupabase = seeded_env["sb"]
    landlord_headers = _auth_header(seeded_env["landlord_id"], "landlord@test.pk")
    tenant_headers = _auth_header(seeded_env["tenant_id"], "tenant@test.pk")

    # Landlord attempting to open room with self -> 400
    self_resp = client.post(
        "/api/v1/chat/rooms",
        headers=landlord_headers,
        json={
            "property_id": seeded_env["property_id"],
            "tenant_id": seeded_env["landlord_id"],
        },
    )
    assert self_resp.status_code == 400

    # Landlord lists rooms and sees unread count from tenant's 2 unread messages
    rooms_resp = client.get("/api/v1/chat/rooms", headers=landlord_headers)
    assert rooms_resp.status_code == 200
    rooms = rooms_resp.json()
    assert len(rooms) == 1
    assert rooms[0]["unread_count"] == 2
    assert rooms[0]["lease_status"] == "active"
    assert rooms[0]["counterparty"]["full_name"] == "Bilal Siddiqui"

    # Fetching messages marks incoming messages as read
    msgs_resp = client.get(
        f"/api/v1/chat/rooms/{seeded_env['room_id']}/messages",
        headers=landlord_headers,
    )
    assert msgs_resp.status_code == 200
    assert msgs_resp.json()["total"] == 3

    rooms_after = client.get("/api/v1/chat/rooms", headers=landlord_headers).json()
    assert rooms_after[0]["unread_count"] == 0

    # Tenant sends multipart message with tagged private attachment
    send_resp = client.post(
        f"/api/v1/chat/rooms/{seeded_env['room_id']}/messages",
        headers=tenant_headers,
        data={"content": "Attaching IESCO utility bill for March", "attachment_tag": "utility_bill"},
        files={"file": ("march_bill.png", b"\x89PNG\r\n\x1a\nfake-png", "image/png")},
    )
    assert send_resp.status_code == 201
    msg = send_resp.json()
    assert msg["attachment_tag"] == "utility_bill"
    assert msg["attachment_url"].startswith("https://storage.rentillect.test/chat-attachments/")
    assert msg["attachment_path"] in sb.storage.from_("chat-attachments").objects


# ---------------------------------------------------------------------------
# 3. Parameterized Full-Text Search Queries
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("query", "expected_hits"),
    [
        ("seepage", 1),
        ("IBFT receipt", 1),
        ("bijli meter", 1),
        ("February", 2),
        ("nonexistentxyz", 0),
    ],
)
def test_chat_full_text_search_parametrized(
    seeded_env: dict[str, Any],
    query: str,
    expected_hits: int,
) -> None:
    client: TestClient = seeded_env["client"]
    headers = _auth_header(seeded_env["tenant_id"], "tenant@test.pk")
    resp = client.get(
        f"/api/v1/chat/rooms/{seeded_env['room_id']}/search",
        params={"q": query},
        headers=headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == expected_hits
    assert len(body["matches"]) == expected_hits


# ---------------------------------------------------------------------------
# 4. Chronological Evidence PDF Export & Dispute Escalation
# ---------------------------------------------------------------------------
def test_export_evidence_pdf_compiles_all_sections_and_saves_to_vault(
    seeded_env: dict[str, Any],
) -> None:
    client: TestClient = seeded_env["client"]
    sb: FakeSupabase = seeded_env["sb"]
    headers = _auth_header(seeded_env["tenant_id"], "tenant@test.pk")

    resp = client.post(
        f"/api/v1/chat/rooms/{seeded_env['room_id']}/export-evidence",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["vault_document_id"] is not None
    assert data["signed_url"].startswith("https://storage.rentillect.test/vault/")
    assert len(data["sections_included"]) == 5

    pdf_bytes = sb.storage.from_("vault").objects[data["storage_path"]]
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    full_text = " ".join(" ".join(page.get_text() for page in doc).split())
    doc.close()

    assert "Chronological Tenancy & Dispute Evidence Dossier" in full_text
    assert "Tariq Mahmood" in full_text
    assert "Bilal Siddiqui" in full_text
    assert "Cantonment Board Record Filing" in full_text
    assert "IBFT-994821" in full_text
    assert "Bedroom ceiling seepage after monsoon rain" in full_text
    assert "bijli meter reading is 4410" in full_text


@pytest.mark.parametrize(
    ("actor_key", "expected_status"),
    [
        ("tenant_id", 201),
        ("landlord_id", 201),
        ("outsider_id", 403),
    ],
)
def test_dispute_escalation_access_parametrized(
    seeded_env: dict[str, Any],
    actor_key: str,
    expected_status: int,
) -> None:
    client: TestClient = seeded_env["client"]
    headers = _auth_header(seeded_env[actor_key], f"{actor_key}@test.pk")
    resp = client.post(
        "/api/v1/disputes",
        headers=headers,
        json={
            "lease_id": seeded_env["lease_id"],
            "category": "maintenance_liability",
            "description": "Disagreeing over structural seepage repair reimbursement from security.",
            "attach_evidence_pdf": True,
        },
    )
    assert resp.status_code == expected_status
    if expected_status == 201:
        body = resp.json()
        assert body["status"] == "open"
        assert body["evidence_pdf_path"] is not None
        assert body["evidence_pdf_url"].startswith("https://storage.rentillect.test/vault/")


# ---------------------------------------------------------------------------
# 5. Parameterized Admin RBAC Enforcement (`landlord`/`tenant` -> 403, `admin` -> 200/201)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path", "body", "admin_expected"),
    [
        ("GET", "/api/v1/admin/overview", None, 200),
        ("GET", "/api/v1/admin/disputes", None, 200),
        ("GET", "/api/v1/admin/users", None, 200),
        ("GET", "/api/v1/admin/properties", None, 200),
        ("GET", "/api/v1/admin/vendors", None, 200),
        ("GET", "/api/v1/admin/laws", None, 200),
        (
            "POST",
            "/api/v1/admin/vendors",
            {
                "name": "Islamabad Cool AC Services",
                "phone": "+923001239876",
                "specialty": "hvac_ac",
                "city_id": 1,
                "service_areas": ["E-11", "F-10"],
                "visit_fee_pkr": 1500,
                "rating": 4.8,
            },
            201,
        ),
    ],
)
@pytest.mark.parametrize("actor_key", ["landlord_id", "tenant_id", "admin_id"])
def test_admin_rbac_enforcement_parametrized(
    seeded_env: dict[str, Any],
    method: str,
    path: str,
    body: dict[str, Any] | None,
    admin_expected: int,
    actor_key: str,
) -> None:
    client: TestClient = seeded_env["client"]
    headers = _auth_header(seeded_env[actor_key], f"{actor_key}@test.pk")
    resp = client.request(method, path, headers=headers, json=body)
    expected = admin_expected if actor_key == "admin_id" else 403
    assert resp.status_code == expected


# ---------------------------------------------------------------------------
# 6. End-to-End Admin Workflows: Mediation, Moderation, Vendor Sync & Live Law Embed
# ---------------------------------------------------------------------------
def test_admin_dispute_mediation_user_suspension_and_property_delist(
    seeded_env: dict[str, Any],
) -> None:
    client: TestClient = seeded_env["client"]
    admin_headers = _auth_header(seeded_env["admin_id"], "admin@test.pk")
    outsider_headers = _auth_header(seeded_env["outsider_id"], "outsider@test.pk")

    # Closing without resolution_notes -> 422
    bad_close = client.patch(
        f"/api/v1/admin/disputes/{seeded_env['dispute_id']}",
        headers=admin_headers,
        json={"status": "resolved", "resolution_notes": ""},
    )
    assert bad_close.status_code == 422

    # Valid resolution
    resolved = client.patch(
        f"/api/v1/admin/disputes/{seeded_env['dispute_id']}",
        headers=admin_headers,
        json={
            "status": "resolved",
            "resolution_notes": "Evidence PDF confirms roof seepage was Landlord-liable; PKR 25,000 deduction reversed.",
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None

    # Admin self-suspension blocked -> 400
    self_susp = client.patch(
        f"/api/v1/admin/users/{seeded_env['admin_id']}/status",
        headers=admin_headers,
        json={"account_status": "suspended", "suspension_reason": "Testing self-lock"},
    )
    assert self_susp.status_code == 400

    # Suspend outsider -> outsider is immediately blocked with 403 on protected endpoints
    susp = client.patch(
        f"/api/v1/admin/users/{seeded_env['outsider_id']}/status",
        headers=admin_headers,
        json={
            "account_status": "suspended",
            "suspension_reason": "Repeated fraudulent CNIC submissions.",
        },
    )
    assert susp.status_code == 200
    assert susp.json()["account_status"] == "suspended"

    blocked_call = client.get("/api/v1/profiles/me", headers=outsider_headers)
    assert blocked_call.status_code == 403
    assert blocked_call.json()["detail"] == "Account suspended"

    # Reinstate outsider -> access restored
    reinstate = client.patch(
        f"/api/v1/admin/users/{seeded_env['outsider_id']}/status",
        headers=admin_headers,
        json={"account_status": "active"},
    )
    assert reinstate.status_code == 200
    assert reinstate.json()["account_status"] == "active"

    # Delist property
    delist = client.patch(
        f"/api/v1/admin/properties/{seeded_env['property_id']}/delist",
        headers=admin_headers,
        json={"reason": "Duplicate listing reported"},
    )
    assert delist.status_code == 200
    assert delist.json()["status"] == "delisted"


def test_admin_added_vendor_immediately_available_in_module_8_and_law_auto_embeds(
    seeded_env: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client: TestClient = seeded_env["client"]
    admin_headers = _auth_header(seeded_env["admin_id"], "admin@test.pk")
    landlord_headers = _auth_header(seeded_env["landlord_id"], "landlord@test.pk")

    # 1. Admin adds a new Rawalpindi Cantt waterproofing vendor
    new_vendor = client.post(
        "/api/v1/admin/vendors",
        headers=admin_headers,
        json={
            "name": "Cantt Roof Shield Waterproofing",
            "phone": "+923128889900",
            "specialty": "structural_seepage",
            "city_id": 2,
            "service_areas": ["Rawalpindi Cantt"],
            "visit_fee_pkr": 1800,
            "rating": 4.9,
            "is_available": True,
        },
    )
    assert new_vendor.status_code == 201
    created_vendor_id = new_vendor.json()["id"]

    # Immediately visible via Module 8 vendor endpoint for the lease!
    m8_vendors = client.get(
        f"/api/v1/leases/{seeded_env['lease_id']}/vendors",
        params={"specialty": "structural_seepage"},
        headers=landlord_headers,
    )
    assert m8_vendors.status_code == 200
    assert any(v["id"] == created_vendor_id for v in m8_vendors.json())

    # 2. Admin adds a law provision -> calls Modal /embed automatically
    embed_calls: list[tuple[list[str], str]] = []

    def _fake_embed(texts: list[str], mode: str = "passage", **_kwargs: Any) -> list[list[float]]:
        embed_calls.append((texts, mode))
        return [[0.25] * 4 for _ in texts]

    monkeypatch.setattr("app.services.admin_service.embed_texts", _fake_embed)

    create_law = client.post(
        "/api/v1/admin/laws",
        headers=admin_headers,
        json={
            "jurisdiction": "cantonment",
            "statute_name": "Cantonments Rent Restriction Act, 1963",
            "section_number": "12",
            "title": "Landlord duty to keep building in repair",
            "category": "maintenance",
            "content": "Every landlord shall keep the building in good and tenantable repair and address structural defects.",
            "is_precedent": False,
        },
    )
    assert create_law.status_code == 201
    law_body = create_law.json()
    assert law_body["has_embedding"] is True
    assert len(embed_calls) == 1
    assert embed_calls[0][1] == "passage"
    assert "CANTONMENT" in embed_calls[0][0][0]

    # Updating law text triggers re-embedding
    upd_law = client.patch(
        f"/api/v1/admin/laws/{law_body['id']}",
        headers=admin_headers,
        json={"title": "Landlord duty for structural & tenantable repair"},
    )
    assert upd_law.status_code == 200
    assert len(embed_calls) == 2

    # When Modal ML is unavailable -> clean 503 (never fake embeddings)
    def _broken_embed(*_args: Any, **_kwargs: Any) -> list[list[float]]:
        raise ModalMLUnavailableError("Modal endpoint offline")

    monkeypatch.setattr("app.services.admin_service.embed_texts", _broken_embed)
    fail_law = client.post(
        "/api/v1/admin/laws",
        headers=admin_headers,
        json={
            "jurisdiction": "punjab",
            "statute_name": "Punjab Rented Premises Act, 2009",
            "section_number": "12",
            "title": "Obligations of landlord",
            "category": "maintenance",
            "content": "A landlord shall keep the premises in habitable condition and perform structural repairs.",
            "is_precedent": False,
        },
    )
    assert fail_law.status_code == 503

    # Delete law & vendor cleanly
    assert client.delete(f"/api/v1/admin/laws/{law_body['id']}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/v1/admin/vendors/{created_vendor_id}", headers=admin_headers).status_code == 200
