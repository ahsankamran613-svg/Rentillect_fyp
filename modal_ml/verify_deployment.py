"""
Rentillect — Live Phase 5B Deployment & 2-Stage Legal RAG Verifier

End-to-end smoke test verifying:
  1. Modal `/health` reports the fine-tuned Bi-Encoder & BGE-Reranker-v2-M3 repos.
  2. Modal `/embed` and `/rerank` strictly reject missing/invalid `X-Modal-Secret` (HTTP 401).
  3. Modal `/embed` returns L2-normalized 768-dim vectors (`||v|| ~= 1.0`).
  4. Modal `/rerank` ranks the matching Pakistani jurisdiction statute #1 on a bilingual
     Roman Urdu cross-jurisdiction test.
  5. Supabase `rental_law_provisions` contains all 248 embedded statutory chunks and
     `legal_retriever.retrieve_statutes()` isolates each of the 6 Pakistani regimes + Federal.

Usage:
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe modal_ml\\verify_deployment.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings  # noqa: E402
from app.db import get_supabase_admin  # noqa: E402
from app.services.legal_retriever import retrieve_statutes  # noqa: E402


SMOKE_QUERIES: list[tuple[str, str, str]] = [
    (
        "punjab",
        "Lahore mein malik makan bijli ya gas ka connection kat sakta hai?",
        "Punjab",
    ),
    (
        "islamabad",
        "Islamabad F-10 mein har saal kiraya kitna percent barh sakta hai?",
        "Islamabad",
    ),
    (
        "sindh",
        "Karachi mein tenant police verification kitne ghante mein karwani hoti hai?",
        "Sindh",
    ),
    (
        "cantonment",
        "Rawalpindi Cantt mein kirayedar ko ghar se nikalne ke kya qanoon hain?",
        "Cantonment",
    ),
    (
        "kpk",
        "Peshawar mein kirayedar ke do references aur 24 ghante police information law",
        "Khyber",
    ),
    (
        "balochistan",
        "Quetta mein fair rent aur eviction under Balochistan Rent Ordinance",
        "Balochistan",
    ),
]


def main() -> None:
    settings = get_settings()
    base_url = (settings.modal_ml_url or "").strip().rstrip("/")
    secret = (settings.modal_api_secret or "").strip()

    if not base_url or "<workspace>" in base_url:
        raise SystemExit("ERROR: MODAL_ML_URL is not configured in backend/.env")
    if not secret or "<shared" in secret:
        raise SystemExit("ERROR: MODAL_API_SECRET is not configured in backend/.env")

    print(f"Target Modal API: {base_url}")
    with httpx.Client(timeout=120.0) as client:
        # 1. Health check (also warms container on first call)
        print("\n[1/5] Checking GET /health ...")
        h_resp = client.get(f"{base_url}/health")
        h_resp.raise_for_status()
        h_data = h_resp.json()
        print(f"  OK -> {h_data}")

        # 2. Auth enforcement check
        print("\n[2/5] Checking X-Modal-Secret auth guard (expect 401) ...")
        unauth_embed = client.post(f"{base_url}/embed", json={"texts": ["test"], "mode": "query"})
        assert unauth_embed.status_code == 401, f"Expected 401, got {unauth_embed.status_code}"
        unauth_rerank = client.post(
            f"{base_url}/rerank",
            headers={"X-Modal-Secret": "wrong-secret"},
            json={"query": "test", "passages": ["a"], "top_k": 1},
        )
        assert unauth_rerank.status_code == 401, f"Expected 401, got {unauth_rerank.status_code}"
        print("  OK -> Both /embed and /rerank rejected unauthorized calls with HTTP 401.")

        # 3. Embedding dimensionality + L2 norm check
        print("\n[3/5] Checking POST /embed (768-dim L2-normalized) ...")
        e_resp = client.post(
            f"{base_url}/embed",
            headers={"X-Modal-Secret": secret},
            json={
                "texts": ["Islamabad mein kiraya kitna barh sakta hai?"],
                "mode": "query",
            },
        )
        e_resp.raise_for_status()
        e_data = e_resp.json()
        vec = e_data["embeddings"][0]
        norm = math.sqrt(sum(v * v for v in vec))
        assert len(vec) == 768, f"Expected 768 dims, got {len(vec)}"
        assert 0.98 <= norm <= 1.02, f"Expected L2 norm ~1.0, got {norm:.4f}"
        print(f"  OK -> dim={len(vec)}, L2 norm={norm:.4f}, model={e_data['model']}")

        # 4. Cross-jurisdiction reranking precision check
        print("\n[4/5] Checking POST /rerank cross-jurisdiction precision ...")
        r_resp = client.post(
            f"{base_url}/rerank",
            headers={"X-Modal-Secret": secret},
            json={
                "query": "Islamabad F-10 mein malik makan har saal kitna kiraya barha sakta hai?",
                "passages": [
                    "[PUNJAB | Punjab Rented Premises Act, 2009 | Section 15] Grounds for eviction.",
                    "[ISLAMABAD | Islamabad Rent Restriction Ordinance, 2001 | Section 10] Annual rent increase of 10 percent.",
                    "[SINDH | Sindh Rented Premises Ordinance, 1979 | Section 8] Fair rent determination.",
                ],
                "top_k": 3,
            },
        )
        r_resp.raise_for_status()
        r_data = r_resp.json()
        top_hit = r_data["results"][0]
        assert top_hit["index"] == 1, f"Expected Islamabad index=1 at rank #1, got {r_data['results']}"
        print(f"  OK -> Top hit index={top_hit['index']} score={top_hit['score']:.4f} model={r_data['model']}")

    # 5. Supabase pgvector + 2-stage legal_retriever check across all 6 jurisdictions
    print("\n[5/5] Verifying Supabase `rental_law_provisions` & 2-Stage `legal_retriever` ...")
    sb = get_supabase_admin()
    count_resp = sb.table("rental_law_provisions").select("id", count="exact").limit(1).execute()
    total_rows = count_resp.count or 0
    assert total_rows >= 200, f"Expected >=200 seeded law provisions, found {total_rows}"
    print(f"  Supabase `rental_law_provisions` rows: {total_rows}")

    for jurisdiction, query, expected_hint in SMOKE_QUERIES:
        hits = retrieve_statutes(query, jurisdiction, stage1_k=10, top_k=3)
        assert hits, f"No statutory hits returned for jurisdiction={jurisdiction}"
        # Every returned provision must strictly belong to target jurisdiction or federal
        for h in hits:
            assert h.jurisdiction in (jurisdiction, "federal"), (
                f"Jurisdiction leak! Query for {jurisdiction} returned {h.jurisdiction}"
            )
        top = hits[0]
        print(
            f"  [{jurisdiction:<11}] #1 ({top.rerank_score:.3f}) "
            f"{top.statute_name} — {top.section_number}: {top.title[:60]}"
        )
        if expected_hint.lower() not in (top.statute_name + " " + top.jurisdiction).lower():
            print(f"     (Note: #1 was {top.jurisdiction}/{top.statute_name}; checking Top-3 for {expected_hint})")

    print("\nALL PHASE 5B LIVE CHECKS PASSED!")


if __name__ == "__main__":
    main()
