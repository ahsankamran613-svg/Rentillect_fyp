"""
Rentillect — Modal.com 2-Stage Legal ML HTTP Client (Phase 5C / Module 6)

Calls the deployed Modal microservice (`modal_ml/app.py`) over HTTPS with the
shared `X-Modal-Secret` header so Render FastAPI stays PyTorch-free (<200MB RAM):
  - `embed_texts(texts, mode="query"|"passage")` -> 768-dim vectors
  - `rerank_passages(query, passages, top_k=3)` -> sorted `[(index, score), ...]`

Raises `ModalMLUnavailableError` on configuration, auth, timeout, or upstream
failure so callers return HTTP 503 instead of fabricated fallback results.
"""

from __future__ import annotations

import logging
from typing import Literal

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = 90.0
_MAX_ATTEMPTS = 2


def _post_with_retry(
    endpoint: str,
    secret: str,
    payload: dict,
    timeout: float,
) -> dict:
    """POST JSON to Modal with one clean retry on transient timeout / 502-504."""
    last_exc: Exception | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    endpoint,
                    headers={"X-Modal-Secret": secret},
                    json=payload,
                )
                if resp.status_code in (502, 503, 504) and attempt < _MAX_ATTEMPTS:
                    logger.warning("Modal %s returned %s; retrying once.", endpoint, resp.status_code)
                    continue
                resp.raise_for_status()
                return resp.json()
        except httpx.TimeoutException as exc:
            last_exc = exc
            if attempt < _MAX_ATTEMPTS:
                logger.warning("Modal %s timed out on attempt %d; retrying once.", endpoint, attempt)
                continue
            raise
        except Exception as exc:
            last_exc = exc
            raise
    raise RuntimeError(f"Modal request failed: {last_exc}")


class ModalMLUnavailableError(RuntimeError):
    """Raised when Modal ML service is unconfigured, unreachable, or returns an error."""


def _get_modal_config() -> tuple[str, str]:
    """Validate and return `(base_url, secret)` from backend settings."""
    settings = get_settings()
    url = (settings.modal_ml_url or "").strip().rstrip("/")
    secret = (settings.modal_api_secret or "").strip()
    if not url or "<workspace>" in url:
        raise ModalMLUnavailableError("MODAL_ML_URL is not configured in backend/.env")
    if not secret or "<shared" in secret:
        raise ModalMLUnavailableError("MODAL_API_SECRET is not configured in backend/.env")
    return url, secret


def embed_texts(
    texts: list[str],
    mode: Literal["query", "passage"] = "query",
    timeout: float = _DEFAULT_TIMEOUT,
) -> list[list[float]]:
    """
    Embed a batch of texts into 768-dim L2-normalized vectors via Modal `/embed`.

    The Modal service enforces E5 `"query: "` and `"passage: "` prefixes based on `mode`.
    """
    if not texts:
        return []

    base_url, secret = _get_modal_config()
    endpoint = f"{base_url}/embed"

    try:
        payload = _post_with_retry(
            endpoint,
            secret,
            {"texts": texts, "mode": mode},
            timeout=timeout,
        )
        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ModalMLUnavailableError(
                f"Modal /embed returned invalid vector count (expected {len(texts)})"
            )
        return embeddings
    except ModalMLUnavailableError:
        raise
    except Exception as exc:
        logger.error("Modal /embed failed: %s", exc)
        raise ModalMLUnavailableError(f"Modal /embed unavailable: {exc}") from exc


def rerank_passages(
    query: str,
    passages: list[str],
    top_k: int = 3,
    timeout: float = _DEFAULT_TIMEOUT,
) -> list[dict[str, float | int]]:
    """
    Rerank candidate statutory passages against `query` via Modal `/rerank`.

    Returns up to `top_k` items formatted as `{"index": int, "score": float}`.
    """
    if not passages:
        return []

    base_url, secret = _get_modal_config()
    endpoint = f"{base_url}/rerank"
    k = max(1, min(top_k, len(passages)))

    try:
        payload = _post_with_retry(
            endpoint,
            secret,
            {"query": query, "passages": passages, "top_k": k},
            timeout=timeout,
        )
        results = payload.get("results")
        if not isinstance(results, list):
            raise ModalMLUnavailableError("Modal /rerank returned malformed results")
        return results
    except ModalMLUnavailableError:
        raise
    except Exception as exc:
        logger.error("Modal /rerank failed: %s", exc)
        raise ModalMLUnavailableError(f"Modal /rerank unavailable: {exc}") from exc
