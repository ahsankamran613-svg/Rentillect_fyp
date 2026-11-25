"""
Rentillect — Contrastive Pair & Hard-Negative Generator (Phase 5A / Module 6)

Generates 1,500–2,000+ bilingual (English legal, lease-clause audit, and Roman
Urdu) query–section pairs from `ml_training/data/legal_corpus.json` using the
Google Gemini API (`google-genai` structured JSON output), then mines explicit
cross-jurisdiction and intra-jurisdiction hard negatives for 2-stage retrieval
training:
  - Stage 1 Bi-Encoder (`intfloat/multilingual-e5-base`):
      `ml_training/data/bi_encoder_train.jsonl`
      `ml_training/data/bi_encoder_val.jsonl`
  - Stage 2 Cross-Encoder Reranker (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`):
      `ml_training/data/reranker_train.jsonl`
      `ml_training/data/reranker_val.jsonl`

Stratified strictly 80% train / 20% validation across all 7 jurisdictions and
all 3 query styles (`english_qa`, `clause_audit`, `roman_urdu`) with zero
duplicate query leakage between splits.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import get_settings  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"
CORPUS_PATH = DATA_DIR / "legal_corpus.json"
CACHE_PATH = DATA_DIR / "raw_queries_cache.json"

BI_TRAIN_PATH = DATA_DIR / "bi_encoder_train.jsonl"
BI_VAL_PATH = DATA_DIR / "bi_encoder_val.jsonl"
RR_TRAIN_PATH = DATA_DIR / "reranker_train.jsonl"
RR_VAL_PATH = DATA_DIR / "reranker_val.jsonl"
SPLIT_SUMMARY_PATH = DATA_DIR / "dataset_summary.json"

SEED = 42

# Pakistani city/area anchors per jurisdiction to make queries realistic
JURISDICTION_CITY_HINTS: dict[str, str] = {
    "punjab": "Lahore, Rawalpindi (Satellite Town / Bahria Town), Multan, Faisalabad (Punjab)",
    "sindh": "Karachi (Gulshan-e-Iqbal / PECHS), Hyderabad (Sindh)",
    "islamabad": "Islamabad (F-10, E-11, G-11, I-8, ICT)",
    "kpk": "Peshawar (Hayatabad, University Town), Abbottabad (KPK / KP)",
    "balochistan": "Quetta (Jinnah Town, Model Town), Balochistan",
    "cantonment": "Rawalpindi Cantt, Lahore Cantt, Clifton Cantt, DHA Karachi CBC, Peshawar Cantt (Cantonment)",
    "federal": "anywhere in Pakistan (federal / nationwide tenancy rule)",
}


class SectionQueries(BaseModel):
    """Structured query batch generated for a single statutory section."""

    chunk_id: str = Field(..., description="Exact chunk id from the input list.")
    english_qa: list[str] = Field(
        ...,
        min_length=3,
        max_length=3,
        description="3 realistic English landlord/tenant legal questions targeting this exact section.",
    )
    clause_audit: list[str] = Field(
        ...,
        min_length=2,
        max_length=2,
        description="2 lease-agreement clause excerpts or compliance audit checks that trigger this section.",
    )
    roman_urdu: list[str] = Field(
        ...,
        min_length=3,
        max_length=3,
        description="3 natural Pakistani Roman Urdu (or Urdu-English code-switched) questions targeting this section.",
    )


class BatchQueryResponse(BaseModel):
    """Top-level structured output for a batch of statutory sections."""

    items: list[SectionQueries]


def format_passage(chunk: dict[str, Any]) -> str:
    """
    Canonical passage representation shared across training, evaluation, Modal
    `/embed`, and Supabase `rental_law_provisions` seeding.
    """
    return (
        f"[{chunk['jurisdiction'].upper()} | {chunk['statute_name']} | {chunk['section_number']}] "
        f"{chunk['title']}: {chunk['content']}"
    )


def normalize_query(q: str) -> str:
    """Normalize query text for exact/near-duplicate leakage detection."""
    return re.sub(r"[^a-z0-9]+", " ", q.lower()).strip()


def call_gemini_for_batch(
    client: genai.Client,
    model_chain: list[str],
    batch: list[dict[str, Any]],
) -> dict[str, dict[str, list[str]]]:
    """Generate 8 diverse bilingual queries per statutory chunk via Gemini Structured JSON."""
    payload = [
        {
            "chunk_id": c["id"],
            "jurisdiction": c["jurisdiction"],
            "city_examples": JURISDICTION_CITY_HINTS.get(c["jurisdiction"], "Pakistan"),
            "statute_name": c["statute_name"],
            "section_number": c["section_number"],
            "title": c["title"],
            "category": c["category"],
            "content": c["content"][:1500],
        }
        for c in batch
    ]

    prompt = (
        "You are a Pakistani property-law dataset curator building training data for a "
        "bilingual (English + Roman Urdu) legal retriever.\n"
        "For EACH statutory chunk in the JSON array below, generate EXACTLY 8 diverse, "
        "non-repetitive search queries that this exact statutory section answers:\n"
        "1. `english_qa` (3 items): Practical questions asked by Pakistani landlords or tenants "
        "in clear English. Include realistic city/jurisdiction context from `city_examples` in at least 2 of the 3 "
        "(so cross-jurisdiction distinction is learnable), without copying the section number verbatim in every query.\n"
        "2. `clause_audit` (2 items): Realistic tenancy agreement (Kiraya Nama) clauses or "
        "contract-review audit queries (e.g., 'Lease clause allows landlord to cut gas/electricity on 3 days rent delay in Lahore' "
        "or 'Check legality of 20% yearly rent hike in Islamabad residential lease').\n"
        "3. `roman_urdu` (3 items): Authentic everyday Pakistani Roman Urdu or Hinglish/Urdu-English "
        "code-switched queries as typed on WhatsApp by tenants/landlords (e.g., "
        "'Lahore mein malik makan bijli ka meter kat sakta hai?', "
        "'Rawalpindi Cantt mein kiraya kitna barh sakta hai?', "
        "'11 mahine ke agreement ke baad security deposit wapas kab milta hai?'). "
        "Include city/province mentions naturally in at least 2 of the 3.\n\n"
        "RULES:\n"
        "- Return one item for EVERY `chunk_id` provided.\n"
        "- Never repeat the exact same sentence across styles.\n"
        "- Stay strictly faithful to the legal substance of each section.\n\n"
        f"INPUT CHUNKS:\n{json.dumps(payload, ensure_ascii=False)}"
    )

    last_err: Exception | None = None
    for model_name in model_chain:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=BatchQueryResponse,
                        temperature=0.65,
                    ),
                )
                parsed = BatchQueryResponse.model_validate_json(resp.text)
                result: dict[str, dict[str, list[str]]] = {}
                for item in parsed.items:
                    result[item.chunk_id] = {
                        "english_qa": [q.strip() for q in item.english_qa if q.strip()],
                        "clause_audit": [q.strip() for q in item.clause_audit if q.strip()],
                        "roman_urdu": [q.strip() for q in item.roman_urdu if q.strip()],
                    }
                if result:
                    # Promote the working model to the front of model_chain for subsequent batches
                    if model_chain[0] != model_name:
                        model_chain.remove(model_name)
                        model_chain.insert(0, model_name)
                    return result
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                err_str = str(exc)
                # Advance immediately on 404 or 503 high-demand spikes instead of sleeping repeatedly
                if any(code in err_str for code in ("404", "NOT_FOUND", "503", "UNAVAILABLE")):
                    print(f"  [fallback] model={model_name} unavailable, switching model...")
                    break
                wait_s = 1.5 * (attempt + 1)
                print(f"  [retry] model={model_name} attempt={attempt + 1} err={err_str[:100]} (sleep {wait_s}s)")
                time.sleep(wait_s)

    raise RuntimeError(f"All Gemini models failed for batch: {last_err}")


def fallback_queries_for_chunk(chunk: dict[str, Any]) -> dict[str, list[str]]:
    """Deterministic fallback generator used only if Gemini fails for a specific chunk."""
    jur = chunk["jurisdiction"]
    city = JURISDICTION_CITY_HINTS.get(jur, "Pakistan").split(",")[0]
    title = chunk["title"]
    statute = chunk["statute_name"]
    return {
        "english_qa": [
            f"What does {jur.title()} tenancy law say about {title.lower()}?",
            f"In {city}, what are landlord and tenant rights regarding {title.lower()}?",
            f"Legal rule under {statute} for {title.lower()}",
        ],
        "clause_audit": [
            f"Lease clause check in {city}: compliance with statutory rules on {title.lower()}",
            f"Audit tenancy agreement provision relating to {title.lower()} under {jur} rent law",
        ],
        "roman_urdu": [
            f"{city} mein {title.lower()} ke baray mein kirayedar aur malik makan ka qanoon kya hai?",
            f"{jur} rent law mein {title.lower()} ka kya rule hai?",
            f"Kiraya nama mein {title.lower()} ki shart qanooni taur par sahi hai ya nahi?",
        ],
    }


def mine_hard_negatives(
    pos_chunk: dict[str, Any],
    all_chunks: list[dict[str, Any]],
    by_category: dict[str, list[dict[str, Any]]],
    by_jurisdiction: dict[str, list[dict[str, Any]]],
    rng: random.Random,
    num_negatives: int = 4,
) -> list[dict[str, Any]]:
    """
    Mine explicit multi-tier hard negatives for a positive statutory section:
      1. Cross-jurisdiction same-category sections (2-3 negatives):
         Forces the model to separate Punjab vs Sindh vs ICT vs KP vs Balochistan vs Cantt!
      2. Same-jurisdiction different-section distractors (1-2 negatives):
         Forces the model to pick the exact section rather than matching jurisdiction keywords alone.
    """
    pos_id = pos_chunk["id"]
    pos_jur = pos_chunk["jurisdiction"]
    pos_cat = pos_chunk["category"]

    # Tier 1: Same legal category, DIFFERENT jurisdiction (strongest hard negatives)
    cross_jur_same_cat = [
        c
        for c in by_category.get(pos_cat, [])
        if c["id"] != pos_id and c["jurisdiction"] != pos_jur
    ]
    # Tier 2: Same jurisdiction, DIFFERENT section (intra-statute distractors)
    same_jur_other = [
        c
        for c in by_jurisdiction.get(pos_jur, [])
        if c["id"] != pos_id
    ]
    # Tier 3: Any other section across corpus (safety fallback)
    other_any = [c for c in all_chunks if c["id"] != pos_id]

    picked: list[dict[str, Any]] = []
    picked_ids: set[str] = {pos_id}

    def add_sample(pool: list[dict[str, Any]], k: int) -> None:
        avail = [c for c in pool if c["id"] not in picked_ids]
        if not avail:
            return
        chosen = rng.sample(avail, min(k, len(avail)))
        for c in chosen:
            picked.append(c)
            picked_ids.add(c["id"])

    # Prefer 2 cross-jurisdiction same-category + 2 same-jurisdiction distractors
    add_sample(cross_jur_same_cat, 2)
    add_sample(same_jur_other, 2)
    if len(picked) < num_negatives:
        add_sample(cross_jur_same_cat, num_negatives - len(picked))
    if len(picked) < num_negatives:
        add_sample(other_any, num_negatives - len(picked))

    return picked[:num_negatives]


def build_datasets(batch_size: int = 6, offline_only: bool = False) -> None:
    """Orchestrate query synthesis, hard-negative mining, and stratified 80/20 splits."""
    if not CORPUS_PATH.exists():
        raise FileNotFoundError(
            f"{CORPUS_PATH} not found. Run `python ml_training/01_build_legal_corpus.py` first."
        )

    corpus: list[dict[str, Any]] = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    chunk_map = {c["id"]: c for c in corpus}
    print(f"Loaded {len(corpus)} statutory chunks from {CORPUS_PATH}")

    # Load existing query cache so interrupted runs resume cleanly
    cache: dict[str, dict[str, list[str]]] = {}
    if CACHE_PATH.exists():
        cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        print(f"Loaded {len(cache)} cached chunk query sets from {CACHE_PATH}")

    missing_chunks = [c for c in corpus if c["id"] not in cache]
    print(f"Chunks needing query generation: {len(missing_chunks)}")

    if missing_chunks:
        settings = get_settings()
        if not offline_only and settings.gemini_api_key:
            client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=45_000),
            )
            # Use the workspace's configured ordered Gemini model fallback chain
            model_chain = list(settings.gemini_model_chain)
            print(f"Using Gemini model chain: {model_chain}")

            total_batches = (len(missing_chunks) + batch_size - 1) // batch_size
            for b_idx in range(0, len(missing_chunks), batch_size):
                batch = missing_chunks[b_idx : b_idx + batch_size]
                batch_no = (b_idx // batch_size) + 1
                print(f"  Batch {batch_no}/{total_batches} ({len(batch)} chunks)...", end=" ", flush=True)
                try:
                    gen = call_gemini_for_batch(client, model_chain, batch)
                    got = 0
                    for c in batch:
                        if c["id"] in gen:
                            cache[c["id"]] = gen[c["id"]]
                            got += 1
                        else:
                            cache[c["id"]] = fallback_queries_for_chunk(c)
                    print(f"ok ({got}/{len(batch)} via Gemini)")
                except Exception as exc:  # noqa: BLE001
                    print(f"FAILED ({str(exc)[:100]}), using fallback for batch")
                    for c in batch:
                        cache[c["id"]] = fallback_queries_for_chunk(c)

                # Persist cache after every batch so progress is never lost
                CACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.35)
        else:
            print("Running in offline fallback mode...")
            for c in missing_chunks:
                cache[c["id"]] = fallback_queries_for_chunk(c)
            CACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")

    # Index corpus for hard-negative mining
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_jurisdiction: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in corpus:
        by_category[c["category"]].append(c)
        by_jurisdiction[c["jurisdiction"]].append(c)

    rng = random.Random(SEED)

    # Deduplicate all queries globally to prevent any exact-string leakage across splits
    seen_norm_queries: set[str] = set()
    train_records: list[dict[str, Any]] = []
    val_records: list[dict[str, Any]] = []

    # Stratified 80/20 split per chunk & balanced across query styles:
    # Out of 8 queries per chunk (3 english_qa, 2 clause_audit, 3 roman_urdu),
    # rotate which 20% styles go to validation so val has ~37% english_qa, ~25% clause_audit, ~38% roman_urdu!
    for chunk_idx, chunk in enumerate(corpus):
        q_bundle = cache.get(chunk["id"]) or fallback_queries_for_chunk(chunk)
        chunk_items: list[tuple[str, str]] = []
        for style in ("english_qa", "clause_audit", "roman_urdu"):
            for q_text in q_bundle.get(style, []):
                norm = normalize_query(q_text)
                if len(norm) < 10 or norm in seen_norm_queries:
                    continue
                seen_norm_queries.add(norm)
                chunk_items.append((style, q_text.strip()))

        if not chunk_items:
            continue

        # Deterministically select ~20% of this chunk's queries for held-out validation
        # ensuring every jurisdiction & style is represented evenly with zero query leakage.
        by_style: dict[str, list[str]] = defaultdict(list)
        for style, q_text in chunk_items:
            by_style[style].append(q_text)

        val_pairs: list[tuple[str, str]] = []
        train_pairs: list[tuple[str, str]] = []

        # Rotate validation style selection across chunks to hit exact ~20% overall
        mod = chunk_idx % 5
        val_quota = {
            0: {"english_qa": 1, "clause_audit": 0, "roman_urdu": 1},  # 2/8
            1: {"english_qa": 0, "clause_audit": 1, "roman_urdu": 1},  # 2/8
            2: {"english_qa": 1, "clause_audit": 0, "roman_urdu": 0},  # 1/8
            3: {"english_qa": 0, "clause_audit": 1, "roman_urdu": 0},  # 1/8
            4: {"english_qa": 1, "clause_audit": 0, "roman_urdu": 1},  # 2/8
        }[mod]

        for style, q_list in by_style.items():
            q_copy = list(q_list)
            rng.shuffle(q_copy)
            k_val = min(val_quota.get(style, 0), max(0, len(q_copy) - 1))
            for q in q_copy[:k_val]:
                val_pairs.append((style, q))
            for q in q_copy[k_val:]:
                train_pairs.append((style, q))

        pos_passage = format_passage(chunk)

        for split_name, pair_list, target_list in (
            ("train", train_pairs, train_records),
            ("val", val_pairs, val_records),
        ):
            for style, q_text in pair_list:
                neg_chunks = mine_hard_negatives(
                    chunk, corpus, by_category, by_jurisdiction, rng, num_negatives=4
                )
                target_list.append(
                    {
                        "query": q_text,
                        "query_style": style,
                        "jurisdiction": chunk["jurisdiction"],
                        "category": chunk["category"],
                        "positive_id": chunk["id"],
                        "positive_passage": pos_passage,
                        "hard_negative_ids": [n["id"] for n in neg_chunks],
                        "hard_negative_passages": [format_passage(n) for n in neg_chunks],
                        "split": split_name,
                    }
                )

    # Zero-leakage assertion
    train_q_set = {normalize_query(r["query"]) for r in train_records}
    val_q_set = {normalize_query(r["query"]) for r in val_records}
    overlap = train_q_set & val_q_set
    assert len(overlap) == 0, f"Leakage detected! {len(overlap)} overlapping queries."

    rng.shuffle(train_records)
    rng.shuffle(val_records)

    # Write Stage 1 Bi-Encoder datasets (anchor, positive, hard_negative triplets + metadata)
    def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
        with path.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    write_jsonl(BI_TRAIN_PATH, train_records)
    write_jsonl(BI_VAL_PATH, val_records)

    # Build Stage 2 Cross-Encoder Reranker datasets:
    # 1 positive (label=1.0) + 3 explicit hard negatives (label=0.0) per query
    def expand_reranker_rows(records: list[dict[str, Any]], neg_per_pos: int = 3) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for rec in records:
            rows.append(
                {
                    "query": rec["query"],
                    "passage": rec["positive_passage"],
                    "label": 1.0,
                    "jurisdiction": rec["jurisdiction"],
                    "query_style": rec["query_style"],
                    "chunk_id": rec["positive_id"],
                }
            )
            for neg_id, neg_text in zip(
                rec["hard_negative_ids"][:neg_per_pos],
                rec["hard_negative_passages"][:neg_per_pos],
            ):
                rows.append(
                    {
                        "query": rec["query"],
                        "passage": neg_text,
                        "label": 0.0,
                        "jurisdiction": rec["jurisdiction"],
                        "query_style": rec["query_style"],
                        "chunk_id": neg_id,
                    }
                )
        rng.shuffle(rows)
        return rows

    rr_train = expand_reranker_rows(train_records, neg_per_pos=3)
    rr_val = expand_reranker_rows(val_records, neg_per_pos=3)
    write_jsonl(RR_TRAIN_PATH, rr_train)
    write_jsonl(RR_VAL_PATH, rr_val)

    total_pairs = len(train_records) + len(val_records)
    summary = {
        "total_corpus_chunks": len(corpus),
        "total_query_section_pairs": total_pairs,
        "bi_encoder_train_pairs": len(train_records),
        "bi_encoder_val_pairs": len(val_records),
        "val_ratio": round(len(val_records) / max(1, total_pairs), 4),
        "reranker_train_examples": len(rr_train),
        "reranker_val_examples": len(rr_val),
        "train_by_jurisdiction": dict(sorted(Counter(r["jurisdiction"] for r in train_records).items())),
        "val_by_jurisdiction": dict(sorted(Counter(r["jurisdiction"] for r in val_records).items())),
        "train_by_style": dict(sorted(Counter(r["query_style"] for r in train_records).items())),
        "val_by_style": dict(sorted(Counter(r["query_style"] for r in val_records).items())),
        "zero_query_leakage_verified": True,
    }
    SPLIT_SUMMARY_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== Contrastive Dataset Generation Complete ===")
    print(json.dumps(summary, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Rentillect bilingual legal retrieval pairs.")
    parser.add_argument("--batch-size", type=int, default=6, help="Chunks per Gemini API call.")
    parser.add_argument("--offline", action="store_true", help="Skip Gemini and use deterministic fallback.")
    args = parser.parse_args()
    build_datasets(batch_size=args.batch_size, offline_only=args.offline)


if __name__ == "__main__":
    main()
