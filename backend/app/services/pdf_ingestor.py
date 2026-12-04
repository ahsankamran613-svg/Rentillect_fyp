"""
Rentillect — Hybrid Digital + Vision OCR Lease PDF Ingestor (Phase 5C / Module 6)

Extracts text from Pakistani tenancy agreement PDFs (`kiraya_nama_draft` or
`signed_estamp_lease`):
  1. Digital Extraction: Reads each page via `pymupdf`.
  2. Scanned Stamp-Paper Detection: If any page yields fewer than 50 characters
     of digital text (e.g., photographed E-Stamp paper or scanned deed), renders
     that page at 200 DPI PNG and transcribes it via Gemini Vision (`google-genai`).
  3. Clause Splitting: Splits full document text into clean numbered clauses
     with headings and page references.
  4. PII Redaction: Runs `scrub_pii()` on every clause before storing or embedding.
  5. Dense Indexing: Embeds anonymized clauses via Modal `/embed` (`mode="passage"`)
     and replaces rows in Supabase `lease_clauses`.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.db import get_supabase_admin
from app.models.lease_ai import LeaseIngestResponse
from app.services.gemini_client import generate_content_with_fallback
from app.services.modal_client import embed_texts
from app.services.pii_scrubber import scrub_pii

logger = logging.getLogger(__name__)

# Threshold below which a PDF page is treated as a scanned/photographed stamp paper
SCANNED_PAGE_CHAR_THRESHOLD = 50
OCR_RENDER_DPI = 200
MAX_PDF_PAGES = 30

# Matches numbered lease clauses like "1. RENT:", "Clause 3 - Security Deposit", "4) Utilities"
_CLAUSE_START_RE = re.compile(
    r"(?m)^(?:\s*(?:CLAUSE|ARTICLE|SECTION)?\s*(\d{1,2})\s*[.):\-–—]\s+)(.+)$",
    re.IGNORECASE,
)


def _ocr_scanned_page(page: Any, page_number: int) -> str:
    """Render a scanned PDF page at 200 DPI PNG and transcribe via Gemini Vision."""
    from google.genai import types

    pix = page.get_pixmap(dpi=OCR_RENDER_DPI)
    png_bytes = pix.tobytes("png")

    prompt = (
        "Transcribe ALL text from this scanned Pakistani tenancy agreement / E-Stamp "
        f"paper (Page {page_number}) faithfully. Preserve clause numbers, headings, "
        "PKR amounts, dates, and terms exactly as written. Return plain text only, "
        "without markdown fences or commentary."
    )
    parts = [
        types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
        prompt,
    ]
    response, model_used = generate_content_with_fallback(
        contents=parts,
        config=types.GenerateContentConfig(temperature=0.0),
        task="ocr",
    )
    logger.info("Transcribed scanned lease page %d using %s", page_number, model_used)
    return (response.text or "").strip()


def extract_pages_from_pdf(pdf_bytes: bytes) -> tuple[list[tuple[int, str]], int]:
    """
    Extract `(page_number, text)` for every page in `pdf_bytes`.

    Returns `(pages, ocr_pages_count)`.
    """
    import pymupdf

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise ValueError("The uploaded lease PDF is corrupted or cannot be parsed.") from exc

    pages: list[tuple[int, str]] = []
    ocr_count = 0

    try:
        if len(doc) > MAX_PDF_PAGES:
            raise ValueError(
                f"Lease PDF has {len(doc)} pages, exceeding the maximum supported limit of {MAX_PDF_PAGES} pages."
            )
        for idx, page in enumerate(doc):
            page_num = idx + 1
            text = (page.get_text("text") or "").strip()
            if len(text) < SCANNED_PAGE_CHAR_THRESHOLD:
                ocr_count += 1
                text = _ocr_scanned_page(page, page_num)
            if text:
                pages.append((page_num, text))
    finally:
        doc.close()

    return pages, ocr_count


def split_into_clauses(pages: list[tuple[int, str]]) -> list[dict[str, Any]]:
    """
    Split extracted PDF pages into structured clause dictionaries:
    `{clause_index, clause_heading, page_number, raw_text}`.

    Falls back to paragraph chunking when a scanned deed lacks clean numbering.
    """
    # Track character offsets per page so every clause gets its originating page number
    page_spans: list[tuple[int, int, int]] = []
    combined_parts: list[str] = []
    cursor = 0
    for page_num, text in pages:
        start = cursor
        combined_parts.append(text)
        cursor += len(text) + 2
        page_spans.append((start, cursor, page_num))

    full_text = "\n\n".join(combined_parts)

    def page_for_offset(pos: int) -> int:
        for start, end, pnum in page_spans:
            if start <= pos < end:
                return pnum
        return pages[-1][0] if pages else 1

    matches = list(_CLAUSE_START_RE.finditer(full_text))
    clauses: list[dict[str, Any]] = []

    if len(matches) >= 3:
        # Optional preamble before Clause 1 (contains lease term, parties, property address)
        preamble = full_text[: matches[0].start()].strip()
        if len(preamble) >= 60:
            clauses.append(
                {
                    "clause_index": 0,
                    "clause_heading": "Preamble & Parties",
                    "page_number": page_for_offset(0),
                    "raw_text": preamble[:2000],
                }
            )

        for idx, match in enumerate(matches):
            start = match.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(full_text)
            chunk = full_text[start:end].strip()
            if len(chunk) < 25:
                continue

            first_line = match.group(2).strip()
            # Derive concise clause heading before colon/dash/period
            heading_part = re.split(r"[:.\-–—]", first_line, maxsplit=1)[0].strip()
            heading = f"Clause {match.group(1)}: {heading_part[:120]}" if heading_part else f"Clause {match.group(1)}"

            clauses.append(
                {
                    "clause_index": len(clauses) + 1,
                    "clause_heading": heading[:200],
                    "page_number": page_for_offset(start),
                    "raw_text": chunk[:2200],
                }
            )
    else:
        # Paragraph-based fallback for unnumbered agreements
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", full_text) if len(p.strip()) >= 40]
        offset = 0
        for idx, para in enumerate(paragraphs, start=1):
            found_pos = full_text.find(para, offset)
            pos = found_pos if found_pos >= 0 else offset
            offset = pos + len(para)
            clauses.append(
                {
                    "clause_index": idx,
                    "clause_heading": f"Section {idx}",
                    "page_number": page_for_offset(pos),
                    "raw_text": para[:2200],
                }
            )

    # Re-index sequentially starting from 1 so UNIQUE(lease_id, clause_index) is clean
    for seq, item in enumerate(clauses, start=1):
        item["clause_index"] = seq

    return clauses


def ingest_lease_pdf(
    lease_id: str,
    pdf_bytes: bytes,
    role_names: dict[str, str] | None = None,
    known_names: list[str] | None = None,
) -> LeaseIngestResponse:
    """
    Full ingestion pipeline: PDF -> Digital/Vision OCR -> Clause Split ->
    PII Scrubber -> Modal `/embed` (`mode="passage"`) -> Supabase `lease_clauses`.
    """
    pages, ocr_pages_count = extract_pages_from_pdf(pdf_bytes)
    raw_clauses = split_into_clauses(pages)
    if not raw_clauses:
        raise ValueError("Could not extract any readable clauses from the lease PDF.")

    redaction_totals: dict[str, int] = {}
    scrubbed_clauses: list[dict[str, Any]] = []

    for clause in raw_clauses:
        scrub = scrub_pii(
            clause["raw_text"],
            known_names=known_names,
            role_names=role_names,
        )
        for cat, cnt in scrub.redaction_counts.items():
            redaction_totals[cat] = redaction_totals.get(cat, 0) + cnt
        scrubbed_clauses.append(
            {
                "clause_index": clause["clause_index"],
                "clause_heading": clause["clause_heading"],
                "page_number": clause["page_number"],
                "anonymized_text": scrub.anonymized_text,
            }
        )

    # Embed anonymized clauses in batches via Modal Bi-Encoder (`mode="passage"`)
    texts_to_embed = [
        f"{c['clause_heading']}: {c['anonymized_text']}" for c in scrubbed_clauses
    ]
    embeddings = embed_texts(texts_to_embed, mode="passage")

    # Upsert clauses atomically by `(lease_id, clause_index)` so concurrent ingestions
    # never collide on UNIQUE(lease_id, clause_index), then prune excess trailing rows.
    sb = get_supabase_admin()
    if sb is None:
        raise RuntimeError("Database client is not configured.")

    rows = [
        {
            "lease_id": lease_id,
            "clause_index": c["clause_index"],
            "clause_heading": c["clause_heading"],
            "page_number": c["page_number"],
            "anonymized_text": c["anonymized_text"],
            "embedding": emb,
        }
        for c, emb in zip(scrubbed_clauses, embeddings)
    ]

    try:
        sb.table("lease_clauses").upsert(rows, on_conflict="lease_id,clause_index").execute()
    except (TypeError, ValueError):
        # Compatibility fallback for in-memory test doubles that only accept single-row dicts
        for row in rows:
            sb.table("lease_clauses").upsert(row, on_conflict="lease_id,clause_index").execute()

    # Prune any leftover clauses with higher indices from a previously longer document
    prune_query = sb.table("lease_clauses").delete().eq("lease_id", lease_id)
    if hasattr(prune_query, "gt"):
        prune_query.gt("clause_index", len(rows)).execute()

    sb.table("lease_ai_analyses").delete().eq("lease_id", lease_id).execute()

    return LeaseIngestResponse(
        lease_id=lease_id,
        pages_processed=len(pages),
        ocr_pages_count=ocr_pages_count,
        clauses_stored=len(rows),
        total_pii_redactions=sum(redaction_totals.values()),
        redaction_breakdown=redaction_totals,
    )
