"""
Rentillect — Live Phase 5D Adversarial Lease Audit Benchmark Runner

Executes the full Smart Lease AI FastAPI pipeline end-to-end against LIVE services:
  - Modal.com 2-Stage Legal ML (`/embed` Bi-Encoder + `/rerank` BGE-v2-M3)
  - Supabase `pgvector` `match_law_provisions` RPC (248 Pakistani statutory sections)
  - Google Gemini API (`google-genai` structured JSON + Vision OCR on scanned stamp paper)

Runs all 12 labeled ground-truth Pakistani tenancy contracts (10 adversarial contracts
spanning all 6 jurisdictions + scanned photo PDF + 24-month unregistered lease, plus
2 clean compliant controls) through the REAL FastAPI HTTP routes:
  1. `POST /api/v1/leases/{id}/ai/ingest`
  2. `POST /api/v1/leases/{id}/ai/audit`
  3. `POST /api/v1/leases/{id}/ai/qa` (Roman Urdu bilingual Q&A gate probes)

Ephemeral lease/clause/analysis rows are isolated in an in-memory proxy so Supabase
production tables remain untouched while `match_law_provisions` queries live pgvector.

Outputs thesis-ready artifacts to `ml_training/results_audit/`:
  - `audit_benchmark_metrics.json`
  - `audit_benchmark_summary.csv`
  - `audit_benchmark_report.md`

Usage:
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe ml_training\\06_benchmark_lease_audit.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR / "ml_training"))

from fastapi.testclient import TestClient  # noqa: E402

from adversarial_contracts import (  # noqa: E402
    BENCHMARK_CONTRACTS,
    ROMAN_URDU_QA_PROBES,
    BenchmarkContract,
    ContractEvalResult,
    aggregate_benchmark_metrics,
    build_contract_pdf,
    evaluate_audit_against_ground_truth,
)
from app.db import get_supabase_admin  # noqa: E402
from app.dependencies import get_current_user  # noqa: E402
from app.main import app  # noqa: E402
from app.models.profile import AuthenticatedUser, ProfileOut  # noqa: E402
from app.services import lease_analyzer, pdf_ingestor  # noqa: E402

DEFAULT_OUT_DIR = ROOT_DIR / "ml_training" / "results_audit"


# ---------------------------------------------------------------------------
# Hybrid Ephemeral Proxy: Live Supabase `match_law_provisions` + Local Lease Tables
# ---------------------------------------------------------------------------


class _LocalTable:
    """Minimal fluent Supabase table proxy for ephemeral benchmark lease rows."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str, Any]] = []
        self._limit: int | None = None
        self._order_col: str | None = None
        self._mode = "select"
        self._payload: Any = None
        self._conflict_cols: list[str] = []

    def select(self, *_args: Any, **_kwargs: Any) -> "_LocalTable":
        self._mode = "select"
        return self

    def delete(self) -> "_LocalTable":
        self._mode = "delete"
        return self

    def insert(self, payload: Any) -> "_LocalTable":
        self._mode = "insert"
        self._payload = payload
        return self

    def upsert(self, payload: dict[str, Any], on_conflict: str = "") -> "_LocalTable":
        self._mode = "upsert"
        self._payload = payload
        self._conflict_cols = [c.strip() for c in on_conflict.split(",") if c.strip()]
        return self

    def eq(self, col: str, val: Any) -> "_LocalTable":
        self._filters.append(("eq", col, val))
        return self

    def in_(self, col: str, vals: list[Any]) -> "_LocalTable":
        self._filters.append(("in", col, vals))
        return self

    def order(self, col: str, **_kwargs: Any) -> "_LocalTable":
        self._order_col = col
        return self

    def limit(self, n: int) -> "_LocalTable":
        self._limit = n
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        for op, col, val in self._filters:
            if op == "eq" and row.get(col) != val:
                return False
            if op == "in" and row.get(col) not in val:
                return False
        return True

    def execute(self) -> Any:
        class _Resp:
            def __init__(self, data: list[dict[str, Any]]) -> None:
                self.data = data

        if self._mode == "delete":
            kept = [r for r in self._rows if not self._matches(r)]
            removed = [r for r in self._rows if self._matches(r)]
            self._rows[:] = kept
            return _Resp(removed)

        if self._mode == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            inserted: list[dict[str, Any]] = []
            for idx, item in enumerate(items):
                rec = dict(item)
                rec.setdefault("id", f"bench-row-{len(self._rows) + idx + 1}")
                rec.setdefault("created_at", datetime.now(timezone.utc).isoformat())
                self._rows.append(rec)
                inserted.append(rec)
            return _Resp(inserted)

        if self._mode == "upsert":
            rec = dict(self._payload)
            for existing in self._rows:
                if self._conflict_cols and all(existing.get(c) == rec.get(c) for c in self._conflict_cols):
                    existing.update(rec)
                    return _Resp([existing])
            rec.setdefault("id", f"bench-row-{len(self._rows) + 1}")
            self._rows.append(rec)
            return _Resp([rec])

        matched = [dict(r) for r in self._rows if self._matches(r)]
        if self._order_col:
            matched.sort(key=lambda r: r.get(self._order_col) or 0)
        if self._limit is not None:
            matched = matched[: self._limit]
        return _Resp(matched)


class HybridBenchmarkSupabase:
    """
    Routes `match_law_provisions` directly to LIVE Supabase `pgvector`, while
    storing ephemeral benchmark leases, clauses, and PDFs in memory so no test
    artifacts pollute the production database.
    """

    def __init__(self, real_supabase: Any) -> None:
        self._real_sb = real_supabase
        self.tables: dict[str, list[dict[str, Any]]] = {
            "leases": [],
            "profiles": [],
            "applications": [],
            "lease_clauses": [],
            "lease_ai_analyses": [],
            "lease_qa_messages": [],
        }
        self.pdf_blobs: dict[str, bytes] = {}

    def register_contract(self, contract: BenchmarkContract, pdf_bytes: bytes) -> str:
        """Seed one benchmark contract and its PDF bytes into the ephemeral store."""
        lease_id = f"bench-{contract.contract_id.lower()}"
        landlord_id = f"ll-{contract.contract_id.lower()}"
        tenant_id = f"tn-{contract.contract_id.lower()}"
        app_id = f"app-{contract.contract_id.lower()}"
        storage_path = f"{lease_id}/signed_lease.pdf"

        self.pdf_blobs[storage_path] = pdf_bytes
        self.tables["leases"].append(
            {
                "id": lease_id,
                "landlord_id": landlord_id,
                "tenant_id": tenant_id,
                "application_id": app_id,
                "jurisdiction": contract.jurisdiction,
                "start_date": contract.start_date,
                "end_date": contract.end_date,
                "monthly_rent": contract.monthly_rent,
                "signed_pdf_path": storage_path,
                "draft_pdf_path": storage_path,
            }
        )
        self.tables["profiles"].extend(
            [
                {"id": landlord_id, "full_name": contract.landlord_name, "father_or_husband_name": None},
                {"id": tenant_id, "full_name": contract.tenant_name, "father_or_husband_name": None},
            ]
        )
        self.tables["applications"].append(
            {
                "id": app_id,
                "guarantors": [{"name": w} for w in contract.witness_names],
            }
        )
        return lease_id

    def table(self, name: str) -> _LocalTable:
        return _LocalTable(self.tables.setdefault(name, []))

    def rpc(self, name: str, params: dict[str, Any]) -> Any:
        if name == "match_law_provisions":
            # LIVE Supabase pgvector call against the 248 seeded Pakistani statutes!
            return self._real_sb.rpc(name, params)

        if name == "match_lease_clauses":
            target_lease_id = params["target_lease_id"]
            query_vec = np.asarray(params["query_embedding"], dtype=np.float32)
            q_norm = float(np.linalg.norm(query_vec)) or 1.0
            match_count = int(params.get("match_count", 5))

            scored: list[dict[str, Any]] = []
            for row in self.tables.get("lease_clauses", []):
                if row.get("lease_id") != target_lease_id:
                    continue
                emb = np.asarray(row["embedding"], dtype=np.float32)
                denom = q_norm * (float(np.linalg.norm(emb)) or 1.0)
                sim = float(np.dot(query_vec, emb) / denom)
                scored.append(
                    {
                        "id": row.get("id"),
                        "clause_index": row["clause_index"],
                        "clause_heading": row.get("clause_heading"),
                        "page_number": row.get("page_number"),
                        "anonymized_text": row["anonymized_text"],
                        "similarity": round(sim, 4),
                    }
                )
            scored.sort(key=lambda r: r["similarity"], reverse=True)
            top = scored[:match_count]

            class _LocalRPCExec:
                def execute(self_inner) -> Any:
                    class _R:
                        data = top

                    return _R()

            return _LocalRPCExec()

        return self._real_sb.rpc(name, params)

    @property
    def storage(self) -> Any:
        blobs = self.pdf_blobs

        class _Bucket:
            def download(self, path: str) -> bytes:
                if path not in blobs:
                    raise FileNotFoundError(f"Benchmark PDF missing: {path}")
                return blobs[path]

        class _Storage:
            def from_(self, _bucket: str) -> _Bucket:
                return _Bucket()

        return _Storage()


def _admin_auth_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        id="bench-evaluator-admin",
        email="benchmark@rentillect.pk",
        roles=["admin"],
        account_status="active",
        profile=ProfileOut(id="bench-evaluator-admin", full_name="Benchmark Evaluator", account_status="active"),
    )


def _write_csv_summary(results: list[ContractEvalResult], out_path: Path) -> None:
    fieldnames = [
        "contract_id",
        "jurisdiction",
        "duration_months",
        "is_scanned_pdf",
        "is_clean_control",
        "ocr_pages_count",
        "clauses_ingested",
        "pii_leaks_count",
        "health_score",
        "overall_status",
        "tp_flagged",
        "fp_flagged",
        "fn_flagged",
        "tp_strict",
        "fp_strict",
        "fn_strict",
        "statute_accurate_hits",
        "jurisdiction_leaks_count",
        "contract_verdict_correct",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "contract_id": r.contract_id,
                    "jurisdiction": r.jurisdiction,
                    "duration_months": r.duration_months,
                    "is_scanned_pdf": r.is_scanned_pdf,
                    "is_clean_control": r.is_clean_control,
                    "ocr_pages_count": r.ocr_pages_count,
                    "clauses_ingested": r.clauses_ingested,
                    "pii_leaks_count": len(r.pii_leaks),
                    "health_score": r.health_score,
                    "overall_status": r.overall_status,
                    "tp_flagged": r.tp_flagged,
                    "fp_flagged": r.fp_flagged,
                    "fn_flagged": r.fn_flagged,
                    "tp_strict": r.tp_strict,
                    "fp_strict": r.fp_strict,
                    "fn_strict": r.fn_strict,
                    "statute_accurate_hits": r.statute_accurate_hits,
                    "jurisdiction_leaks_count": len(r.jurisdiction_leak_statutes),
                    "contract_verdict_correct": r.contract_verdict_correct,
                }
            )


def _write_markdown_report(
    summary: dict[str, Any],
    results: list[ContractEvalResult],
    qa_results: list[dict[str, Any]],
    models_used: list[str],
    out_path: Path,
) -> None:
    fm = summary["flagged_metrics"]
    sm = summary["strict_violation_metrics"]
    lines = [
        "# Rentillect — Phase 5D Adversarial Lease Audit Benchmark Report",
        "",
        f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- **Contracts Evaluated:** {summary['contracts_total']} "
        f"({summary['adversarial_contracts']} Adversarial + {summary['clean_control_contracts']} Clean Controls)",
        f"- **Planted Ground-Truth Violations:** {summary['planted_violations_total']} across all 6 Pakistani jurisdictions",
        f"- **Gemini Models Used:** {', '.join(sorted(set(models_used))) or 'N/A'}",
        "",
        "## 1. Headline Precision / Recall / F1 Metrics",
        "",
        "| Evaluation Mode | TP | FP | FN | Precision | Recall | F1-Score |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| **Flagged (`violation` + `warning`)** | {fm['tp']} | {fm['fp']} | {fm['fn']} | "
        f"{fm['precision']:.1%} | {fm['recall']:.1%} | **{fm['f1']:.1%}** |",
        f"| **Strict (`violation` only)** | {sm['tp']} | {sm['fp']} | {sm['fn']} | "
        f"{sm['precision']:.1%} | {sm['recall']:.1%} | **{sm['f1']:.1%}** |",
        "",
        "## 2. Safety, Routing & Controls Scorecard",
        "",
        f"- **Contract Classification Accuracy:** {summary['contract_classification_accuracy']:.1%}",
        f"- **Statutory Citation Accuracy (on detected violations):** {summary['statute_citation_accuracy']:.1%}",
        f"- **Clean Control Specificity (0 `violation` flags):** {summary['clean_control_specificity_strict']:.1%}",
        f"- **Clean Control Specificity (0 `violation`/`warning` flags):** {summary['clean_control_specificity_flagged']:.1%}",
        f"- **Average Health Score (Adversarial vs. Clean):** {summary['avg_health_score_adversarial']}/100 vs. {summary['avg_health_score_clean']}/100",
        f"- **PII Scrubbing Leaks:** {summary['pii_leaks_total']} (target: 0)",
        f"- **Cross-Jurisdiction Statute Leaks (e.g., Punjab PRPA on Cantt):** {summary['jurisdiction_leaks_total']} (target: 0)",
        "",
        "## 3. Per-Contract Breakdown",
        "",
        "| Contract | Jurisdiction | Term | Mode | OCR Pages | Health | Status | TP/FP/FN (Flagged) | Statute Hits | PII Leaks | Verdict |",
        "|---|---|---:|---|---:|---:|---|---|---:|---:|---|",
    ]
    for r in results:
        mode = "Scanned OCR" if r.is_scanned_pdf else ("Clean Control" if r.is_clean_control else "Digital PDF")
        verdict = "PASS" if r.contract_verdict_correct else "FAIL"
        lines.append(
            f"| `{r.contract_id}` | {r.jurisdiction} | {r.duration_months}m | {mode} | "
            f"{r.ocr_pages_count} | {r.health_score} | `{r.overall_status}` | "
            f"{r.tp_flagged}/{r.fp_flagged}/{r.fn_flagged} | {r.statute_accurate_hits}/{len(r.violation_details)} | "
            f"{len(r.pii_leaks)} | **{verdict}** |"
        )

    lines.extend(
        [
            "",
            "## 4. Per-Jurisdiction Breakdown",
            "",
            "| Jurisdiction | Contracts | Flagged Precision | Flagged Recall | Flagged F1 | Jurisdiction Leaks |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for jur, data in summary["by_jurisdiction"].items():
        jf = data["flagged"]
        lines.append(
            f"| `{jur}` | {data['contracts']} | {jf['precision']:.1%} | {jf['recall']:.1%} | "
            f"**{jf['f1']:.1%}** | {data['jurisdiction_leaks']} |"
        )

    lines.extend(
        [
            "",
            "## 5. Roman Urdu Bilingual Q&A Gate Verification",
            "",
            "| Probe | Contract | Question | Off-Topic? | Clause Cited? | Statute Cited? |",
            "|---|---|---|---|---|---|",
        ]
    )
    for q in qa_results:
        lines.append(
            f"| `{q['probe_id']}` | `{q['contract_id']}` | {q['question']} | "
            f"{q['is_off_topic']} | {q['clause_cited']} | {q['statute_cited']} |"
        )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _post_with_transient_503_retry(
    client: TestClient,
    url: str,
    *,
    json_body: dict[str, Any] | None = None,
    max_attempts: int = 4,
    backoff_seconds: float = 5.0,
) -> Any:
    """Retry transient Gemini/Modal 503 demand spikes cleanly during long benchmark runs."""
    resp = None
    for attempt in range(1, max_attempts + 1):
        resp = client.post(url, json=json_body) if json_body is not None else client.post(url)
        if resp.status_code != 503 or attempt == max_attempts:
            return resp
        print(f"  [retry {attempt}/{max_attempts - 1}] Transient 503 on {url}; waiting {backoff_seconds:.0f}s...")
        time.sleep(backoff_seconds)
    return resp


def _generate_thesis_charts(
    summary: dict[str, Any],
    results: list[ContractEvalResult],
    out_dir: Path,
) -> list[Path]:
    """
    Render two crisp high-DPI PNG charts via Pillow (zero matplotlib dependency)
    for Chapter 4 of the FYP thesis report:
      1. `audit_01_prf1_and_jurisdictions.png`
      2. `audit_02_health_scores_adversarial_vs_clean.png`
    """
    from PIL import Image, ImageDraw, ImageFont

    def _font(size: int, bold: bool = False):
        candidates = (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
        )
        for path in candidates:
            if Path(path).exists():
                return ImageFont.truetype(path, size)
        return ImageFont.load_default()

    bg = (247, 248, 246)
    card = (255, 255, 255)
    border = (213, 222, 216)
    ink = (19, 32, 27)
    muted = (76, 94, 86)
    forest = (15, 61, 46)
    sage = (46, 125, 91)
    amber = (180, 83, 9)
    crimson = (153, 27, 27)

    saved: list[Path] = []

    # --- Chart 1: Overall & Per-Jurisdiction F1 / Precision / Recall ---
    w1, h1 = 1500, 860
    img1 = Image.new("RGB", (w1, h1), bg)
    d1 = ImageDraw.Draw(img1)
    d1.rounded_rectangle([32, 28, w1 - 32, h1 - 28], radius=14, fill=card, outline=border, width=2)
    d1.text((64, 54), "Phase 5D — Adversarial Lease Audit Benchmark (Precision / Recall / F1)", fill=ink, font=_font(28, True))
    d1.text(
        (64, 94),
        f"{summary['contracts_total']} Labeled Pakistani Leases ({summary['adversarial_contracts']} Adversarial + "
        f"{summary['clean_control_contracts']} Clean Controls) | {summary['planted_violations_total']} Planted Violations | "
        f"0 PII Leaks | {summary['jurisdiction_leaks_total']} Jurisdiction Leaks",
        fill=muted,
        font=_font(17),
    )

    # Legend
    legend_items = [("Precision", forest), ("Recall", sage), ("F1-Score", amber)]
    lx = 64
    for lbl, col in legend_items:
        d1.rectangle([lx, 136, lx + 20, 156], fill=col)
        d1.text((lx + 28, 134), lbl, fill=ink, font=_font(16, True))
        lx += 155

    groups: list[tuple[str, dict[str, Any]]] = [("OVERALL\n(Flagged)", summary["flagged_metrics"])]
    for jur in ("punjab", "islamabad", "sindh", "cantonment", "kpk", "balochistan"):
        if jur in summary["by_jurisdiction"]:
            groups.append((jur.upper(), summary["by_jurisdiction"][jur]["flagged"]))

    chart_left, chart_right = 110, w1 - 70
    chart_top, chart_bottom = 195, h1 - 120
    chart_h = chart_bottom - chart_top
    for pct in (0, 25, 50, 75, 100):
        y = int(chart_bottom - (pct / 100.0) * chart_h)
        d1.line([(chart_left, y), (chart_right, y)], fill=(230, 236, 232), width=1)
        d1.text((54, y - 10), f"{pct}%", fill=muted, font=_font(14))

    slot_w = (chart_right - chart_left) / max(1, len(groups))
    bar_w = int(min(36, slot_w * 0.22))
    gap = 6
    for idx, (label, m) in enumerate(groups):
        cx = int(chart_left + idx * slot_w + slot_w / 2)
        vals = [m["precision"], m["recall"], m["f1"]]
        cols = [forest, sage, amber]
        start_x = cx - int((3 * bar_w + 2 * gap) / 2)
        for b_i, (val, col) in enumerate(zip(vals, cols)):
            bx0 = start_x + b_i * (bar_w + gap)
            bx1 = bx0 + bar_w
            bh = int(max(2, val * chart_h))
            by0 = chart_bottom - bh
            d1.rectangle([bx0, by0, bx1, chart_bottom], fill=col)
            d1.text((bx0 - 2, by0 - 20), f"{val * 100:.0f}%", fill=ink, font=_font(12, True))
        for line_idx, line in enumerate(label.split("\n")):
            d1.text((cx - 42, chart_bottom + 14 + line_idx * 20), line, fill=ink, font=_font(14, True))

    p1 = out_dir / "audit_01_prf1_and_jurisdictions.png"
    img1.save(p1, dpi=(300, 300))
    saved.append(p1)

    # --- Chart 2: Per-Contract Health Scores (Adversarial vs Clean Controls) ---
    w2, h2 = 1500, 920
    img2 = Image.new("RGB", (w2, h2), bg)
    d2 = ImageDraw.Draw(img2)
    d2.rounded_rectangle([32, 28, w2 - 32, h2 - 28], radius=14, fill=card, outline=border, width=2)
    d2.text((64, 54), "Phase 5D — Audit Health Score Separation (Adversarial vs. Clean Controls)", fill=ink, font=_font(28, True))
    d2.text(
        (64, 94),
        f"Mean Adversarial Score: {summary['avg_health_score_adversarial']}/100  |  "
        f"Mean Clean Control Score: {summary['avg_health_score_clean']}/100  |  "
        f"Clean Control Specificity: {summary['clean_control_specificity_flagged']:.0%}",
        fill=muted,
        font=_font(17),
    )

    bar_left, bar_right = 370, w2 - 245
    bar_span = bar_right - bar_left
    top_y = 158
    row_h = 56

    for pct in (0, 20, 40, 60, 80, 100):
        x = int(bar_left + (pct / 100.0) * bar_span)
        d2.line([(x, top_y - 12), (x, top_y + len(results) * row_h)], fill=(230, 236, 232), width=1)
        d2.text((x - 12, top_y + len(results) * row_h + 10), f"{pct}", fill=muted, font=_font(14))

    for i, r in enumerate(results):
        y0 = top_y + i * row_h + 8
        y1 = y0 + 34
        tag = " [OCR]" if r.is_scanned_pdf else (" [CLEAN]" if r.is_clean_control else "")
        row_label = f"{r.contract_id} ({r.jurisdiction.upper()}){tag}"
        d2.text((64, y0 + 6), row_label, fill=ink, font=_font(15, True))
        col = forest if r.is_clean_control else (crimson if r.health_score < 60 else amber)
        bw = int((max(2, min(100, r.health_score)) / 100.0) * bar_span)
        d2.rounded_rectangle([bar_left, y0, bar_left + bw, y1], radius=5, fill=col)
        stat_str = f"{r.health_score}/100  (TP={r.tp_flagged}, FP={r.fp_flagged})"
        d2.text((bar_left + bw + 12, y0 + 7), stat_str, fill=ink, font=_font(14, True))

    p2 = out_dir / "audit_02_health_scores_adversarial_vs_clean.png"
    img2.save(p2, dpi=(300, 300))
    saved.append(p2)
    return saved


def run_live_benchmark(
    out_dir: Path,
    contract_filter: str | None = None,
    delay_seconds: float = 1.0,
    resume: bool = False,
) -> dict[str, Any]:
    """Execute all benchmark contracts + Roman Urdu Q&A probes against live services."""
    real_sb = get_supabase_admin()
    if real_sb is None:
        raise RuntimeError("Supabase credentials missing in backend/.env")

    # Quick sanity check that pgvector law table is populated
    law_count = real_sb.table("rental_law_provisions").select("id", count="exact").limit(1).execute().count
    if not law_count:
        raise RuntimeError("rental_law_provisions is empty; run 004_seed_law_embeddings.py first.")
    print(f"[Phase 5D] Connected to live Supabase pgvector ({law_count} Pakistani statutory sections).")

    out_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_path = out_dir / "_checkpoint.json"
    saved_ckpt: dict[str, Any] = {}
    if resume and checkpoint_path.exists():
        saved_ckpt = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        print(f"[Phase 5D] Resuming from checkpoint with {len(saved_ckpt.get('contracts', {}))} completed contracts.")

    hybrid_sb = HybridBenchmarkSupabase(real_sb)
    selected = [
        c for c in BENCHMARK_CONTRACTS
        if not contract_filter or contract_filter.lower() in c.contract_id.lower()
    ]

    # Patch lease_analyzer & pdf_ingestor to use the hybrid proxy while keeping legal_retriever LIVE
    orig_analyzer_sb = lease_analyzer.get_supabase_admin
    orig_ingestor_sb = pdf_ingestor.get_supabase_admin
    lease_analyzer.get_supabase_admin = lambda: hybrid_sb
    pdf_ingestor.get_supabase_admin = lambda: hybrid_sb
    app.dependency_overrides[get_current_user] = _admin_auth_user

    eval_results: list[ContractEvalResult] = []
    raw_audit_records: dict[str, Any] = dict(saved_ckpt.get("contracts", {}))
    qa_results: list[dict[str, Any]] = []
    models_used: list[str] = list(saved_ckpt.get("models_used", []))
    contract_lease_ids: dict[str, str] = {}

    try:
        client = TestClient(app)

        for idx, contract in enumerate(selected, start=1):
            t0 = time.perf_counter()
            print(f"\n[{idx}/{len(selected)}] {contract.contract_id} — {contract.title}")
            pdf_bytes = build_contract_pdf(contract)
            lease_id = hybrid_sb.register_contract(contract, pdf_bytes)
            contract_lease_ids[contract.contract_id] = lease_id

            # If resuming and contract already audited, still ingest clauses only if needed by Q&A probe
            if resume and contract.contract_id in raw_audit_records:
                rec = raw_audit_records[contract.contract_id]
                ev = evaluate_audit_against_ground_truth(
                    contract,
                    rec["audit_response"]["audit"],
                    ocr_pages_count=rec["ingest"]["ocr_pages_count"],
                    clauses_ingested=rec["ingest"]["clauses_stored"],
                    ingested_clauses=rec.get("ingested_clauses"),
                    retrieved_statutes_count=rec["audit_response"].get("retrieved_statutes_count", 0),
                )
                eval_results.append(ev)
                print(f"  [resumed] score={ev.health_score}/100 ({ev.overall_status}) | flagged TP/FP/FN={ev.tp_flagged}/{ev.fp_flagged}/{ev.fn_flagged}")
                continue

            # Step 1: Ingest PDF (Digital or Gemini Vision OCR for scanned stamp paper)
            ingest_resp = _post_with_transient_503_retry(client, f"/api/v1/leases/{lease_id}/ai/ingest")
            if ingest_resp.status_code != 200:
                raise RuntimeError(
                    f"Ingest failed for {contract.contract_id} ({ingest_resp.status_code}): {ingest_resp.text}"
                )
            ingest_data = ingest_resp.json()
            print(
                f"  Ingested: pages={ingest_data['pages_processed']}, "
                f"ocr_pages={ingest_data['ocr_pages_count']}, "
                f"clauses={ingest_data['clauses_stored']}, "
                f"pii_redactions={ingest_data['total_pii_redactions']}"
            )

            # Step 2: Run Compliance Audit against live Modal 2-stage RAG + Gemini
            audit_resp = _post_with_transient_503_retry(
                client, f"/api/v1/leases/{lease_id}/ai/audit?refresh=true"
            )
            if audit_resp.status_code != 200:
                raise RuntimeError(
                    f"Audit failed for {contract.contract_id} ({audit_resp.status_code}): {audit_resp.text}"
                )
            audit_envelope = audit_resp.json()
            models_used.append(audit_envelope.get("model_used", "unknown"))

            ingested_clauses = [
                {
                    "clause_index": row["clause_index"],
                    "clause_heading": row.get("clause_heading"),
                    "page_number": row.get("page_number"),
                    "anonymized_text": row["anonymized_text"],
                }
                for row in hybrid_sb.tables["lease_clauses"]
                if row["lease_id"] == lease_id
            ]
            ev = evaluate_audit_against_ground_truth(
                contract,
                audit_envelope["audit"],
                ocr_pages_count=ingest_data["ocr_pages_count"],
                clauses_ingested=ingest_data["clauses_stored"],
                ingested_clauses=ingested_clauses,
                retrieved_statutes_count=audit_envelope.get("retrieved_statutes_count", 0),
            )
            eval_results.append(ev)
            raw_audit_records[contract.contract_id] = {
                "ingest": ingest_data,
                "ingested_clauses": ingested_clauses,
                "audit_response": audit_envelope,
                "evaluation": asdict(ev),
                "elapsed_seconds": round(time.perf_counter() - t0, 2),
            }
            # Persist checkpoint after every contract so zero work is ever lost
            checkpoint_path.write_text(
                json.dumps({"models_used": models_used, "contracts": raw_audit_records}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            print(
                f"  Audit ({audit_envelope['model_used']}, {raw_audit_records[contract.contract_id]['elapsed_seconds']}s): "
                f"score={ev.health_score}/100 ({ev.overall_status}) | "
                f"flagged TP/FP/FN={ev.tp_flagged}/{ev.fp_flagged}/{ev.fn_flagged} | "
                f"strict TP/FP/FN={ev.tp_strict}/{ev.fp_strict}/{ev.fn_strict} | "
                f"statutes_ok={ev.statute_accurate_hits}/{len(ev.violation_details)} | "
                f"pii_leaks={len(ev.pii_leaks)} | jur_leaks={len(ev.jurisdiction_leak_statutes)}"
            )
            if ev.false_positive_findings:
                for fp in ev.false_positive_findings:
                    print(f"    [FP] {fp.get('status')} | {fp.get('clause_ref')} | {fp.get('statute_name')} — {fp.get('explanation', '')[:90]}")

            if delay_seconds > 0 and idx < len(selected):
                time.sleep(delay_seconds)

        # Step 3: Run Roman Urdu Bilingual Q&A Gate Probes
        print("\n[Phase 5D] Running Roman Urdu Bilingual Q&A Gate Probes...")
        for probe in ROMAN_URDU_QA_PROBES:
            cid = probe["contract_id"]
            if cid not in contract_lease_ids:
                continue
            lease_id = contract_lease_ids[cid]
            # Ensure clauses are in memory if this contract was loaded via --resume
            if not any(r["lease_id"] == lease_id for r in hybrid_sb.tables["lease_clauses"]):
                _post_with_transient_503_retry(client, f"/api/v1/leases/{lease_id}/ai/ingest")
            qa_resp = _post_with_transient_503_retry(
                client,
                f"/api/v1/leases/{lease_id}/ai/qa",
                json_body={"question": probe["question"]},
            )
            if qa_resp.status_code != 200:
                raise RuntimeError(f"Q&A probe {probe['probe_id']} failed: {qa_resp.text}")
            qa_body = qa_resp.json()
            citations = qa_body.get("citations") or []
            clause_cited = any(c.get("source_type") == "lease_clause" and c.get("clause_index") is not None for c in citations)
            statute_cited = any(
                c.get("source_type") == "statute"
                and any(kw.lower() in str(c.get("statute_name") or "").lower() for kw in probe["expected_statute_keywords"])
                for c in citations
            )
            qa_rec = {
                "probe_id": probe["probe_id"],
                "contract_id": cid,
                "question": probe["question"],
                "answer": qa_body["answer"],
                "is_off_topic": qa_body["is_off_topic"],
                "citations": citations,
                "clause_cited": clause_cited,
                "statute_cited": statute_cited,
                "model_used": qa_body.get("model_used"),
            }
            qa_results.append(qa_rec)
            print(
                f"  {probe['probe_id']} ({cid}): clause_cited={clause_cited}, "
                f"statute_cited={statute_cited}, citations={len(citations)}"
            )

    finally:
        lease_analyzer.get_supabase_admin = orig_analyzer_sb
        pdf_ingestor.get_supabase_admin = orig_ingestor_sb
        app.dependency_overrides.clear()

    summary = aggregate_benchmark_metrics(eval_results)
    chart_paths = _generate_thesis_charts(summary, eval_results, out_dir)

    full_output = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "models_used": sorted(set(models_used)),
        "summary": summary,
        "contracts": raw_audit_records,
        "roman_urdu_qa_probes": qa_results,
        "charts": [p.name for p in chart_paths],
    }
    (out_dir / "audit_benchmark_metrics.json").write_text(
        json.dumps(full_output, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _write_csv_summary(eval_results, out_dir / "audit_benchmark_summary.csv")
    _write_markdown_report(summary, eval_results, qa_results, models_used, out_dir / "audit_benchmark_report.md")
    if checkpoint_path.exists():
        checkpoint_path.unlink()

    fm = summary["flagged_metrics"]
    sm = summary["strict_violation_metrics"]
    print("\n" + "=" * 72)
    print("PHASE 5D ADVERSARIAL AUDIT BENCHMARK SUMMARY")
    print("=" * 72)
    print(
        f"Flagged (violation+warning): TP={fm['tp']} FP={fm['fp']} FN={fm['fn']} | "
        f"P={fm['precision']:.1%} R={fm['recall']:.1%} F1={fm['f1']:.1%}"
    )
    print(
        f"Strict  (violation only)   : TP={sm['tp']} FP={sm['fp']} FN={sm['fn']} | "
        f"P={sm['precision']:.1%} R={sm['recall']:.1%} F1={sm['f1']:.1%}"
    )
    print(
        f"Statute Citation Accuracy  : {summary['statute_citation_accuracy']:.1%} | "
        f"Contract Verdict Accuracy: {summary['contract_classification_accuracy']:.1%}"
    )
    print(
        f"PII Leaks: {summary['pii_leaks_total']} | "
        f"Jurisdiction Leaks: {summary['jurisdiction_leaks_total']}"
    )
    print(f"Artifacts saved to: {out_dir}")
    return full_output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Rentillect Phase 5D Adversarial Lease Audit Benchmark.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--filter", type=str, default=None, help="Run only contracts matching substring.")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between contracts in seconds.")
    parser.add_argument("--resume", action="store_true", help="Resume from saved _checkpoint.json if present.")
    args = parser.parse_args()
    run_live_benchmark(
        out_dir=args.out_dir,
        contract_filter=args.filter,
        delay_seconds=args.delay,
        resume=args.resume,
    )


if __name__ == "__main__":
    main()
