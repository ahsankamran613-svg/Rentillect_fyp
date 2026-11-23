"""
Rentillect — Parameterized Health & CORS Tests (Phase 0 / Milestone M0)

Verifies `/api/v1/health` across connected, unconfigured, and failing DB states,
as well as CORS preflight enforcement for allowed vs disallowed origins.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.parametrize(
    ("mock_mode", "expected_status", "expected_db", "expected_cities"),
    [
        ("connected_6", "ok", "connected", 6),
        ("connected_0", "ok", "connected", 0),
        ("unconfigured", "degraded", "unconfigured", 0),
        ("db_error", "degraded", "error", 0),
    ],
)
def test_health_endpoint_states(
    monkeypatch: pytest.MonkeyPatch,
    mock_mode: str,
    expected_status: str,
    expected_db: str,
    expected_cities: int,
) -> None:
    """Verify `/api/v1/health` reports accurate DB status and city count."""
    if mock_mode == "unconfigured":
        monkeypatch.setattr("app.routers.health.get_supabase_admin", lambda: None)
    elif mock_mode == "db_error":
        fake_client = MagicMock()
        fake_client.table.side_effect = RuntimeError("connection refused")
        monkeypatch.setattr("app.routers.health.get_supabase_admin", lambda: fake_client)
    else:
        count = 6 if mock_mode == "connected_6" else 0
        fake_client = MagicMock()
        (
            fake_client.table.return_value.select.return_value.execute.return_value
        ) = SimpleNamespace(count=count, data=[])
        monkeypatch.setattr("app.routers.health.get_supabase_admin", lambda: fake_client)

    client = TestClient(create_app())
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == expected_status
    assert body["db"] == expected_db
    assert body["cities_count"] == expected_cities


@pytest.mark.parametrize(
    ("origin", "should_allow"),
    [
        ("http://localhost:3000", True),
        ("https://malicious-site.example", False),
    ],
)
def test_cors_headers(origin: str, should_allow: bool) -> None:
    """Verify CORS allows configured frontend origins and rejects unknown origins."""
    client = TestClient(create_app())
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )

    allow_origin = response.headers.get("access-control-allow-origin")
    if should_allow:
        assert allow_origin == origin
    else:
        assert allow_origin is None
