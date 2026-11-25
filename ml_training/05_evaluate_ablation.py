"""
Rentillect — 4-Way Legal Retrieval Ablation Benchmark (Phase 5A / Chapter 4 Thesis)

Evaluates four retrieval systems on the held-out 20% stratified validation set
(`ml_training/data/bi_encoder_val.jsonl`, 397 queries) against the full
248-section Pakistani tenancy statutory corpus (`ml_training/data/legal_corpus.json`):

  1. Lexical Baseline:         TF-IDF sublinear n-gram cosine retrieval
  2. Zero-Shot Multilingual:   `intfloat/multilingual-e5-base` (untrained)
  3. Fine-Tuned Bi-Encoder:    `<hf_user>/rentillect-pak-legal-e5-base`
  4. 2-Stage Legal Pipeline:   Fine-Tuned Bi-Encoder (Top-15) -> Fine-Tuned
                               BGE-Reranker-v2-M3 (`rentillect-pak-legal-reranker`)

Outputs thesis-ready metrics (`ablation_metrics.json`, `ablation_summary.csv`)
and 6 publication-ready 300-DPI PNG charts to `ml_training/results/`:
  1. `ablation_01_overall_comparison.png`      (4-Way MRR@5, NDCG@5, R@1, R@3, R@5)
  2. `ablation_02_by_language_style.png`       (English Q&A vs Clause Audit vs Roman Urdu)
  3. `ablation_03_by_jurisdiction.png`         (All 7 Pakistani Legal Regimes)
  4. `ablation_04_recall_at_k_curve.png`       (Recall@K curve for K = 1, 2, 3, 5, 10)
  5. `ablation_05_by_law_category_heatmap.png` (10 Pakistani Law Categories x 4 Systems)
  6. `ablation_06_rank_distribution.png`       (Rank #1 vs #2-3 vs #4-5 vs Missed >5)
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "results"
BASE_E5_MODEL = "intfloat/multilingual-e5-base"


def format_passage(chunk: dict[str, Any]) -> str:
    """Canonical passage text matching training and Modal `/embed`."""
    return (
        f"[{chunk['jurisdiction'].upper()} | {chunk['statute_name']} | {chunk['section_number']}] "
        f"{chunk['title']}: {chunk['content']}"
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read newline-delimited JSON records."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def compute_ir_metrics(ranked_ids_per_query: list[list[str]], gold_ids: list[str]) -> dict[str, float]:
    """Compute MRR@5, NDCG@5, Recall@1/2/3/5/10, and rank distribution shares."""
    mrr5, ndcg5 = [], []
    r1, r2, r3, r5, r10 = [], [], [], [], []

    for ranked, gold in zip(ranked_ids_per_query, gold_ids):
        top5 = ranked[:5]
        if gold in top5:
            rank = top5.index(gold) + 1
            mrr5.append(1.0 / rank)
            ndcg5.append(1.0 / math.log2(rank + 1))
        else:
            mrr5.append(0.0)
            ndcg5.append(0.0)

        r1.append(1.0 if gold in ranked[:1] else 0.0)
        r2.append(1.0 if gold in ranked[:2] else 0.0)
        r3.append(1.0 if gold in ranked[:3] else 0.0)
        r5.append(1.0 if gold in ranked[:5] else 0.0)
        r10.append(1.0 if gold in ranked[:10] else 0.0)

    n = max(1, len(gold_ids))
    return {
        "MRR@5": round(sum(mrr5) / n, 4),
        "NDCG@5": round(sum(ndcg5) / n, 4),
        "Recall@1": round(sum(r1) / n, 4),
        "Recall@2": round(sum(r2) / n, 4),
        "Recall@3": round(sum(r3) / n, 4),
        "Recall@5": round(sum(r5) / n, 4),
        "Recall@10": round(sum(r10) / n, 4),
    }


def compute_rank_buckets(ranked_ids_per_query: list[list[str]], gold_ids: list[str]) -> dict[str, float]:
    """Compute percentage of queries whose gold statute lands at Rank 1, 2-3, 4-5, or >5."""
    c_r1 = c_r23 = c_r45 = c_miss = 0
    for ranked, gold in zip(ranked_ids_per_query, gold_ids):
        if gold in ranked[:1]:
            c_r1 += 1
        elif gold in ranked[1:3]:
            c_r23 += 1
        elif gold in ranked[3:5]:
            c_r45 += 1
        else:
            c_miss += 1
    n = max(1, len(gold_ids))
    return {
        "rank_1": round(100.0 * c_r1 / n, 2),
        "rank_2_3": round(100.0 * c_r23 / n, 2),
        "rank_4_5": round(100.0 * c_r45 / n, 2),
        "missed_gt5": round(100.0 * c_miss / n, 2),
    }


def evaluate_tfidf_baseline(
    queries: list[str],
    corpus_ids: list[str],
    corpus_texts: list[str],
    top_k: int = 15,
) -> list[list[str]]:
    """System 1: Sublinear TF-IDF lexical baseline (unigrams + bigrams)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    vectorizer = TfidfVectorizer(
        lowercase=True,
        sublinear_tf=True,
        ngram_range=(1, 2),
        max_features=30000,
    )
    corpus_mat = vectorizer.fit_transform(corpus_texts)
    query_mat = vectorizer.transform(queries)
    sims = cosine_similarity(query_mat, corpus_mat)

    ranked_all: list[list[str]] = []
    for row in sims:
        top_idx = np.argsort(-row)[:top_k]
        ranked_all.append([corpus_ids[i] for i in top_idx])
    return ranked_all


def evaluate_bi_encoder(
    model_name_or_path: str,
    queries: list[str],
    corpus_ids: list[str],
    corpus_texts: list[str],
    hf_token: str | None = None,
    top_k: int = 15,
    batch_size: int = 64,
) -> tuple[list[list[str]], list[list[int]]]:
    """Evaluate an E5 Bi-Encoder enforcing mandatory `'query: '` and `'passage: '` prefixes."""
    import torch
    from sentence_transformers import SentenceTransformer

    print(f"  Loading Bi-Encoder: {model_name_or_path}")
    model = SentenceTransformer(model_name_or_path, token=hf_token)

    prefixed_passages = [f"passage: {t}" for t in corpus_texts]
    prefixed_queries = [f"query: {q}" for q in queries]

    p_embs = model.encode(
        prefixed_passages,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    q_embs = model.encode(
        prefixed_queries,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=True,
        convert_to_numpy=True,
    )

    sims = np.matmul(q_embs, p_embs.T)
    ranked_ids: list[list[str]] = []
    ranked_indices: list[list[int]] = []
    for row in sims:
        top_idx = np.argsort(-row)[:top_k].tolist()
        ranked_indices.append(top_idx)
        ranked_ids.append([corpus_ids[i] for i in top_idx])

    del model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return ranked_ids, ranked_indices


def evaluate_two_stage_reranker(
    reranker_name_or_path: str,
    queries: list[str],
    candidate_indices: list[list[int]],
    corpus_ids: list[str],
    corpus_texts: list[str],
    hf_token: str | None = None,
    batch_size: int = 32,
) -> list[list[str]]:
    """
    System 4: Rerank Top-K Bi-Encoder candidates using the fine-tuned Cross-Encoder
    (`BAAI/bge-reranker-v2-m3` base — raw `(query, passage)` pairs, FP16 on T4 GPU).
    """
    import torch
    from sentence_transformers import CrossEncoder

    print(f"  Loading Cross-Encoder Reranker: {reranker_name_or_path}")
    model_kwargs = {"torch_dtype": torch.float16} if torch.cuda.is_available() else {}
    reranker = CrossEncoder(
        reranker_name_or_path,
        token=hf_token,
        max_length=512,
        model_kwargs=model_kwargs,
    )

    flat_pairs: list[tuple[str, str]] = []
    spans: list[tuple[int, int]] = []
    cursor = 0
    for q, cand_idx in zip(queries, candidate_indices):
        for ci in cand_idx:
            flat_pairs.append((q, corpus_texts[ci]))
        spans.append((cursor, cursor + len(cand_idx)))
        cursor += len(cand_idx)

    with torch.inference_mode():
        flat_scores = reranker.predict(flat_pairs, batch_size=batch_size, show_progress_bar=True)

    reranked_ids: list[list[str]] = []
    for cand_idx, (start, end) in zip(candidate_indices, spans):
        scores = flat_scores[start:end]
        order = np.argsort(-scores)
        reranked_ids.append([corpus_ids[cand_idx[i]] for i in order])

    del reranker
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return reranked_ids


def compute_grouped_metrics(
    ranked_ids: list[list[str]],
    val_rows: list[dict[str, Any]],
    group_key: str,
) -> dict[str, dict[str, float]]:
    """Break down IR metrics by `query_style`, `jurisdiction`, or `category`."""
    buckets_ranked: dict[str, list[list[str]]] = defaultdict(list)
    buckets_gold: dict[str, list[str]] = defaultdict(list)

    for r_ids, row in zip(ranked_ids, val_rows):
        g = row[group_key]
        buckets_ranked[g].append(r_ids)
        buckets_gold[g].append(row["positive_id"])

    return {
        g: compute_ir_metrics(buckets_ranked[g], buckets_gold[g])
        for g in sorted(buckets_ranked.keys())
    }


def save_plots(results: dict[str, dict[str, Any]], out_dir: Path) -> None:
    """Generate 6 publication-ready Chapter 4 matplotlib charts (300 DPI PNG)."""
    import matplotlib.pyplot as plt

    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False

    system_names = list(results.keys())
    display_names = [
        "1. TF-IDF Baseline",
        "2. Zero-Shot Base E5",
        "3. Fine-Tuned Pak-Legal E5",
        "4. 2-Stage (E5 + BGE-v2-M3)",
    ][: len(system_names)]
    colors = ["#94a3b8", "#60a5fa", "#2563eb", "#059669"]

    # ------------------------------------------------------------------
    # Chart 1: Overall 4-Way Comparison across MRR@5, NDCG@5, R@1, R@3, R@5
    # ------------------------------------------------------------------
    metrics_to_plot = ["MRR@5", "NDCG@5", "Recall@1", "Recall@3", "Recall@5"]
    x = np.arange(len(metrics_to_plot))
    width = 0.19

    fig, ax = plt.subplots(figsize=(11.5, 5.6), dpi=300)
    for idx, (sys_name, label) in enumerate(zip(system_names, display_names)):
        vals = [results[sys_name]["overall"][m] * 100 for m in metrics_to_plot]
        offset = (idx - (len(system_names) - 1) / 2) * width
        bars = ax.bar(x + offset, vals, width, label=label, color=colors[idx])
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + 1.0,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=7.8,
                fontweight="bold",
            )

    ax.set_ylabel("Score (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        "Rentillect 4-Way Pakistani Legal Retrieval Ablation (Held-Out 20% Validation Set)",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(metrics_to_plot, fontsize=11)
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True, loc="upper left", ncol=2, fontsize=9)
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_01_overall_comparison.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 2: Cross-Lingual Generalization (English vs Clause Audit vs Roman Urdu)
    # ------------------------------------------------------------------
    styles = ["english_qa", "clause_audit", "roman_urdu"]
    style_labels = ["English Legal Q&A", "Lease Clause Audit", "Roman Urdu (Colloquial)"]
    x2 = np.arange(len(styles))

    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=300)
    for idx, (sys_name, label) in enumerate(zip(system_names, display_names)):
        vals = [results[sys_name]["by_style"].get(st, {}).get("MRR@5", 0.0) * 100 for st in styles]
        offset = (idx - (len(system_names) - 1) / 2) * width
        bars = ax.bar(x2 + offset, vals, width, label=label, color=colors[idx])
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + 1.0,
                f"{v:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontweight="bold",
            )

    ax.set_ylabel("MRR@5 (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        "Cross-Lingual Generalization: MRR@5 Across English, Clause Audit & Roman Urdu Queries",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.set_xticks(x2)
    ax.set_xticklabels(style_labels, fontsize=10.5)
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True, loc="upper left", ncol=2, fontsize=9)
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_02_by_language_style.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 3: Jurisdiction-Specific MRR@5 (Zero-Shot vs Fine-Tuned E5 vs 2-Stage)
    # ------------------------------------------------------------------
    jurisdictions = sorted(results[system_names[-1]]["by_jurisdiction"].keys())
    x3 = np.arange(len(jurisdictions))
    w3 = 0.25
    jur_systems = [system_names[1], system_names[2], system_names[3]]
    jur_labels = [display_names[1], display_names[2], display_names[3]]
    jur_colors = [colors[1], colors[2], colors[3]]

    fig, ax = plt.subplots(figsize=(11.5, 5.4), dpi=300)
    for idx, (s_key, lbl, col) in enumerate(zip(jur_systems, jur_labels, jur_colors)):
        vals = [results[s_key]["by_jurisdiction"].get(j, {}).get("MRR@5", 0.0) * 100 for j in jurisdictions]
        offset = (idx - 1) * w3
        bars = ax.bar(x3 + offset, vals, w3, label=lbl, color=col)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + 1.0,
                f"{v:.0f}%",
                ha="center",
                va="bottom",
                fontsize=7.5,
                fontweight="bold",
            )

    ax.set_ylabel("MRR@5 (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        "Jurisdiction-Specific Retrieval Accuracy Across All 7 Pakistani Legal Regimes",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.set_xticks(x3)
    ax.set_xticklabels([j.title() for j in jurisdictions], fontsize=10.5)
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True, loc="upper left", ncol=3, fontsize=9)
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_03_by_jurisdiction.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 4: Recall@K Curve (K = 1, 2, 3, 5, 10)
    # ------------------------------------------------------------------
    k_vals = [1, 2, 3, 5, 10]
    k_keys = ["Recall@1", "Recall@2", "Recall@3", "Recall@5", "Recall@10"]
    markers = ["s", "^", "o", "D"]

    fig, ax = plt.subplots(figsize=(9.8, 5.4), dpi=300)
    for idx, (sys_name, label) in enumerate(zip(system_names, display_names)):
        y_vals = [results[sys_name]["overall"][k] * 100 for k in k_keys]
        ax.plot(
            k_vals,
            y_vals,
            marker=markers[idx],
            linewidth=2.4,
            markersize=7,
            color=colors[idx],
            label=label,
        )
        for kv, yv in zip(k_vals, y_vals):
            # Place top curve (2-Stage) & TF-IDF above their lines; place FT-E5 & Zero-Shot below to prevent collisions
            above = idx in (0, 3)
            va = "bottom" if above else "top"
            dy = 1.6 if above else -2.0
            ax.text(kv, yv + dy, f"{yv:.1f}%", ha="center", va=va, fontsize=8, color=colors[idx], fontweight="bold")

    ax.axvline(3, color="#dc2626", linestyle=":", linewidth=1.4, alpha=0.75)
    ax.text(3.12, 22, "Top-3 sent to Gemini\n(Production RAG Cut)", color="#dc2626", fontsize=8.5, fontweight="bold")

    ax.set_xlabel("Top-K Retrieved Statutory Sections (K)", fontsize=11, fontweight="bold")
    ax.set_ylabel("Recall@K (%)", fontsize=11, fontweight="bold")
    ax.set_title(
        "Statutory Recall@K Trajectory Across Retrieval Stages (K = 1 to 10)",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.set_xticks(k_vals)
    ax.set_ylim(15, 106)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=True, loc="lower right", fontsize=9)
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_04_recall_at_k_curve.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 5: Pakistani Law Category Performance Heatmap (10 Categories x 4 Systems)
    # ------------------------------------------------------------------
    categories = sorted(results[system_names[-1]]["by_category"].keys())
    matrix = np.zeros((len(categories), len(system_names)), dtype=float)
    for r_idx, cat in enumerate(categories):
        for c_idx, sys_name in enumerate(system_names):
            matrix[r_idx, c_idx] = results[sys_name]["by_category"].get(cat, {}).get("MRR@5", 0.0) * 100

    fig, ax = plt.subplots(figsize=(10.2, 6.2), dpi=300)
    im = ax.imshow(matrix, cmap="YlGn", aspect="auto", vmin=0, vmax=100)
    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cbar.set_label("MRR@5 (%)", fontsize=10, fontweight="bold")

    wrapped_labels = [
        "1. TF-IDF\nBaseline",
        "2. Zero-Shot\nBase E5",
        "3. Fine-Tuned\nPak-Legal E5",
        "4. 2-Stage\n(E5 + BGE-v2-M3)",
    ][: len(display_names)]
    ax.set_xticks(np.arange(len(display_names)))
    ax.set_xticklabels(wrapped_labels, fontsize=9.5, fontweight="bold")
    ax.set_yticks(np.arange(len(categories)))
    ax.set_yticklabels([c.replace("_", " ").title() for c in categories], fontsize=9.5)

    for r_idx in range(len(categories)):
        for c_idx in range(len(system_names)):
            val = matrix[r_idx, c_idx]
            txt_color = "white" if val >= 65 else "#0f172a"
            ax.text(c_idx, r_idx, f"{val:.1f}%", ha="center", va="center", color=txt_color, fontsize=9, fontweight="bold")

    ax.set_title(
        "Statutory Topic Mastery: MRR@5 (%) Across All 10 Pakistani Rental Law Categories",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_05_by_law_category_heatmap.png", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 6: Gold Statute Rank Distribution (Stacked Bar: Rank 1, 2-3, 4-5, Missed >5)
    # ------------------------------------------------------------------
    bucket_keys = ["rank_1", "rank_2_3", "rank_4_5", "missed_gt5"]
    bucket_labels = ["Exact Rank #1", "Rank #2 – #3 (In Gemini Context)", "Rank #4 – #5", "Missed (> Top-5)"]
    bucket_colors = ["#059669", "#34d399", "#fbbf24", "#ef4444"]

    y_pos = np.arange(len(system_names))
    left = np.zeros(len(system_names))

    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=300)
    for b_key, b_lbl, b_col in zip(bucket_keys, bucket_labels, bucket_colors):
        widths = np.array([results[s]["rank_distribution"][b_key] for s in system_names])
        bars = ax.barh(y_pos, widths, left=left, height=0.55, label=b_lbl, color=b_col)
        for bar, w_val, l_val in zip(bars, widths, left):
            if w_val >= 3.8:
                txt_col = "white" if b_key in ("rank_1", "missed_gt5") else "#0f172a"
                ax.text(
                    l_val + w_val / 2,
                    bar.get_y() + bar.get_height() / 2,
                    f"{w_val:.1f}%",
                    ha="center",
                    va="center",
                    color=txt_col,
                    fontsize=9,
                    fontweight="bold",
                )
        left += widths

    ax.set_yticks(y_pos)
    ax.set_yticklabels(display_names, fontsize=10, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlabel("Share of Held-Out Validation Queries (%)", fontsize=10.5, fontweight="bold")
    ax.set_xlim(0, 100)
    ax.set_title(
        "Gold Statutory Section Rank Distribution Across All 4 Retrieval Systems",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    ax.legend(frameon=True, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=4, fontsize=8.8)
    plt.tight_layout()
    plt.savefig(out_dir / "ablation_06_rank_distribution.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def run_ablation(
    data_dir: Path,
    out_dir: Path,
    bi_encoder_repo: str,
    reranker_repo: str,
    hf_token: str | None,
    rerank_top_k: int = 15,
) -> dict[str, Any]:
    """Run all 4 retrieval systems and save thesis metrics + 6 publication-ready plots."""
    corpus = json.loads((data_dir / "legal_corpus.json").read_text(encoding="utf-8"))
    val_rows = load_jsonl(data_dir / "bi_encoder_val.jsonl")

    corpus_ids = [c["id"] for c in corpus]
    corpus_texts = [format_passage(c) for c in corpus]
    queries = [r["query"] for r in val_rows]
    gold_ids = [r["positive_id"] for r in val_rows]

    print(f"Loaded {len(corpus)} corpus chunks and {len(val_rows)} held-out validation queries.")
    out_dir.mkdir(parents=True, exist_ok=True)

    def pack(ranked_ids: list[list[str]]) -> dict[str, Any]:
        return {
            "overall": compute_ir_metrics(ranked_ids, gold_ids),
            "rank_distribution": compute_rank_buckets(ranked_ids, gold_ids),
            "by_style": compute_grouped_metrics(ranked_ids, val_rows, "query_style"),
            "by_jurisdiction": compute_grouped_metrics(ranked_ids, val_rows, "jurisdiction"),
            "by_category": compute_grouped_metrics(ranked_ids, val_rows, "category"),
        }

    results: dict[str, dict[str, Any]] = {}

    print("\n[1/4] Evaluating TF-IDF Lexical Baseline...")
    tfidf_ranked = evaluate_tfidf_baseline(queries, corpus_ids, corpus_texts, top_k=rerank_top_k)
    results["1_tfidf_baseline"] = pack(tfidf_ranked)

    print("\n[2/4] Evaluating Zero-Shot Base E5...")
    base_ranked, _ = evaluate_bi_encoder(
        BASE_E5_MODEL, queries, corpus_ids, corpus_texts, hf_token=hf_token, top_k=rerank_top_k
    )
    results["2_zero_shot_e5"] = pack(base_ranked)

    print("\n[3/4] Evaluating Fine-Tuned Pakistani Legal Bi-Encoder...")
    ft_ranked, ft_indices = evaluate_bi_encoder(
        bi_encoder_repo, queries, corpus_ids, corpus_texts, hf_token=hf_token, top_k=rerank_top_k
    )
    results["3_finetuned_bi_encoder"] = pack(ft_ranked)

    print(f"\n[4/4] Evaluating 2-Stage Pipeline (Top-{rerank_top_k} -> Fine-Tuned BGE-Reranker-v2-M3)...")
    stage2_ranked = evaluate_two_stage_reranker(
        reranker_repo, queries, ft_indices, corpus_ids, corpus_texts, hf_token=hf_token, batch_size=32
    )
    results["4_two_stage_reranked"] = pack(stage2_ranked)

    # Save JSON + CSV tables
    (out_dir / "ablation_metrics.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    csv_path = out_dir / "ablation_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["System", "MRR@5", "NDCG@5", "Recall@1", "Recall@2", "Recall@3", "Recall@5", "Recall@10"])
        for sys_name, data in results.items():
            ov = data["overall"]
            writer.writerow(
                [
                    sys_name,
                    ov["MRR@5"],
                    ov["NDCG@5"],
                    ov["Recall@1"],
                    ov["Recall@2"],
                    ov["Recall@3"],
                    ov["Recall@5"],
                    ov["Recall@10"],
                ]
            )

    save_plots(results, out_dir)

    print("\n================ 4-WAY ABLATION SUMMARY ================")
    print(f"{'System':<28} {'MRR@5':>8} {'NDCG@5':>8} {'R@1':>8} {'R@3':>8} {'R@5':>8} {'R@10':>8}")
    print("-" * 80)
    for sys_name, data in results.items():
        ov = data["overall"]
        print(
            f"{sys_name:<28} {ov['MRR@5']:>8.4f} {ov['NDCG@5']:>8.4f} "
            f"{ov['Recall@1']:>8.4f} {ov['Recall@3']:>8.4f} {ov['Recall@5']:>8.4f} {ov['Recall@10']:>8.4f}"
        )
    print(f"\nSaved metrics + 6 publication-ready 300-DPI charts to: {out_dir}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 4-way Rentillect legal retrieval ablation.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--bi-encoder-repo", type=str, required=True)
    parser.add_argument("--reranker-repo", type=str, required=True)
    parser.add_argument("--hf-token", type=str, default=os.environ.get("HF_TOKEN", ""))
    parser.add_argument("--rerank-top-k", type=int, default=15)
    args = parser.parse_args()

    run_ablation(
        data_dir=args.data_dir,
        out_dir=args.out_dir,
        bi_encoder_repo=args.bi_encoder_repo,
        reranker_repo=args.reranker_repo,
        hf_token=args.hf_token or None,
        rerank_top_k=args.rerank_top_k,
    )


if __name__ == "__main__":
    main()
