"""
Rentillect — 2-Stage Jurisdiction-Aware Legal Retriever (Phase 5C / Module 6 & 8)

Implements Rentillect's two-stage Pakistani statutory RAG pipeline:
  1. Stage 1 (Bi-Encoder Recall): Embeds the query via Modal `/embed`
     (`mode="query"`, enforcing E5 `"query: "` prefix) and runs the Supabase
     `match_law_provisions(query_embedding, target_jurisdiction, match_count=10)`
     RPC, strictly isolating the property's jurisdiction + federal baseline laws.
  2. Stage 2 (Cross-Encoder Precision): Sends the Top-10 candidates to Modal
     `/rerank` (`BAAI/bge-reranker-v2-m3` fine-tuned) and
     returns the Top-K highest-scoring verified statutory sections.
"""

from __future__ import annotations

import logging
from typing import Any

from app.db import get_supabase_admin
from app.models.lease_ai import RetrievedLawProvision
from app.services.modal_client import embed_texts, rerank_passages

logger = logging.getLogger(__name__)


# Cap statutory passage length sent to Stage-2 CPU cross-encoder (O(L^2) attention)
# while preserving jurisdiction tag, statute header, title, and core operative text.
_RERANK_PASSAGE_CONTENT_CHARS = 900


def format_law_passage(row: dict[str, Any]) -> str:
    """Format a `rental_law_provisions` row identically to training & indexing."""
    content = str(row.get("content", "") or "")[:_RERANK_PASSAGE_CONTENT_CHARS]
    return (
        f"[{str(row.get('jurisdiction', '')).upper()} | "
        f"{row.get('statute_name', '')} | {row.get('section_number', '')}] "
        f"{row.get('title', '')}: {content}"
    )


def retrieve_statutes(
    query: str,
    jurisdiction: str,
    stage1_k: int = 10,
    top_k: int = 3,
) -> list[RetrievedLawProvision]:
    """
    Retrieve the Top-K jurisdiction-filtered Pakistani statutory provisions for `query`.

    Args:
        query: English legal query, lease clause excerpt, or Roman Urdu question.
        jurisdiction: Property/lease legal regime (`punjab`, `sindh`, `islamabad`,
            `kpk`, `balochistan`, `cantonment`, or `federal`).
        stage1_k: Number of dense candidates fetched from Supabase `pgvector`.
        top_k: Final number of reranked provisions returned.

    Returns:
        List of up to `top_k` `RetrievedLawProvision` objects sorted by reranker score.
    """
    query_clean = query.strip()
    if not query_clean:
        return []

    # Stage 1: Dense embedding via Modal Bi-Encoder (`mode="query"`)
    query_vec = embed_texts([query_clean], mode="query")[0]

    sb = get_supabase_admin()
    if sb is None:
        raise RuntimeError("Database client is not configured.")
    rpc_resp = sb.rpc(
        "match_law_provisions",
        {
            "query_embedding": query_vec,
            "target_jurisdiction": jurisdiction,
            "match_count": stage1_k,
        },
    ).execute()
    candidates: list[dict[str, Any]] = rpc_resp.data or []
    if not candidates:
        logger.warning(
            "match_law_provisions returned 0 rows for jurisdiction=%s (has 004_seed_law_embeddings.py run?)",
            jurisdiction,
        )
        return []

    # Stage 2: Cross-Encoder precision reranking via Modal `/rerank`
    passages = [format_law_passage(row) for row in candidates]
    reranked = rerank_passages(query_clean, passages, top_k=min(top_k, len(candidates)))

    results: list[RetrievedLawProvision] = []
    for item in reranked:
        idx = int(item["index"])
        if 0 <= idx < len(candidates):
            row = candidates[idx]
            results.append(
                RetrievedLawProvision(
                    id=row.get("id"),
                    jurisdiction=row["jurisdiction"],
                    statute_name=row["statute_name"],
                    section_number=row["section_number"],
                    title=row["title"],
                    category=row["category"],
                    content=row["content"],
                    is_precedent=bool(row.get("is_precedent", False)),
                    similarity=row.get("similarity"),
                    rerank_score=float(item["score"]),
                )
            )
    return results
