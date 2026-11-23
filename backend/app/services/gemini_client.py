"""
Rentillect — Gemini API Client with Ordered Model Fallback (Modules 4, 6 & 8)

Wraps the official `google-genai` SDK using a single `GEMINI_API_KEY` and
automatically falls back across the configured model chain:
  1. gemini-3.5-flash-lite
  2. gemini-3.1-flash-lite
  3. gemini-2.5-flash-lite

If every model in the chain fails, raises `GeminiUnavailableError` so callers
return HTTP 503 rather than fabricated fallback outputs.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from google import genai
from google.genai import errors as genai_errors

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


@lru_cache(maxsize=1)
def get_gemini_client() -> genai.Client:
    """Return a cached `google-genai` client initialized with `GEMINI_API_KEY`."""
    settings = get_settings()
    if not settings.gemini_api_key or "<" in settings.gemini_api_key:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured in backend/.env")
    return genai.Client(api_key=settings.gemini_api_key)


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
) -> tuple[Any, str]:
    """
    Call `client.models.generate_content` across the ordered Gemini model chain.

    Args:
        contents: Prompt string, multimodal parts, or `google-genai` content list.
        config: Optional `GenerateContentConfig` (e.g., Pydantic `response_schema`).
        models: Optional override list of model IDs; defaults to `settings.gemini_model_chain`.

    Returns:
        `(response, model_used)` tuple where `model_used` is the exact model ID that succeeded.

    Raises:
        GeminiUnavailableError: If the key is missing or every model in the chain fails.
    """
    client = get_gemini_client()
    model_chain = models if models is not None else get_settings().gemini_model_chain

    if not model_chain:
        raise GeminiUnavailableError("No Gemini models configured in fallback chain")

    errors_seen: list[str] = []

    for idx, model_name in enumerate(model_chain):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            if idx > 0:
                logger.info("Gemini fallback succeeded with model=%s", model_name)
            return response, model_name
        except Exception as exc:
            # Fail fast on non-retryable client/auth errors (e.g., 400 Bad Request, 401/403 Invalid Key)
            if isinstance(exc, genai_errors.APIError) and not _is_retryable_error(exc):
                raise
            if not _is_retryable_error(exc):
                raise

            errors_seen.append(f"{model_name}: {exc}")
            logger.warning(
                "Gemini model=%s failed (%s); trying next fallback if available.",
                model_name,
                exc,
            )

    raise GeminiUnavailableError(
        "All Gemini models in fallback chain failed: " + " | ".join(errors_seen)
    )
