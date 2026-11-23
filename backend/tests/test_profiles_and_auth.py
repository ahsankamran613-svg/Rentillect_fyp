"""
Rentillect — Parameterized Auth, Profile & RBAC Tests (Phase 1 / Milestone M1)

Validates JWT verification, auto-provisioning on first login, Pakistani CNIC /
phone / IBAN regex enforcement, dual-role self-grant rules (blocking `admin`),
suspended-account 403 responses, and Admin route RBAC.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TEST_JWT_SECRET = "rentillect-phase1-unit-test-secret-32b"


class FakeQuery:
    """In-memory query builder stub mimicking the Supabase PostgREST client."""

    def __init__(self, db: FakeSupabase, table_name: str) -> None:
        self._db = db
        self._table = table_name
        self._op = "select"
        self._filters: dict[str, Any] = {}
        self._payload: dict[str, Any] | None = None
        self._head = False

    def select(self, *_args: Any, count: str | None = None, head: bool = False) -> FakeQuery:
        self._op = "select"
        self._head = head or (count == "exact")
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

    def eq(self, col: str, val: Any) -> FakeQuery:
        self._filters[col] = val
        return self

    def limit(self, _n: int) -> FakeQuery:
        return self

    def execute(self) -> SimpleNamespace:
        rows = self._db.tables.setdefault(self._table, [])
        if self._op == "select":
            matched = [
                row for row in rows
                if all(row.get(k) == v for k, v in self._filters.items())
            ]
            return SimpleNamespace(data=matched, count=len(matched))

        if self._op == "insert" and self._payload is not None:
            record = dict(self._payload)
            if self._table == "profiles":
                record.setdefault("account_status", "active")
                record.setdefault("suspension_reason", None)
            rows.append(record)
            return SimpleNamespace(data=[record], count=1)

        if self._op == "upsert" and self._payload is not None:
            if self._table == "user_roles":
                exists = any(
                    r.get("user_id") == self._payload.get("user_id")
                    and r.get("role") == self._payload.get("role")
                    for r in rows
                )
                if not exists:
                    rows.append(dict(self._payload))
                return SimpleNamespace(data=[dict(self._payload)], count=1)
            rows.append(dict(self._payload))
            return SimpleNamespace(data=[dict(self._payload)], count=1)

        if self._op == "update" and self._payload is not None:
            updated = []
            for row in rows:
                if all(row.get(k) == v for k, v in self._filters.items()):
                    row.update(self._payload)
                    updated.append(dict(row))
            return SimpleNamespace(data=updated, count=len(updated))

        return SimpleNamespace(data=[], count=0)


class FakeSupabase:
    """Minimal in-memory Supabase table store for M1 unit tests."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {
            "profiles": [],
            "user_roles": [],
            "properties": [],
            "applications": [],
            "leases": [],
            "disputes": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _mint_jwt(
    user_id: str,
    *,
    email: str = "ali@example.pk",
    metadata: dict[str, Any] | None = None,
    secret: str = TEST_JWT_SECRET,
    expired: bool = False,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(hours=1)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "exp": int(exp.timestamp()),
        "user_metadata": metadata or {},
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeSupabase]:
    """Configure FastAPI TestClient wired to an in-memory Supabase stub and test JWT secret."""
    fake_db = FakeSupabase()
    test_settings = Settings(
        supabase_url="https://demo.supabase.co",
        supabase_service_role_key="service-role-test",
        supabase_jwt_secret=TEST_JWT_SECRET,
    )
    monkeypatch.setattr("app.dependencies.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.dependencies.get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr("app.routers.profiles.get_supabase_admin", lambda: fake_db)
    client = TestClient(create_app())
    return client, fake_db


# ---------------------------------------------------------------------------
# 1. Pakistani CNIC Validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("cnic", "expected_status"),
    [
        ("37405-1234567-1", 200),
        ("61101-9876543-2", 200),
        ("42101-0000001-9", 200),
        ("3740512345671", 422),      # missing dashes
        ("3740-1234567-1", 422),     # too short prefix
        ("37405-123456-1", 422),     # 12 digits
        ("37405-1234567-12", 422),   # 14 digits
        ("ABCDE-1234567-1", 422),    # non-numeric
    ],
)
def test_profile_cnic_validation(
    env: tuple[TestClient, FakeSupabase],
    cnic: str,
    expected_status: int,
) -> None:
    """Validate 13-digit hyphenated NADRA CNIC format on PATCH /profiles/me."""
    client, fake_db = env
    uid = "user-cnic-1"
    fake_db.tables["profiles"].append({"id": uid, "full_name": "Ali Khan", "account_status": "active"})
    fake_db.tables["user_roles"].append({"user_id": uid, "role": "tenant"})

    token = _mint_jwt(uid)
    res = client.patch(
        "/api/v1/profiles/me",
        json={"cnic": cnic},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == expected_status
    if expected_status == 200:
        assert res.json()["cnic"] == cnic


# ---------------------------------------------------------------------------
# 2. Pakistani Mobile Phone Validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("phone", "expected_status", "expected_normalized"),
    [
        ("+923001234567", 200, "+923001234567"),
        ("+92 321 9876543", 200, "+923219876543"),
        ("03001234567", 200, "03001234567"),
        ("0345-7654321", 200, "03457654321"),
        ("+92211234567", 422, None),   # landline, not 3XX mobile
        ("0300123456", 422, None),     # too short
        ("+14155550199", 422, None),   # non-Pakistani country code
        ("not-a-phone", 422, None),
    ],
)
def test_profile_phone_validation(
    env: tuple[TestClient, FakeSupabase],
    phone: str,
    expected_status: int,
    expected_normalized: str | None,
) -> None:
    """Validate Pakistani +92/03 mobile numbers on PATCH /profiles/me."""
    client, fake_db = env
    uid = "user-phone-1"
    fake_db.tables["profiles"].append({"id": uid, "full_name": "Sara Ahmed", "account_status": "active"})
    fake_db.tables["user_roles"].append({"user_id": uid, "role": "landlord"})

    token = _mint_jwt(uid)
    res = client.patch(
        "/api/v1/profiles/me",
        json={"phone": phone},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == expected_status
    if expected_status == 200:
        assert res.json()["phone"] == expected_normalized


# ---------------------------------------------------------------------------
# 3. Pakistani IBAN Validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("iban", "expected_status", "expected_normalized"),
    [
        ("PK36SCBL0000001123456702", 200, "PK36SCBL0000001123456702"),
        ("pk36 mezn 0002 1201 0123 4567", 200, "PK36MEZN0002120101234567"),
        ("PK36SCBL000000112345", 422, None),       # too short
        ("US36SCBL0000001123456702", 422, None),   # wrong country prefix
        ("PKAASCBL0000001123456702", 422, None),   # non-digit check digits
    ],
)
def test_profile_iban_validation(
    env: tuple[TestClient, FakeSupabase],
    iban: str,
    expected_status: int,
    expected_normalized: str | None,
) -> None:
    """Validate 24-character Pakistani IBAN format on PATCH /profiles/me."""
    client, fake_db = env
    uid = "user-iban-1"
    fake_db.tables["profiles"].append({"id": uid, "full_name": "Bilal Tariq", "account_status": "active"})
    fake_db.tables["user_roles"].append({"user_id": uid, "role": "landlord"})

    token = _mint_jwt(uid)
    res = client.patch(
        "/api/v1/profiles/me",
        json={"bank_name": "Meezan Bank", "iban": iban},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == expected_status
    if expected_status == 200:
        assert res.json()["iban"] == expected_normalized


# ---------------------------------------------------------------------------
# 4. Dual-Role Self-Grant & Admin Privilege Escalation Block
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("starting_roles", "requested_role", "expected_status", "expected_roles"),
    [
        (["tenant"], "landlord", 200, {"tenant", "landlord"}),
        (["landlord"], "tenant", 200, {"landlord", "tenant"}),
        (["tenant"], "admin", 403, {"tenant"}),
        (["landlord"], "admin", 403, {"landlord"}),
        (["tenant"], "superadmin", 422, {"tenant"}),
        (["admin"], "landlord", 403, {"admin"}),
    ],
)
def test_role_grant_rules(
    env: tuple[TestClient, FakeSupabase],
    starting_roles: list[str],
    requested_role: str,
    expected_status: int,
    expected_roles: set[str],
) -> None:
    """Confirm landlord/tenant dual-role unlock works and `admin` self-grant returns 403."""
    client, fake_db = env
    uid = f"user-role-{requested_role}"
    fake_db.tables["profiles"].append({"id": uid, "full_name": "Hina Malik", "account_status": "active"})
    for r in starting_roles:
        fake_db.tables["user_roles"].append({"user_id": uid, "role": r})

    token = _mint_jwt(uid)
    res = client.post(
        "/api/v1/profiles/me/roles",
        json={"role": requested_role},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == expected_status
    stored_roles = {row["role"] for row in fake_db.tables["user_roles"] if row["user_id"] == uid}
    assert stored_roles == expected_roles


# ---------------------------------------------------------------------------
# 5. Suspended Account Rejection & Admin RBAC
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("account_status", "reason", "expected_status"),
    [
        ("active", None, 200),
        ("suspended", "Fraudulent CNIC submission", 403),
        ("suspended", None, 403),
    ],
)
def test_suspended_account_rejection(
    env: tuple[TestClient, FakeSupabase],
    account_status: str,
    reason: str | None,
    expected_status: int,
) -> None:
    """Verify suspended users are blocked with 403 + reason across protected routes."""
    client, fake_db = env
    uid = "user-status-1"
    fake_db.tables["profiles"].append(
        {
            "id": uid,
            "full_name": "Usman Raza",
            "account_status": account_status,
            "suspension_reason": reason,
        }
    )
    fake_db.tables["user_roles"].append({"user_id": uid, "role": "tenant"})

    token = _mint_jwt(uid)
    res = client.get("/api/v1/profiles/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == expected_status
    if expected_status == 403:
        body = res.json()
        assert body["detail"] == "Account suspended"
        assert body["reason"]


@pytest.mark.parametrize(
    ("roles", "expected_status"),
    [
        (["admin"], 200),
        (["landlord"], 403),
        (["tenant"], 403),
        (["landlord", "tenant"], 403),
    ],
)
def test_admin_route_rbac(
    env: tuple[TestClient, FakeSupabase],
    roles: list[str],
    expected_status: int,
) -> None:
    """Verify `/api/v1/admin/*` allows only Admin accounts and returns 403 for others."""
    client, fake_db = env
    uid = "user-rbac-1"
    fake_db.tables["profiles"].append({"id": uid, "full_name": "Admin Check", "account_status": "active"})
    for r in roles:
        fake_db.tables["user_roles"].append({"user_id": uid, "role": r})

    token = _mint_jwt(uid)
    res = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("auth_header", "expected_status"),
    [
        (None, 401),
        ("Bearer not-a-jwt", 401),
        ("Bearer " + _mint_jwt("u1", secret="wrong-secret-key-at-least-32-bytes-long"), 401),
        ("Bearer " + _mint_jwt("u1", expired=True), 401),
    ],
)
def test_invalid_jwt_rejected(
    env: tuple[TestClient, FakeSupabase],
    auth_header: str | None,
    expected_status: int,
) -> None:
    """Verify missing, malformed, wrong-secret, and expired JWTs are rejected with 401."""
    client, _ = env
    headers = {"Authorization": auth_header} if auth_header else {}
    res = client.get("/api/v1/profiles/me", headers=headers)
    assert res.status_code == expected_status


def test_first_login_autoprovisions_profile_and_ignores_admin_metadata(
    env: tuple[TestClient, FakeSupabase],
) -> None:
    """First GET /profiles/me auto-creates profile row and never auto-grants `admin`."""
    client, _ = env
    token_tenant = _mint_jwt(
        "new-tenant-1",
        email="zara@example.pk",
        metadata={"full_name": "Zara Noor", "initial_role": "tenant"},
    )
    res_tenant = client.get("/api/v1/profiles/me", headers={"Authorization": f"Bearer {token_tenant}"})
    assert res_tenant.status_code == 200
    assert res_tenant.json()["profile"]["full_name"] == "Zara Noor"
    assert res_tenant.json()["roles"] == ["tenant"]

    # Spoofed admin metadata must be ignored
    token_spoof = _mint_jwt(
        "spoof-admin-1",
        email="spoof@example.pk",
        metadata={"full_name": "Spoof User", "initial_role": "admin"},
    )
    res_spoof = client.get("/api/v1/profiles/me", headers={"Authorization": f"Bearer {token_spoof}"})
    assert res_spoof.status_code == 200
    assert res_spoof.json()["roles"] == []
