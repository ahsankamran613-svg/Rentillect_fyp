"""
Rentillect — Parameterized Gemini Fallback Client Tests (Core AI Service)

Verifies ordered model fallback across:
  gemini-3.5-flash-lite -> gemini-3.1-flash-lite -> gemini-2.5-flash-lite
using the same API key, fast-fail on auth/client errors, and clean
`GeminiUnavailableError` when all models fail (zero fake fallback).
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.services.gemini_client import (
    GeminiUnavailableError,
    generate_content_with_fallback,
)


class _FakeApiError(Exception):
    """Lightweight stub simulating a google-genai APIError with an HTTP code."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def test_default_model_chain_order() -> None:
    """Confirm default settings enforce the exact 3-model live fallback order."""
    settings = Settings(_env_file=None)
    assert settings.gemini_model_chain == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash",
    ]


@pytest.mark.parametrize(
    ("failures_before_success", "expected_model", "expected_calls"),
    [
        (0, "gemini-3.5-flash-lite", ["gemini-3.5-flash-lite"]),
        (
            1,
            "gemini-3.1-flash-lite",
            ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        ),
        (
            2,
            "gemini-3.5-flash",
            [
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-3.5-flash",
            ],
        ),
        (
            3,
            "gemini-3.5-flash-lite",
            [
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-3.5-flash",
                "gemini-3.5-flash-lite",
            ],
        ),
    ],
)
def test_fallback_chain_progression(
    monkeypatch: pytest.MonkeyPatch,
    failures_before_success: int,
    expected_model: str,
    expected_calls: list[str],
) -> None:
    """Verify retryable 429/503 errors cascade cleanly to the next model and retry round."""
    called_models: list[str] = []

    def fake_generate_content(*, model: str, contents: object, config: object = None) -> object:
        called_models.append(model)
        if len(called_models) <= failures_before_success:
            raise _FakeApiError(429, "RESOURCE_EXHAUSTED")
        return SimpleNamespace(text=f"ok from {model}")

    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = fake_generate_content
    monkeypatch.setattr("app.services.gemini_client.get_gemini_client", lambda: fake_client)

    chain = [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash",
    ]
    response, model_used = generate_content_with_fallback(
        "ping", models=chain, retry_backoff_seconds=0.0
    )

    assert model_used == expected_model
    assert response.text == f"ok from {expected_model}"
    assert called_models == expected_calls


def test_all_models_fail_raises_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify total chain failure raises GeminiUnavailableError (no fake fallback)."""
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = _FakeApiError(503, "UNAVAILABLE")
    monkeypatch.setattr("app.services.gemini_client.get_gemini_client", lambda: fake_client)

    with pytest.raises(GeminiUnavailableError, match="All Gemini models in fallback chain failed"):
        generate_content_with_fallback(
            "ping",
            models=["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"],
            retry_backoff_seconds=0.0,
        )


@pytest.mark.parametrize("status_code", [400, 401, 403])
def test_non_retryable_errors_fail_fast(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
) -> None:
    """Verify client/auth errors do not waste calls on fallback models."""
    called_models: list[str] = []

    def fake_generate_content(*, model: str, contents: object, config: object = None) -> object:
        called_models.append(model)
        raise _FakeApiError(status_code, "client/auth error")

    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = fake_generate_content
    monkeypatch.setattr("app.services.gemini_client.get_gemini_client", lambda: fake_client)

    with pytest.raises(_FakeApiError):
        generate_content_with_fallback(
            "ping",
            models=["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"],
        )

    assert called_models == ["gemini-3.5-flash-lite"]


@pytest.mark.parametrize(
    ("ocr_key", "task", "expected_api_key"),
    [
        ("ocr-secret-key", "ocr", "ocr-secret-key"),
        ("ocr-secret-key", "default", "primary-secret-key"),
        ("", "ocr", "primary-secret-key"),
    ],
)
def test_ocr_task_uses_dedicated_key_with_fallback_to_primary(
    monkeypatch: pytest.MonkeyPatch,
    ocr_key: str,
    task: str,
    expected_api_key: str,
) -> None:
    """`task='ocr'` routes to `GEMINI_OCR_API_KEY` when set and falls back to `GEMINI_API_KEY`."""
    from app.services import gemini_client

    gemini_client.get_gemini_client.cache_clear()
    captured: dict[str, str] = {}

    class _FakeGenaiClient:
        def __init__(self, *, api_key: str) -> None:
            captured["api_key"] = api_key

    monkeypatch.setattr(
        gemini_client,
        "get_settings",
        lambda: Settings(_env_file=None, gemini_api_key="primary-secret-key", gemini_ocr_api_key=ocr_key),
    )
    monkeypatch.setattr(gemini_client.genai, "Client", _FakeGenaiClient)

    try:
        gemini_client.get_gemini_client(task)  # type: ignore[arg-type]
        assert captured["api_key"] == expected_api_key
    finally:
        gemini_client.get_gemini_client.cache_clear()
