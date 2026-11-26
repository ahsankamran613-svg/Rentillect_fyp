"""
Rentillect — Audit Security, Integrity, Concurrency & Error-Handling Regression Suite

Parameterized tests covering all backend audit fixes across Tracks 1, 2, and 3:
  - 1.1  Cross-lease IDOR & victim vault/chat pollution blocked
  - 1.2  Private Smart Lease AI Q&A isolation + Admin active-dispute RBAC
  - 1.3  Hardening migration SQL file invariants (`003_harden_rls_policies.sql`)
  - 1.4  Signed Cloudinary upload endpoint & cross-landlord asset hijacking blocked
  - 1.5  Unauthenticated exposure of draft/delisted/occupied properties blocked
  - 1.6  Magic-byte file validation across PDF/image upload handlers
  - 1.8  Landlord-only `renewal_offer` & scoped dispute creation
  - 2.1  Settlement cannot be settled while unaccepted/disputed or overwritten once accepted
  - 2.2  Confirmed utility handover cannot be overwritten (409)
  - 2.3  Invalid status transitions blocked across properties, applications, and leases
  - 2.4  Renew lease inserts child before marking parent renewed; optimistic payment lock
  - 2.5  Admin laws summary view avoids vector downloads
  - 2.6  Unavailable vendor preserved on historical maintenance tickets
  - 3.1  Malformed JWT alg/PyJWKClientError -> 401, malformed compliance JSON -> 400/422,
         Gemini None -> 503, corrupt/oversized PDF -> 422, vendor FK -> 409, start_work -> 404
  - 3.2  Zero-value financial boundaries (`visit_fee_pkr=0`, `annual_increment_pct=0`,
         `security_deposit_months=0`, `advance_rent_months=0`)
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
import jwt
from jwt import PyJWKClientError
import pymupdf
import pytest

from app.config import Settings
from app.dependencies import decode_supabase_jwt
from app.main import create_app
from app.models.chat import ChatRoomCreateRequest, DisputeCreateRequest
from app.models.lease import LeaseCreateRequest, NoticeGenerateRequest
from app.models.maintenance import TicketDecisionRequest
from app.models.payment import LeaseRenewRequest, PaymentVerifyRequest, SettlementCreateRequest, SettlementRespondRequest
from app.models.profile import AuthenticatedUser, ProfileOut
from app.models.property import PropertyImageCreate, PropertyUpdateRequest
from app.services import (
    admin_service,
    application_service,
    chat_service,
    compliance_service,
    lease_analyzer,
    lease_service,
    maintenance_agent,
    payment_service,
    pdf_ingestor,
    property_service,
    vault_service,
    verification_service,
)
from app.services.file_validation import (
    IMAGE_ONLY_MIMES,
    PDF_AND_IMAGE_MIMES,
    PDF_ONLY_MIMES,
    validate_uploaded_file,
)

TEST_JWT_SECRET = "audit-regression-secret-key-32-bytes!"


# ---------------------------------------------------------------------------
# Lightweight In-Memory Supabase Test Double
# ---------------------------------------------------------------------------
class _FakeBucket:
    def __init__(self, name: str) -> None:
        self.name = name
        self.objects: dict[str, bytes] = {}
        self.mimes: dict[str, str] = {}

    def upload(self, path: str, file: bytes, file_options: dict[str, Any] | None = None) -> dict[str, Any]:
        self.objects[path] = file
        if file_options and "content-type" in file_options:
            self.mimes[path] = str(file_options["content-type"])
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int) -> dict[str, str]:
        return {"signedURL": f"https://storage.test/{self.name}/{path}?ttl={expires_in}"}

    def create_signed_urls(self, paths: list[str], expires_in: int) -> list[dict[str, str]]:
        return [
            {"path": p, "signedURL": f"https://storage.test/{self.name}/{p}?ttl={expires_in}"}
            for p in paths
        ]

    def remove(self, paths: list[str]) -> list[dict[str, str]]:
        for p in paths:
            self.objects.pop(p, None)
        return [{"name": p} for p in paths]


class _FakeStorage:
    def __init__(self) -> None:
        self.buckets: dict[str, _FakeBucket] = {}

    def from_(self, name: str) -> _FakeBucket:
        return self.buckets.setdefault(name, _FakeBucket(name))


class _FakeQuery:
    def __init__(self, db: "_MiniSupabase", table: str) -> None:
        self._db = db
        self._table = table
        self._op = "select"
        self._payload: Any = None
        self._predicates: list[Any] = []
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None
        self._conflict: list[str] = []

    def select(self, *_args: Any, **_kwargs: Any) -> "_FakeQuery":
        self._op = "select"
        return self

    def insert(self, payload: Any) -> "_FakeQuery":
        self._op = "insert"
        self._payload = payload
        return self

    def upsert(self, payload: Any, on_conflict: str = "", **_kwargs: Any) -> "_FakeQuery":
        self._op = "upsert"
        self._payload = payload
        self._conflict = [c.strip() for c in on_conflict.split(",") if c.strip()]
        return self

    def update(self, payload: dict[str, Any]) -> "_FakeQuery":
        self._op = "update"
        self._payload = dict(payload)
        return self

    def delete(self) -> "_FakeQuery":
        self._op = "delete"
        return self

    def eq(self, col: str, val: Any) -> "_FakeQuery":
        self._predicates.append(lambda r: r.get(col) == val)
        return self

    def gt(self, col: str, val: Any) -> "_FakeQuery":
        self._predicates.append(lambda r: r.get(col) is not None and r.get(col) > val)
        return self

    def in_(self, col: str, vals: list[Any]) -> "_FakeQuery":
        allowed = set(vals)
        self._predicates.append(lambda r: r.get(col) in allowed)
        return self

    def order(self, col: str, desc: bool = False) -> "_FakeQuery":
        self._orders.append((col, desc))
        return self

    def limit(self, n: int) -> "_FakeQuery":
        self._limit = n
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        return all(fn(row) for fn in self._predicates)

    def execute(self) -> SimpleNamespace:
        self._db.query_log.append((self._table, self._op))
        if (self._table, self._op) in self._db.raise_on:
            raise self._db.raise_on[(self._table, self._op)]

        rows = self._db.tables.setdefault(self._table, [])
        now_iso = datetime.now(timezone.utc).isoformat()

        if self._op == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            out = []
            for item in items:
                rec = dict(item)
                rec.setdefault("id", str(uuid.uuid4()))
                rec.setdefault("created_at", now_iso)
                rows.append(rec)
                out.append(dict(rec))
            return SimpleNamespace(data=out, count=len(out))

        if self._op == "upsert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            out = []
            for item in items:
                rec = dict(item)
                matched = None
                if self._conflict:
                    for ex in rows:
                        if all(ex.get(c) == rec.get(c) for c in self._conflict):
                            matched = ex
                            break
                if matched is not None:
                    matched.update(rec)
                    out.append(dict(matched))
                else:
                    rec.setdefault("id", str(uuid.uuid4()))
                    rows.append(rec)
                    out.append(dict(rec))
            return SimpleNamespace(data=out, count=len(out))

        if self._op == "update":
            updated = []
            for r in rows:
                if self._matches(r):
                    r.update(self._payload)
                    updated.append(dict(r))
            return SimpleNamespace(data=updated, count=len(updated))

        if self._op == "delete":
            kept, deleted = [], []
            for r in rows:
                (deleted if self._matches(r) else kept).append(r)
            self._db.tables[self._table] = kept
            return SimpleNamespace(data=deleted, count=len(deleted))

        matched = [dict(r) for r in rows if self._matches(r)]
        for col, desc in reversed(self._orders):
            matched.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=desc)
        if self._limit is not None:
            matched = matched[: self._limit]
        return SimpleNamespace(data=matched, count=len(matched))


class _MiniSupabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.storage = _FakeStorage()
        self.query_log: list[tuple[str, str]] = []
        self.raise_on: dict[tuple[str, str], Exception] = {}

    def table(self, name: str) -> _FakeQuery:
        return _FakeQuery(self, name)


def _auth_user(uid: str, roles: list[str]) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=uid,
        email=f"{uid}@rentillect.test",
        profile=ProfileOut(id=uid, full_name=f"User {uid}", account_status="active"),
        roles=roles,  # type: ignore[arg-type]
        account_status="active",
    )


# ---------------------------------------------------------------------------
# 1.1 Cross-Lease IDOR & Evidence Exfiltration Blocked
# ---------------------------------------------------------------------------
def test_1_1_cross_lease_idor_blocked_on_room_create_and_export() -> None:
    sb = _MiniSupabase()
    sb.tables["profiles"] = [
        {"id": "landlord-1", "full_name": "Landlord One"},
        {"id": "tenant-a", "full_name": "Victim Tenant"},
        {"id": "tenant-b", "full_name": "Attacker Tenant"},
    ]
    sb.tables["cities"] = [{"id": 1, "name": "Islamabad"}]
    sb.tables["areas"] = [{"id": 10, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad"}]
    sb.tables["properties"] = [
        {
            "id": "prop-1",
            "owner_id": "landlord-1",
            "title": "E-11 Portion",
            "property_type": "upper_portion",
            "status": "active",
            "city_id": 1,
            "area_id": 10,
            "jurisdiction": "islamabad",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 100000,
        }
    ]
    sb.tables["leases"] = [
        {
            "id": "victim-lease",
            "property_id": "prop-1",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-a",
            "jurisdiction": "islamabad",
            "status": "active",
            "start_date": "2026-01-01",
            "end_date": "2026-11-30",
            "monthly_rent": 100000,
            "security_deposit": 200000,
        }
    ]

    # Tenant B cannot attach Victim A's lease_id when creating/fetching a room
    with pytest.raises(HTTPException) as exc:
        chat_service.get_or_create_chat_room(
            sb,  # type: ignore[arg-type]
            caller_id="tenant-b",
            payload=ChatRoomCreateRequest(property_id="prop-1", lease_id="victim-lease"),
        )
    assert exc.value.status_code == 403

    # Even if a corrupted room row pointed to victim-lease, export_room_evidence_pdf re-verifies
    sb.tables["chat_rooms"] = [
        {
            "id": "room-corrupt",
            "property_id": "prop-1",
            "lease_id": "victim-lease",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-b",
        }
    ]
    with pytest.raises(HTTPException) as exc2:
        chat_service.export_room_evidence_pdf(
            sb,  # type: ignore[arg-type]
            room_id="room-corrupt",
            caller_id="tenant-b",
        )
    assert exc2.value.status_code == 403
    assert sb.tables.get("vault_documents", []) == []


# ---------------------------------------------------------------------------
# 1.2 Private AI Q&A Isolation & Admin Dispute Guard
# ---------------------------------------------------------------------------
def test_1_2_private_ai_qa_isolated_per_user_and_admin(monkeypatch: pytest.MonkeyPatch) -> None:
    sb = _MiniSupabase()
    sb.tables["leases"] = [
        {
            "id": "lease-1",
            "property_id": "prop-1",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-1",
            "jurisdiction": "punjab",
            "status": "active",
            "signed_pdf_path": "lease-1/signed.pdf",
        }
    ]
    sb.tables["lease_qa_messages"] = [
        {
            "id": "q-tenant",
            "lease_id": "lease-1",
            "user_id": "tenant-1",
            "role": "user",
            "content": "Can landlord evict me without notice?",
            "citations": [],
            "created_at": "2026-11-01T10:00:00Z",
        },
        {
            "id": "q-landlord",
            "lease_id": "lease-1",
            "user_id": "landlord-1",
            "role": "user",
            "content": "How much notice do I need to give?",
            "citations": [],
            "created_at": "2026-11-01T11:00:00Z",
        },
    ]
    monkeypatch.setattr(lease_analyzer, "get_supabase_admin", lambda: sb)

    tenant_qa = lease_analyzer.list_qa_history("lease-1", "tenant-1", ["tenant"])
    assert [m.id for m in tenant_qa] == ["q-tenant"]

    landlord_state = lease_analyzer.get_lease_ai_state("lease-1", "landlord-1", ["landlord"])
    assert [m.id for m in landlord_state.qa_history] == ["q-landlord"]

    # Admin blocked without an active dispute
    with pytest.raises(HTTPException) as exc:
        lease_analyzer.get_lease_ai_state("lease-1", "admin-1", ["admin"])
    assert exc.value.status_code == 403

    # Admin allowed with open dispute, but qa_history is ALWAYS empty
    sb.tables["disputes"] = [{"id": "d-1", "lease_id": "lease-1", "status": "open"}]
    admin_state = lease_analyzer.get_lease_ai_state("lease-1", "admin-1", ["admin"])
    assert admin_state.qa_history == []
    assert lease_analyzer.list_qa_history("lease-1", "admin-1", ["admin"]) == []


# ---------------------------------------------------------------------------
# 1.3 Hardening Migration Presence & Key Clauses
# ---------------------------------------------------------------------------
def test_1_3_rls_hardening_migration_contains_required_guards() -> None:
    sql_path = Path(__file__).resolve().parents[2] / "database" / "migrations" / "003_harden_rls_policies.sql"
    assert sql_path.exists()
    sql = sql_path.read_text(encoding="utf-8")
    assert "guard_profile_account_status" in sql
    assert 'DROP POLICY IF EXISTS "rent_payments_party_access" ON rent_payments' in sql
    assert "idx_property_images_cloudinary_public_id" in sql
    assert "rental_law_provisions_summary" in sql
    assert "ON DELETE SET NULL" in sql


# ---------------------------------------------------------------------------
# 1.4 Signed Cloudinary Uploads & Cross-Landlord Asset Deletion Blocked
# ---------------------------------------------------------------------------
def test_1_4_cloudinary_signed_upload_and_cross_landlord_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sb = _MiniSupabase()
    sb.tables["properties"] = [
        {"id": "prop-a", "owner_id": "landlord-a", "status": "active"},
        {"id": "prop-b", "owner_id": "landlord-b", "status": "active"},
    ]
    sb.tables["property_images"] = [
        {
            "id": "img-a",
            "property_id": "prop-a",
            "cloudinary_url": "https://res.cloudinary.com/demo/image/upload/v1/rentillect/properties/landlord-a/prop-a/pic1.webp",
            "cloudinary_public_id": "rentillect/properties/landlord-a/prop-a/pic1",
            "is_cover": True,
            "display_order": 0,
        }
    ]
    test_settings = Settings(
        cloudinary_cloud_name="demo",
        cloudinary_api_key="key123",
        cloudinary_api_secret="secret456",
    )
    monkeypatch.setattr(property_service, "get_settings", lambda: test_settings)

    sig = property_service.create_cloudinary_upload_signature(sb, "prop-b", "landlord-b")  # type: ignore[arg-type]
    assert sig.folder == "rentillect/properties/landlord-b/prop-b"
    assert sig.api_key == "key123"
    assert len(sig.signature) == 40

    # Landlord B tries to attach Landlord A's cloudinary_public_id -> 403
    with pytest.raises(HTTPException) as exc:
        property_service.add_property_image(
            sb,  # type: ignore[arg-type]
            "prop-b",
            "landlord-b",
            PropertyImageCreate(
                cloudinary_url="https://res.cloudinary.com/demo/image/upload/v1/rentillect/properties/landlord-a/prop-a/pic1.webp",
                cloudinary_public_id="rentillect/properties/landlord-a/prop-a/pic1",
            ),
        )
    assert exc.value.status_code == 403

    # Wrong Cloudinary cloud name URL -> 422
    with pytest.raises(HTTPException) as exc2:
        property_service.add_property_image(
            sb,  # type: ignore[arg-type]
            "prop-b",
            "landlord-b",
            PropertyImageCreate(
                cloudinary_url="https://res.cloudinary.com/othercloud/image/upload/v1/x.webp",
                cloudinary_public_id="rentillect/properties/landlord-b/prop-b/x",
            ),
        )
    assert exc2.value.status_code == 422


# ---------------------------------------------------------------------------
# 1.5 Unauthenticated Non-Active Property Detail Guard
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("prop_status", ["draft", "delisted", "occupied"])
def test_1_5_non_active_property_hidden_from_unauthenticated_and_outsiders(prop_status: str) -> None:
    sb = _MiniSupabase()
    sb.tables["cities"] = [{"id": 1, "name": "Lahore"}]
    sb.tables["areas"] = [{"id": 10, "city_id": 1, "name": "DHA", "jurisdiction": "punjab"}]
    sb.tables["profiles"] = [{"id": "owner-1", "full_name": "Owner", "phone": "+923001112233"}]
    sb.tables["properties"] = [
        {
            "id": "prop-1",
            "owner_id": "owner-1",
            "title": "Hidden Listing",
            "property_type": "full_house",
            "status": prop_status,
            "city_id": 1,
            "area_id": 10,
            "jurisdiction": "punjab",
            "area_size": 10,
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
    ]
    sb.tables["leases"] = [{"id": "l-1", "property_id": "prop-1", "tenant_id": "tenant-on-lease"}]

    # Unauthenticated -> 404
    with pytest.raises(HTTPException) as exc:
        property_service.get_property_detail(sb, "prop-1", current_user=None)  # type: ignore[arg-type]
    assert exc.value.status_code == 404

    # Random outsider -> 404
    with pytest.raises(HTTPException) as exc2:
        property_service.get_property_detail(sb, "prop-1", current_user=_auth_user("random", ["tenant"]))  # type: ignore[arg-type]
    assert exc2.value.status_code == 404

    # Owner, Admin, and Lease Tenant -> 200
    assert property_service.get_property_detail(sb, "prop-1", current_user=_auth_user("owner-1", ["landlord"])).id == "prop-1"  # type: ignore[arg-type]
    assert property_service.get_property_detail(sb, "prop-1", current_user=_auth_user("admin-1", ["admin"])).id == "prop-1"  # type: ignore[arg-type]
    assert property_service.get_property_detail(sb, "prop-1", current_user=_auth_user("tenant-on-lease", ["tenant"])).id == "prop-1"  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 1.6 Magic-Byte Upload Validation Across Handlers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw_bytes", "filename", "allowed", "should_pass", "expected_mime"),
    [
        (b"%PDF-1.7 valid", "lease.pdf", PDF_ONLY_MIMES, True, "application/pdf"),
        (b"<html><script>alert(1)</script></html>", "fake.pdf", PDF_ONLY_MIMES, False, None),
        (b"<svg onload=alert(1)></svg>", "xss.svg", IMAGE_ONLY_MIMES, False, None),
        (b"\x89PNG\r\n\x1a\nvalid", "slip.png", PDF_AND_IMAGE_MIMES, True, "image/png"),
        (b"\x89PNG\r\n\x1a\nvalid", "mismatch.pdf", PDF_AND_IMAGE_MIMES, False, None),
        (b"\xff\xd8\xff\xe0jpeg", "meter.jpg", IMAGE_ONLY_MIMES, True, "image/jpeg"),
        (b"RIFF\x00\x00\x00\x00WEBPdata", "photo.webp", IMAGE_ONLY_MIMES, True, "image/webp"),
        (b"plain text", "note.txt", PDF_AND_IMAGE_MIMES, False, None),
    ],
)
def test_1_6_magic_byte_validator(
    raw_bytes: bytes,
    filename: str,
    allowed: frozenset[str],
    should_pass: bool,
    expected_mime: str | None,
) -> None:
    if should_pass:
        mime, _ext = validate_uploaded_file(
            raw_bytes,
            filename=filename,
            allowed_mimes=allowed,
            max_bytes=1024 * 1024,
        )
        assert mime == expected_mime
    else:
        with pytest.raises(HTTPException) as exc:
            validate_uploaded_file(
                raw_bytes,
                filename=filename,
                allowed_mimes=allowed,
                max_bytes=1024 * 1024,
            )
        assert exc.value.status_code == 422


# ---------------------------------------------------------------------------
# 1.8 Tenant Renewal Offer Blocked & Unscoped Dispute Creation Blocked
# ---------------------------------------------------------------------------
def test_1_8_tenant_renewal_offer_and_unscoped_disputes_blocked() -> None:
    sb = _MiniSupabase()
    sb.tables["profiles"] = [
        {"id": "landlord-1", "full_name": "Landlord"},
        {"id": "tenant-1", "full_name": "Tenant"},
        {"id": "stranger-1", "full_name": "Unrelated User"},
    ]
    sb.tables["leases"] = [
        {
            "id": "lease-1",
            "property_id": "prop-1",
            "landlord_id": "landlord-1",
            "tenant_id": "tenant-1",
            "jurisdiction": "punjab",
            "start_date": "2026-01-01",
            "end_date": "2026-11-30",
            "monthly_rent": 50000,
        }
    ]

    with pytest.raises(HTTPException) as exc:
        vault_service.generate_lease_notice(
            sb,  # type: ignore[arg-type]
            lease_id="lease-1",
            caller_id="tenant-1",
            payload=NoticeGenerateRequest(notice_type="renewal_offer", proposed_increment_pct=0),
            landlord_profile={"full_name": "Landlord"},
            tenant_profile={"full_name": "Tenant"},
            prop_summary={"title": "House"},
            guarantors=[],
            duration_months=11,
        )
    assert exc.value.status_code == 403

    # Non-existent against_user_id -> 404 (not 500 FK crash)
    with pytest.raises(HTTPException) as exc_404:
        admin_service.create_dispute(
            sb,  # type: ignore[arg-type]
            caller_id="tenant-1",
            payload=DisputeCreateRequest(
                against_user_id="non-existent-uuid",
                category="other",
                description="Filing against a bogus UUID.",
            ),
        )
    assert exc_404.value.status_code == 404

    # Existing user with no shared lease/room/application/listing -> 403
    with pytest.raises(HTTPException) as exc_403:
        admin_service.create_dispute(
            sb,  # type: ignore[arg-type]
            caller_id="tenant-1",
            payload=DisputeCreateRequest(
                against_user_id="stranger-1",
                category="other",
                description="Filing against an unrelated user.",
            ),
        )
    assert exc_403.value.status_code == 403


# ---------------------------------------------------------------------------
# 2.1, 2.2, 2.3, 2.4 State Transitions & Integrity
# ---------------------------------------------------------------------------
def test_2_1_settlement_blocks_unaccepted_and_accepted_overwrite() -> None:
    sb = _MiniSupabase()
    sb.tables["leases"] = [
        {"id": "lease-1", "property_id": "prop-1", "landlord_id": "l-1", "tenant_id": "t-1", "jurisdiction": "punjab", "security_deposit": 100000}
    ]
    sb.tables["security_settlements"] = [
        {"id": "set-1", "lease_id": "lease-1", "held_deposit": 100000, "net_refundable": 100000, "status": "proposed"}
    ]

    # Cannot settle while still `proposed`
    with pytest.raises(HTTPException) as exc:
        payment_service.respond_to_security_settlement(
            sb,  # type: ignore[arg-type]
            settlement_id="set-1",
            caller_id="l-1",
            payload=SettlementRespondRequest(action="settle"),
        )
    assert exc.value.status_code == 409

    # Once `accepted`, landlord cannot overwrite via create_or_update
    sb.tables["security_settlements"][0]["status"] = "accepted"
    with pytest.raises(HTTPException) as exc2:
        payment_service.create_or_update_security_settlement(
            sb,  # type: ignore[arg-type]
            lease_id="lease-1",
            landlord_id="l-1",
            payload=SettlementCreateRequest(other_deductions=[], status="proposed"),
        )
    assert exc2.value.status_code == 409


def test_2_2_confirmed_utility_handover_cannot_be_overwritten() -> None:
    sb = _MiniSupabase()
    sb.tables["leases"] = [{"id": "lease-1", "landlord_id": "l-1", "tenant_id": "t-1"}]
    sb.tables["utility_handovers"] = [
        {
            "id": "h-1",
            "lease_id": "lease-1",
            "handover_type": "move_in",
            "confirmed_by": "t-1",
            "confirmed_at": "2026-11-01T00:00:00Z",
        }
    ]
    with pytest.raises(HTTPException) as exc:
        payment_service.record_utility_handover(
            sb,  # type: ignore[arg-type]
            lease_id="lease-1",
            caller_id="l-1",
            handover_type="move_in",
            electricity_meter_reading=9999.0,
            gas_meter_reading=123.0,
            pending_utility_dues=0.0,
            property_condition_notes="Tampered",
        )
    assert exc.value.status_code == 409


def test_2_3_invalid_status_transitions_blocked() -> None:
    sb = _MiniSupabase()
    sb.tables["properties"] = [{"id": "p-1", "owner_id": "l-1", "status": "occupied", "city_id": 1, "area_id": 10}]
    sb.tables["applications"] = [
        {"id": "app-acc", "property_id": "p-1", "applicant_id": "t-1", "status": "accepted"},
        {"id": "app-rej", "property_id": "p-1", "applicant_id": "t-2", "status": "rejected"},
    ]
    sb.tables["leases"] = [
        {
            "id": "lease-renewed",
            "property_id": "p-1",
            "application_id": "app-acc",
            "landlord_id": "l-1",
            "tenant_id": "t-1",
            "status": "renewed",
        }
    ]

    # Occupied property -> active blocked (409)
    with pytest.raises(HTTPException) as exc1:
        property_service.update_property(
            sb,  # type: ignore[arg-type]
            "p-1",
            "l-1",
            PropertyUpdateRequest(status="active"),
        )
    assert exc1.value.status_code == 409

    # Accepted application with linked lease -> rejected blocked (409)
    from app.models.application import ApplicationStatusUpdateRequest

    with pytest.raises(HTTPException) as exc2:
        application_service.update_application_status(
            sb,  # type: ignore[arg-type]
            "app-acc",
            "l-1",
            ApplicationStatusUpdateRequest(status="rejected"),
        )
    assert exc2.value.status_code == 409

    # Rejected application -> shortlisted blocked (409)
    with pytest.raises(HTTPException) as exc3:
        application_service.update_application_status(
            sb,  # type: ignore[arg-type]
            "app-rej",
            "l-1",
            ApplicationStatusUpdateRequest(status="shortlisted"),
        )
    assert exc3.value.status_code == 409

    # Renewed parent lease cannot be re-activated via upload_signed_lease_pdf (409)
    with pytest.raises(HTTPException) as exc4:
        lease_service.upload_signed_lease_pdf(
            sb,  # type: ignore[arg-type]
            lease_id="lease-renewed",
            landlord_id="l-1",
            file_bytes=b"%PDF-1.4 valid",
            filename="signed.pdf",
        )
    assert exc4.value.status_code == 409


def test_2_4_renew_lease_preserves_parent_if_child_insert_fails() -> None:
    sb = _MiniSupabase()
    sb.tables["leases"] = [
        {
            "id": "parent-1",
            "property_id": "p-1",
            "landlord_id": "l-1",
            "tenant_id": "t-1",
            "jurisdiction": "islamabad",
            "status": "active",
            "start_date": "2026-01-01",
            "end_date": "2026-11-30",
            "monthly_rent": 100000,
            "security_deposit": 200000,
            "annual_increment_pct": 0.0,
        }
    ]
    sb.raise_on[("leases", "insert")] = RuntimeError("DB insert failed")

    with pytest.raises(RuntimeError):
        payment_service.renew_lease(
            sb,  # type: ignore[arg-type]
            lease_id="parent-1",
            landlord_id="l-1",
            payload=LeaseRenewRequest(),
        )
    # Parent lease MUST remain `active` (never orphaned as `renewed`)
    assert sb.tables["leases"][0]["status"] == "active"


# ---------------------------------------------------------------------------
# 2.5 Admin Laws Summary View & 2.6 Unavailable Vendor Preservation
# ---------------------------------------------------------------------------
def test_2_5_list_admin_laws_uses_summary_view_without_embedding() -> None:
    sb = _MiniSupabase()
    sb.tables["rental_law_provisions_summary"] = [
        {
            "id": 1,
            "jurisdiction": "punjab",
            "statute_name": "PRPA 2009",
            "section_number": "5",
            "title": "Agreement",
            "category": "registration_stamp",
            "content": "Text",
            "is_precedent": False,
            "has_embedding": True,
        }
    ]
    laws = admin_service.list_admin_laws(sb)  # type: ignore[arg-type]
    assert len(laws) == 1
    assert laws[0].has_embedding is True
    assert ("rental_law_provisions", "select") not in sb.query_log


def test_2_6_unavailable_vendor_remains_visible_on_historical_ticket() -> None:
    sb = _MiniSupabase()
    sb.tables["vendors"] = [
        {
            "id": "v-off",
            "name": "Retired Plumber",
            "phone": "+923001112222",
            "specialty": "plumbing",
            "city_id": 1,
            "service_areas": ["E-11"],
            "visit_fee_pkr": 0,
            "rating": 4.8,
            "is_available": False,
        }
    ]
    vendor = maintenance_agent._fetch_vendor_by_id(sb, "v-off", area_name="E-11")  # type: ignore[arg-type]
    assert vendor is not None
    assert vendor.name == "Retired Plumber"
    assert vendor.is_available is False
    assert vendor.visit_fee_pkr == 0.0


# ---------------------------------------------------------------------------
# 3.1 Unhandled 500s Fixed Across Auth, Compliance, AI, PDF, Vendors
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("bad_alg", ["none", "HS512", None])
def test_3_1_jwt_alg_allowlist_and_jwks_error_return_401(
    monkeypatch: pytest.MonkeyPatch,
    bad_alg: Any,
) -> None:
    monkeypatch.setattr(
        "app.dependencies.get_settings",
        lambda: Settings(supabase_url="https://demo.supabase.co", supabase_jwt_secret=TEST_JWT_SECRET),
    )
    monkeypatch.setattr("app.dependencies.jwt.get_unverified_header", lambda _t: {"alg": bad_alg})
    with pytest.raises(HTTPException) as exc:
        decode_supabase_jwt("dummy.token.value")
    assert exc.value.status_code == 401


def test_3_1_pyjwk_client_error_returns_401(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.dependencies.get_settings",
        lambda: Settings(supabase_url="https://demo.supabase.co", supabase_jwt_secret=TEST_JWT_SECRET),
    )
    monkeypatch.setattr("app.dependencies.jwt.get_unverified_header", lambda _t: {"alg": "RS256", "kid": "bad"})

    class _BrokenJWKS:
        def get_signing_key_from_jwt(self, _token: str) -> Any:
            raise PyJWKClientError("Unable to find a signing key")

    monkeypatch.setattr("app.dependencies._get_jwks_client", lambda _url: _BrokenJWKS())
    with pytest.raises(HTTPException) as exc:
        decode_supabase_jwt("dummy.rs256.token")
    assert exc.value.status_code == 401


def test_3_1_compliance_malformed_json_and_schema_return_400_422(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sb = _MiniSupabase()
    app = create_app()
    from app.dependencies import get_current_user

    app.dependency_overrides[get_current_user] = lambda: _auth_user("l-1", ["landlord"])
    monkeypatch.setattr("app.routers.compliance.get_supabase_admin", lambda: sb)
    client = TestClient(app)

    r_bad_json = client.patch(
        "/api/v1/compliance/step-1",
        content=b"{not-valid-json",
        headers={"content-type": "application/json"},
    )
    assert r_bad_json.status_code == 400

    r_bad_schema = client.patch(
        "/api/v1/compliance/step-1",
        json={"is_completed": "not-a-bool-list-obj", "proof_document_id": 12345},
    )
    assert r_bad_schema.status_code == 422


def test_3_1_gemini_none_text_returns_503_and_corrupt_or_huge_pdf_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Verification service: Gemini returns text=None -> 503 (never 500)
    monkeypatch.setattr(
        verification_service,
        "generate_content_with_fallback",
        lambda **_kw: (SimpleNamespace(text=None, parsed=None), "gemini-test"),
    )
    with pytest.raises(HTTPException) as exc:
        verification_service.extract_document_with_gemini(b"\xff\xd8\xff\xe0img", "image/jpeg", "cnic_front")
    assert exc.value.status_code == 503

    # Corrupt PDF -> ValueError (mapped to 422 by ingest_lease_document)
    with pytest.raises(ValueError, match="corrupted"):
        pdf_ingestor.extract_pages_from_pdf(b"not-a-pdf-at-all")

    # >30 page PDF -> ValueError
    doc = pymupdf.open()
    for _ in range(31):
        doc.new_page()
    huge_pdf = doc.tobytes()
    doc.close()
    with pytest.raises(ValueError, match="exceeding"):
        pdf_ingestor.extract_pages_from_pdf(huge_pdf)


def test_3_1_vendor_delete_fk_returns_409_and_start_work_missing_vendor_returns_404() -> None:
    sb = _MiniSupabase()
    sb.tables["vendors"] = [{"id": "v-1", "name": "Tech"}]
    sb.raise_on[("vendors", "delete")] = Exception('update or delete on table "vendors" violates foreign key constraint (23503)')

    with pytest.raises(HTTPException) as exc:
        admin_service.delete_admin_vendor(sb, vendor_id="v-1")  # type: ignore[arg-type]
    assert exc.value.status_code == 409

    # start_work with unknown vendor_id -> 404
    sb2 = _MiniSupabase()
    sb2.tables["cities"] = [{"id": 1, "name": "Islamabad"}]
    sb2.tables["areas"] = [{"id": 10, "city_id": 1, "name": "E-11", "jurisdiction": "islamabad"}]
    sb2.tables["properties"] = [
        {"id": "p-1", "title": "Home", "property_type": "full_house", "status": "occupied", "city_id": 1, "area_id": 10}
    ]
    sb2.tables["leases"] = [{"id": "l-1", "property_id": "p-1", "landlord_id": "owner-1", "tenant_id": "t-1"}]
    sb2.tables["maintenance_tickets"] = [
        {"id": "tk-1", "lease_id": "l-1", "property_id": "p-1", "reported_by": "t-1", "description": "Leak", "status": "approved"}
    ]
    with pytest.raises(HTTPException) as exc2:
        maintenance_agent.decide_maintenance_ticket(
            sb2,  # type: ignore[arg-type]
            ticket_id="tk-1",
            landlord_id="owner-1",
            payload=TicketDecisionRequest(action="start_work", assigned_vendor_id="missing-vendor"),
        )
    assert exc2.value.status_code == 404


# ---------------------------------------------------------------------------
# 3.2 Zero-Is-Falsy Financial Boundaries Preserved
# ---------------------------------------------------------------------------
def test_3_2_zero_financial_boundaries_preserved() -> None:
    sb = _MiniSupabase()
    sb.tables["cities"] = [{"id": 1, "name": "Islamabad"}]
    sb.tables["vendors"] = [
        {
            "id": "v-free",
            "name": "Free Quote Electrician",
            "phone": "+923009998877",
            "specialty": "electrical",
            "city_id": 1,
            "service_areas": ["F-10"],
            "visit_fee_pkr": 0,
            "rating": 4.5,
            "is_available": True,
        }
    ]
    vendors = admin_service.list_admin_vendors(sb)  # type: ignore[arg-type]
    assert vendors[0].visit_fee_pkr == 0.0

    # Zero-deposit / zero-advance property drafts lease with 0 deposit and 0 advance
    sb.tables["areas"] = [{"id": 10, "city_id": 1, "name": "F-10", "jurisdiction": "islamabad"}]
    sb.tables["profiles"] = [
        {"id": "l-1", "full_name": "Landlord"},
        {"id": "t-1", "full_name": "Tenant"},
    ]
    sb.tables["properties"] = [
        {
            "id": "p-zero",
            "owner_id": "l-1",
            "title": "Zero Deposit Flat",
            "property_type": "apartment",
            "status": "active",
            "city_id": 1,
            "area_id": 10,
            "jurisdiction": "islamabad",
            "rent_amount": 50000,
            "security_deposit_months": 0,
            "advance_rent_months": 0,
            "area_size": 5,
            "area_unit": "marla",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "society_maintenance_fee": 0,
        }
    ]
    sb.tables["applications"] = [
        {
            "id": "app-zero",
            "property_id": "p-zero",
            "applicant_id": "t-1",
            "status": "accepted",
            "move_in_date": "2026-12-01",
            "intended_months": 11,
            "guarantors": [],
        }
    ]
    drafted = lease_service.create_lease_from_application(
        sb,  # type: ignore[arg-type]
        landlord_id="l-1",
        payload=LeaseCreateRequest(application_id="app-zero", annual_increment_pct=0.0),
    )
    assert drafted.security_deposit == 0.0
    assert drafted.advance_rent == 0.0
    assert drafted.annual_increment_pct == 0.0

    # Renewing a 0% increment lease preserves 0% increment (does NOT jump to 10%)
    sb.tables["leases"][0]["status"] = "active"
    renewed = payment_service.renew_lease(
        sb,  # type: ignore[arg-type]
        lease_id=drafted.id,
        landlord_id="l-1",
        payload=LeaseRenewRequest(),
    )
    assert renewed.annual_increment_pct == 0.0
    assert renewed.monthly_rent == 50000.0
