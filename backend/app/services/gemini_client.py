"""
Rentillect — Gemini API Client with Ordered Model Fallback (Modules 4, 6 & 8)

Wraps the official `google-genai` SDK using a single `GEMINI_API_KEY` and
automatically falls back across the configured live model chain:
  1. gemini-3.5-flash-lite
  2. gemini-3.1-flash-lite
  3. gemini-3.5-flash

Includes one short backoff retry round on transient 429/503 demand spikes.
If every model in the chain fails, raises `GeminiUnavailableError` so callers
return HTTP 503 rather than fabricated fallback outputs.
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache
from typing import Any, Literal

from app.config import get_settings

logger = logging.getLogger(__name__)

# HTTP status codes that justify falling back to the next Gemini model
_RETRYABLE_STATUS_CODES = {404, 429, 500, 502, 503, 504}
_RETRYABLE_KEYWORDS = (
    "resource_exhausted",
    "rate limit",
    "quota",
    "overloaded",
    "unavailable",
    "deadline",
    "not_found",
)


class GeminiUnavailableError(RuntimeError):
    """Raised when Gemini is unconfigured or all models in the fallback chain fail."""


GeminiTask = Literal["default", "ocr"]


def __getattr__(name: str) -> Any:
    """Lazily expose `genai` on attribute access (preserves monkeypatch compatibility)."""
    if name == "genai":
        from google import genai as _genai

        globals()["genai"] = _genai
        return _genai
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


@lru_cache(maxsize=4)
def get_gemini_client(task: GeminiTask = "default") -> Any:
    """
    Return a cached `google-genai` client for `task`.

    When `task="ocr"`, uses `GEMINI_OCR_API_KEY` if configured (isolated quota for
    CNIC & scanned stamp-paper Vision OCR), falling back to `GEMINI_API_KEY`.
    """
    genai_mod = globals().get("genai")
    if genai_mod is None:
        from google import genai as _genai

        genai_mod = _genai
        globals()["genai"] = _genai

    settings = get_settings()
    if task == "ocr" and settings.gemini_ocr_api_key and "<" not in settings.gemini_ocr_api_key:
        return genai_mod.Client(api_key=settings.gemini_ocr_api_key)
    if not settings.gemini_api_key or "<" in settings.gemini_api_key:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured in backend/.env")
    return genai_mod.Client(api_key=settings.gemini_api_key)


def _is_retryable_error(exc: Exception) -> bool:
    """Return True if an exception represents quota, rate-limit, or transient model failure."""
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code in _RETRYABLE_STATUS_CODES

    message = str(exc).lower()
    return any(keyword in message for keyword in _RETRYABLE_KEYWORDS)


def generate_content_with_fallback(
    contents: Any,
    config: Any | None = None,
    models: list[str] | None = None,
    max_rounds: int = 2,
    retry_backoff_seconds: float = 2.0,
    task: GeminiTask = "default",
) -> tuple[Any, str]:
    """
    Call `client.models.generate_content` across the ordered Gemini model chain.

    Args:
        contents: Prompt string, multimodal parts, or `google-genai` content list.
        config: Optional `GenerateContentConfig` (e.g., Pydantic `response_schema`).
        models: Optional override list of model IDs; defaults to `settings.gemini_model_chain`.
        max_rounds: Number of full passes across the chain on transient 429/503 spikes.
        retry_backoff_seconds: Pause between retry rounds when all models hit transient errors.
        task: `"default"` (Legal AI / Maintenance) or `"ocr"` (CNIC & Scanned PDF Vision OCR).

    Returns:
        `(response, model_used)` tuple where `model_used` is the exact model ID that succeeded.

    Raises:
        GeminiUnavailableError: If the key is missing or every model in the chain fails.
    """
    client = get_gemini_client() if task == "default" else get_gemini_client(task)
    model_chain = models if models is not None else get_settings().gemini_model_chain

    if not model_chain:
        raise GeminiUnavailableError("No Gemini models configured in fallback chain")

    errors_seen: list[str] = []
    rounds = max(1, max_rounds)

    for round_idx in range(rounds):
        saw_transient = False
        for idx, model_name in enumerate(model_chain):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                if idx > 0 or round_idx > 0:
                    logger.info(
                        "Gemini fallback succeeded with model=%s (round=%d)",
                        model_name,
                        round_idx + 1,
                    )
                return response, model_name
            except Exception as exc:
                from google.genai import errors as genai_errors

                # Fail fast on non-retryable client/auth errors (e.g., 400 Bad Request, 401/403 Invalid Key)
                if isinstance(exc, genai_errors.APIError) and not _is_retryable_error(exc):
                    raise
                if not _is_retryable_error(exc):
                    raise

                code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                if code != 404 and "not_found" not in str(exc).lower():
                    saw_transient = True

                errors_seen.append(f"{model_name}: {exc}")
                logger.warning(
                    "Gemini model=%s failed (%s); trying next fallback if available.",
                    model_name,
                    exc,
                )

        if not saw_transient or round_idx + 1 >= rounds:
            break
        if retry_backoff_seconds > 0:
            time.sleep(retry_backoff_seconds)

    raise GeminiUnavailableError(
        "All Gemini models in fallback chain failed: " + " | ".join(errors_seen)
    )
