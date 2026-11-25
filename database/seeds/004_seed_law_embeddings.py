"""
Rentillect — Seed Pakistani Law Embeddings into Supabase pgvector (Phase 5B)

Reads the structured statutory chunks from `ml_training/data/legal_corpus.json`,
embeds each passage in batches via the deployed Modal.com `/embed` endpoint
(`mode="passage"` — enforcing E5 `"passage: "` prefix), and upserts/replaces all
rows in the Supabase `rental_law_provisions` table.

Prerequisites:
  1. Complete Colab Pro training (Phase 5A) and deploy `modal_ml/app.py`.
  2. Set `MODAL_ML_URL`, `MODAL_API_SECRET`, `SUPABASE_URL`, and
     `SUPABASE_SERVICE_ROLE_KEY` in `backend/.env`.

Usage:
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe database\\seeds\\004_seed_law_embeddings.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings  # noqa: E402
from app.db import get_supabase_admin  # noqa: E402

CORPUS_PATH = ROOT_DIR / "ml_training" / "data" / "legal_corpus.json"


def format_passage(chunk: dict[str, Any]) -> str:
    """Canonical passage string identical to training and runtime retrieval."""
    return (
        f"[{chunk['jurisdiction'].upper()} | {chunk['statute_name']} | {chunk['section_number']}] "
        f"{chunk['title']}: {chunk['content']}"
    )


def embed_passages_via_modal(
    modal_url: str,
    modal_secret: str,
    passages: list[str],
    batch_size: int = 32,
) -> list[list[float]]:
    """Call Modal `/embed` (`mode='passage'`) in batches and return 768-dim vectors."""
    endpoint = f"{modal_url.rstrip('/')}/embed"
    headers = {"X-Modal-Secret": modal_secret}
    all_embeddings: list[list[float]] = []

    with httpx.Client(timeout=120.0) as client:
        for start in range(0, len(passages), batch_size):
            batch = passages[start : start + batch_size]
            resp = client.post(
                endpoint,
                headers=headers,
                json={"texts": batch, "mode": "passage"},
            )
            resp.raise_for_status()
            data = resp.json()
            vecs = data["embeddings"]
            if len(vecs) != len(batch):
                raise RuntimeError(f"Expected {len(batch)} embeddings, got {len(vecs)}")
            all_embeddings.extend(vecs)
            print(f"  Embedded {min(start + batch_size, len(passages))}/{len(passages)} statutory sections...")

    return all_embeddings


def seed_law_embeddings(replace_existing: bool = True, batch_size: int = 32) -> None:
    """Embed all statutory corpus chunks and write them into `rental_law_provisions`."""
    settings = get_settings()
    if not settings.has_supabase_credentials:
        raise RuntimeError("Supabase credentials missing in backend/.env")
    if not settings.modal_ml_url or not settings.modal_api_secret:
        raise RuntimeError("MODAL_ML_URL and MODAL_API_SECRET must be set in backend/.env")
    if not CORPUS_PATH.exists():
        raise FileNotFoundError(
            f"{CORPUS_PATH} not found. Run `python ml_training/01_build_legal_corpus.py` first."
        )

    corpus: list[dict[str, Any]] = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(corpus)} statutory sections from {CORPUS_PATH}")

    passages = [format_passage(c) for c in corpus]
    embeddings = embed_passages_via_modal(
        settings.modal_ml_url,
        settings.modal_api_secret,
        passages,
        batch_size=batch_size,
    )

    sb = get_supabase_admin()
    if replace_existing:
        print("Clearing existing rows in `rental_law_provisions` for clean re-seed...")
        sb.table("rental_law_provisions").delete().gt("id", 0).execute()

    rows = [
        {
            "jurisdiction": chunk["jurisdiction"],
            "statute_name": chunk["statute_name"][:200],
            "section_number": chunk["section_number"][:60],
            "title": chunk["title"][:255],
            "category": chunk["category"],
            "content": chunk["content"],
            "is_precedent": bool(chunk.get("is_precedent", False)),
            "embedding": emb,
        }
        for chunk, emb in zip(corpus, embeddings)
    ]

    for start in range(0, len(rows), 50):
        chunk_rows = rows[start : start + 50]
        sb.table("rental_law_provisions").insert(chunk_rows).execute()
        print(f"  Inserted {min(start + 50, len(rows))}/{len(rows)} rows into Supabase pgvector...")

    print(f"SUCCESS! Seeded {len(rows)} Pakistani statutory provisions with 768-dim embeddings.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Pakistani law embeddings into Supabase pgvector.")
    parser.add_argument("--append", action="store_true", help="Append instead of replacing existing rows.")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    seed_law_embeddings(replace_existing=not args.append, batch_size=args.batch_size)


if __name__ == "__main__":
    main()
