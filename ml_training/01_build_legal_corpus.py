"""
Rentillect — Legal Corpus Builder (Phase 5A / Module 6: Smart Lease AI)

Extracts section-level Pakistani residential tenancy provisions from all 18
authoritative statute PDFs listed in `database/laws/manifest.json` plus the
10 Supreme Court tenancy precedents in `supreme_court_tenancy_precedents.json`.

Handles all official Pakistani legislative PDF layouts:
  1. Inline-titled sections (`5. Agreement between landlord and tenant.— ...`)
  2. Amended sections with leading footnote markers (`2[49. Effect of ...`)
  3. Marginal-note statutes (`3. Government may direct...` + TOC title map)

Outputs `ml_training/data/legal_corpus.json`, matching the exact schema of the
Supabase `rental_law_provisions` table (`jurisdiction`, `statute_name`,
`section_number`, `title`, `category`, `content`, `is_precedent`).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pymupdf

ROOT_DIR = Path(__file__).resolve().parents[1]
LAWS_DIR = ROOT_DIR / "database" / "laws"
OUTPUT_DIR = Path(__file__).resolve().parent / "data"
CORPUS_PATH = OUTPUT_DIR / "legal_corpus.json"

# Exact `law_category` PostgreSQL enum values defined in schema_design.md
VALID_CATEGORIES = {
    "rent_increase",
    "eviction",
    "security_deposit",
    "maintenance",
    "utilities",
    "registration_stamp",
    "police_verification",
    "rent_receipts",
    "subletting",
    "dispute_resolution",
}

# Purely procedural / repealed / housekeeping titles excluded from full-act statutes
SKIP_TITLE_KEYWORDS = (
    "repeal",
    "omitted",
    "savings",
    "removal of difficulties",
    "power to make rules",
    "indemnity",
    "validation",
    "revival of certain proceedings",
)

# Enacting-clause markers separating the Table of Contents from the statute body
BODY_START_PATTERNS = [
    re.compile(r"it\s+is\s+hereby\s+enacted\s+as\s+follows", re.IGNORECASE),
    re.compile(r"it\s+is\s+enacted\s+as\s+follows", re.IGNORECASE),
    re.compile(r"make\s+and\s+promulgate\s+the\s+following", re.IGNORECASE),
    re.compile(r"pleased\s+to\s+make\s+and\s+promulgate", re.IGNORECASE),
    re.compile(r"is\s+pleased\s+to\s+promulgate\s+the\s+following", re.IGNORECASE),
    re.compile(r"be\s+it\s+enacted\s+by", re.IGNORECASE),
    re.compile(r"whereas\s+it\s+is\s+expedient", re.IGNORECASE),
]

# Recurring page headers/footers to strip before section splitting
PAGE_NOISE_PATTERNS = [
    re.compile(r"^\s*Page\s+\d+\s+of\s+\d+\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d+\s*\|\s*P\s*a\s*g\s*e\s*$", re.IGNORECASE),
    re.compile(r"^\s*-\s*\d+\s*-\s*$"),
    re.compile(r"^\s*\d{1,3}\s*$"),
    re.compile(r"^\s*_{4,}\s*$"),
]

# Footnote lines printed at the bottom of Pakistan Code / provincial PDF pages
FOOTNOTE_LINE_PATTERN = re.compile(
    r"^\s*\d+\s*(?:Substituted|Inserted|Added|Omitted|Repealed|Subs\.|Ins\.|Rep\.|"
    r"For\s+the\s+words|The\s+words|As\s+to\s+|Proviso\s+|Clause\s+|Section\s+\d+|"
    r"S\.\s*\d+|See\s+|Now\s+|Original\s+)",
    re.IGNORECASE,
)


def clean_pdf_text(pdf_path: Path) -> str:
    """Extract digital text from all pages of a statute PDF and strip page chrome."""
    doc = pymupdf.open(pdf_path)
    cleaned_lines: list[str] = []

    for page in doc:
        raw = page.get_text("text")
        for line in raw.splitlines():
            stripped = line.replace("\xa0", " ").strip()
            if not stripped:
                cleaned_lines.append("")
                continue
            if any(pat.match(stripped) for pat in PAGE_NOISE_PATTERNS):
                continue
            cleaned_lines.append(stripped)

    doc.close()
    text = "\n".join(cleaned_lines)
    return re.sub(r"\n{3,}", "\n\n", text)


def split_toc_and_body(text: str) -> tuple[str, str]:
    """Separate Table of Contents text from the enacting statute body."""
    has_contents = bool(re.search(r"C\s*O\s*N\s*T\s*E\s*N\s*T\s*S", text[:5000], re.IGNORECASE))
    if not has_contents:
        return "", text

    # Prefer explicit enacting clauses over bare WHEREAS
    for pat in BODY_START_PATTERNS[:-1]:
        matches = list(pat.finditer(text))
        if matches:
            cut = matches[-1].end()
            return text[:cut], text[cut:]

    toc_pos = re.search(r"C\s*O\s*N\s*T\s*E\s*N\s*T\s*S", text, re.IGNORECASE)
    search_from = toc_pos.end() if toc_pos else 0
    m = BODY_START_PATTERNS[-1].search(text, search_from)
    if m:
        return text[: m.start()], text[m.start() :]
    return "", text


def parse_toc_titles(toc_text: str) -> dict[str, str]:
    """Harvest official section titles from the Table of Contents when present."""
    if not toc_text:
        return {}

    merged = re.sub(r"(?m)^(?:\d+\[)?(\d{1,3}(?:-?[A-Z])?)\.?\s*\n([A-Z\[])", r"\1. \2", toc_text)
    titles: dict[str, str] = {}
    pat = re.compile(r"(?m)^(?:\d+\[)?(\d{1,3}(?:-?[A-Z])?)\.?\s+([^\n]{3,160})$")
    for m in pat.finditer(merged):
        sec_num = m.group(1).replace("-", "").upper()
        title = re.sub(r"\.{3,}\s*\d*$", "", m.group(2)).strip(" .-_—–:[]")
        if len(title) >= 4 and not re.match(r"^\d+$", title):
            titles.setdefault(sec_num, title)
    return titles


def normalize_whitespace(text: str) -> str:
    """Normalize line wraps, smart quotes, and hyphenated breaks into clean prose."""
    text = re.sub(r"-\n([a-z])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n+", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def canonical_sec_num(raw: str) -> str:
    """Normalize section numbers like '13-A' -> '13A' while preserving digits."""
    return raw.replace("-", "").strip().upper()


def extract_sections(body_text: str, toc_titles: dict[str, str]) -> list[dict[str, str]]:
    """
    Parse numbered statutory sections from cleaned enacting-body text.

    Uses a two-pass strategy:
      - Pass 1 (Inline-titled): matches `<num>. <Title>—/–/__/.-` or `<num>. <Title>. (1)`
      - Pass 2 (Marginal-note fallback): when Pass 1 finds fewer than 5 sections,
        splits on line-start `<num>.` anchors and attaches titles from `toc_titles`
        or adjacent marginal lines.
    """
    # Normalize lone section numbers placed on their own line before text/title
    merged = re.sub(
        r"(?m)^((?:\d+\[)?\d{1,3}(?:-?[A-Z])?)\.\s*\n([A-Z(\[“\"])",
        r"\1. \2",
        body_text,
    )

    # Pass 1: Standard inline-titled statutory sections (supports leading footnote like `2[49.`,
    # two-em dash `\u2e3a`, horizontal bar `\u2015`, and no-space `.(1)` punctuation).
    inline_pattern = re.compile(
        r"(?m)^(?:\d+\[)?(?P<num>\d{1,3}(?:-?[A-Z])?)\.\s+"
        r"(?P<title>[A-Z\[][^\n]{2,155}?)"
        r"(?:\s*(?:—|–|\u2e3a|\u2015|--|__|-\s|\.-|\.–|\.—|\.\u2e3a|\.__|\._)\s*"
        r"|\.\s*(?=\(\d+\)|\d+\[)"
        r"|\.\s+(?=\"|“|\[|A\s|An\s|The\s|Any\s|Every\s|Where\s|When\s|No\s|If\s|In\s|Subject\s|Save\s|Nothing\s|Unless\s|All\s|Whoever\s|Notwithstanding\s|Government\s|Court\s|Suit\s|Such\s))"
    )

    matches = list(inline_pattern.finditer(merged))
    # Switch to marginal-note parser whenever inline matching captures fewer than
    # half the TOC sections (e.g. KP WP-1959, Balochistan 1959/2015, Sindh 2015).
    toc_expected = max(len(toc_titles), 10)
    use_marginal_mode = len(matches) < max(6, int(0.55 * toc_expected))

    sections: list[dict[str, str]] = []

    if not use_marginal_mode:
        for idx, match in enumerate(matches):
            sec_num = canonical_sec_num(match.group("num"))
            raw_title = match.group("title").strip(" .-_—–:[]")
            start = match.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(merged)
            raw_body = merged[start:end]
            sec = _finalize_section(sec_num, raw_title, raw_body, toc_titles)
            if sec:
                sections.append(sec)
    else:
        # Pass 2: Marginal-note statutes (Balochistan 1959/2015, KP WP-1959, Sindh Temp Residents 2015)
        # Cut off trailing SCHEDULE / Form annexures so form numbering (1., 2., 3.) doesn't pollute sections
        marginal_body = re.split(r"(?m)^\s*SCHEDULE\b", merged, maxsplit=1)[0]
        marginal_pattern = re.compile(
            r"(?m)^(?:\d+\[)?(?P<num>\d{1,3}(?:-?[A-Z])?)\.\s+(?=\(\d+\)|[A-Z\[“\"])"
        )
        m_matches = list(marginal_pattern.finditer(marginal_body))
        # Filter out numbered sub-items / footnote numbers that go backward wildly
        valid_matches: list[re.Match[str]] = []
        last_int = 0
        for m in m_matches:
            num_str = canonical_sec_num(m.group("num"))
            base_int = int(re.match(r"^\d+", num_str).group())
            # Allow sequential or small forward jumps (handles 1, 2, ..., 13, 13A, 13B, 14)
            if base_int == last_int and valid_matches and num_str != canonical_sec_num(valid_matches[-1].group("num")):
                valid_matches.append(m)
            elif last_int < base_int <= last_int + 6:
                valid_matches.append(m)
                last_int = base_int
            elif last_int == 0 and base_int in (1, 2):
                valid_matches.append(m)
                last_int = base_int

        for idx, match in enumerate(valid_matches):
            sec_num = canonical_sec_num(match.group("num"))
            start = match.end()
            end = valid_matches[idx + 1].start() if idx + 1 < len(valid_matches) else len(marginal_body)
            raw_body = marginal_body[start:end]

            # Prefer official TOC title; fallback to a short marginal heading just before match
            title = toc_titles.get(sec_num, "")
            if not title:
                prefix_window = marginal_body[max(0, match.start() - 120) : match.start()].strip()
                prev_lines = [ln.strip() for ln in prefix_window.splitlines() if ln.strip()]
                if prev_lines and len(prev_lines[-1]) <= 90 and prev_lines[-1].endswith("."):
                    title = prev_lines[-1].rstrip(".")
            if not title:
                # Fallback to first short clause of the section body
                title = normalize_whitespace(raw_body)[:90].rsplit(" ", 1)[0]

            sec = _finalize_section(sec_num, title, raw_body, toc_titles)
            if sec:
                sections.append(sec)

    # Deduplicate by section_number, keeping the richest extracted body
    by_num: dict[str, dict[str, str]] = {}
    for sec in sections:
        key = sec["section_number"]
        if key not in by_num or len(sec["content"]) > len(by_num[key]["content"]):
            by_num[key] = sec

    def sort_key(item: dict[str, str]) -> tuple[int, str]:
        m = re.match(r"^(\d+)([A-Z]?)$", item["section_number"])
        return (int(m.group(1)), m.group(2)) if m else (9999, item["section_number"])

    return sorted(by_num.values(), key=sort_key)


def _finalize_section(
    sec_num: str,
    raw_title: str,
    raw_body: str,
    toc_titles: dict[str, str],
) -> dict[str, str] | None:
    """Clean, filter, and length-cap an extracted statutory section."""
    # Cut off trailing CHAPTER / PART / SCHEDULE headers belonging to next block
    raw_body = re.split(
        r"\n(?:CHAPTER|PART|SCHEDULE)\s+[IVX0-9]+",
        raw_body,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    body_lines = [
        ln for ln in raw_body.splitlines() if not FOOTNOTE_LINE_PATTERN.match(ln.strip())
    ]
    content = normalize_whitespace("\n".join(body_lines))

    if len(content) < 55:
        return None
    if re.match(r"^\[?(?:Repealed|Omitted)", content, re.IGNORECASE):
        return None

    # Cap ultra-long sections safely within 512-token bi-encoder/reranker budgets
    if len(content) > 2400:
        content = content[:2380].rsplit(" ", 1)[0] + "..."

    title = raw_title if len(raw_title) >= 4 else toc_titles.get(sec_num, f"Section {sec_num}")
    return {
        "section_number": sec_num,
        "title": title[:240],
        "content": content,
    }


def extract_targeted_section_fallback(
    body_text: str, sec_num: str, toc_titles: dict[str, str]
) -> dict[str, str] | None:
    """
    Precision fallback for targeted federal sections whose PDF layout uses
    unusual punctuation or footnote prefixes (e.g., `1[107.`, `18.`, `9.`).
    """
    # Locate line starting with optional superscript/footnote marker + exact section number
    # (Pakistan Code PDFs sometimes glue footnote digits directly onto section numbers: e.g. `2107.`, `39.`)
    anchor_pat = re.compile(
        rf"(?m)^(?:\d+\[|\d)?{re.escape(sec_num)}\.\s+(?=[A-Z\[(\d])"
    )
    next_sec = str(int(sec_num) + 1) if sec_num.isdigit() else ""
    next_pat = (
        re.compile(rf"(?m)^(?:\d+\[|\d)?{re.escape(next_sec)}\.\s+(?=[A-Z\[(\d])")
        if next_sec
        else None
    )

    candidates: list[dict[str, str]] = []
    for m in anchor_pat.finditer(body_text):
        start = m.end()
        tail = body_text[start : start + 5000]
        if next_pat:
            nm = next_pat.search(tail)
            raw_chunk = tail[: nm.start()] if nm else tail[:2500]
        else:
            raw_chunk = tail[:2500]

        # Split inline title from body if separated by dash or period
        title = toc_titles.get(sec_num, "")
        split_m = re.match(r"^([^\n]{3,160}?)(?:—|–|--|__|\.-|\.\s+)(.+)$", raw_chunk, re.DOTALL)
        if split_m:
            if not title:
                title = normalize_whitespace(split_m.group(1)).strip(" .-_—–:[]")
            body_part = split_m.group(2)
        else:
            body_part = raw_chunk

        sec = _finalize_section(sec_num, title, body_part, toc_titles)
        if sec:
            candidates.append(sec)

    if not candidates:
        return None
    # Prefer candidate whose title aligns with TOC or has richest statutory text
    toc_t = toc_titles.get(sec_num, "").lower()
    if toc_t:
        for cand in candidates:
            if toc_t[:15] in cand["title"].lower() or toc_t[:15] in cand["content"].lower():
                return cand
    return max(candidates, key=lambda c: len(c["content"]))


def classify_category(statute_name: str, title: str, content: str) -> str:
    """
    Map a statutory section to one of the 10 `law_category` PostgreSQL enum values.

    Uses statute-context hints first (e.g., Temporary Residents / Security Acts),
    then weighted keyword matching on section title and body.
    """
    s_lower = statute_name.lower()
    t_lower = title.lower()
    c_lower = content.lower()
    combined = f"{t_lower} {c_lower}"

    if "temporary residents" in s_lower or "security" in s_lower:
        return "police_verification"
    if "stamp act" in s_lower or "registration act" in s_lower or "electronic transactions" in s_lower:
        return "registration_stamp"
    if "illegal dispossession" in s_lower or "specific relief" in s_lower:
        return "eviction"

    title_rules: list[tuple[str, tuple[str, ...]]] = [
        ("police_verification", ("police", "temporary resident", "information to", "security", "tenant verification", "particulars of tenant")),
        ("utilities", ("amenity", "amenities", "electricity", "gas", "water", "utility", "utilities", "disconnect", "essential supply", "supply")),
        ("subletting", ("sublet", "sub-let", "sub-lease", "assign", "transfer of possession")),
        ("security_deposit", ("pagri", "pugree", "fine", "premium", "security", "advance", "forfeiture", "penalty", "compensation for breach")),
        ("rent_receipts", ("receipt", "payment of rent", "deposit of rent", "mode of payment", "bank", "money order", "tender")),
        ("rent_increase", ("fair rent", "increase", "enhancement", "higher rent", "limit of fair rent", "revision of rent", "rent payable")),
        ("maintenance", ("repair", "whitewash", "maintenance", "obligations of landlord", "obligations of tenant", "reimburse", "structural", "fit for")),
        ("registration_stamp", ("registration", "stamp", "tenancy agreement", "agreement between", "rent registrar", "recording", "particulars", "leases how made", "lease defined", "duration of certain leases")),
        ("eviction", ("evict", "eject", "possession", "vacate", "personal need", "reconstruct", "determination of lease", "holding over", "forfeiture", "notice to quit", "re-entry", "dispossess")),
        ("dispute_resolution", ("tribunal", "controller", "appeal", "mediation", "execution", "procedure", "jurisdiction", "penalty", "offence", "estoppel", "definition", "application", "exemption", "short title")),
    ]
    for category, keywords in title_rules:
        if any(kw in t_lower for kw in keywords):
            return category

    content_rules: list[tuple[str, tuple[str, ...]]] = [
        ("utilities", ("electricity", "gas", "water supply", "amenity", "amenities", "disconnect")),
        ("subletting", ("sublet", "sub-let", "sub-tenant")),
        ("police_verification", ("police station", "local police", "temporary resident")),
        ("security_deposit", ("security deposit", "pagri", "premium", "advance rent")),
        ("rent_receipts", ("rent receipt", "written receipt", "postal money order", "deposit rent")),
        ("rent_increase", ("fair rent", "increase of rent", "enhance", "twenty-five per cent", "ten per cent")),
        ("maintenance", ("necessary repairs", "structural repair", "white-wash", "tenantable")),
        ("registration_stamp", ("rent registrar", "stamp duty", "registered instrument", "sub-registrar")),
        ("eviction", ("eviction", "ejectment", "vacant possession", "bona fide", "personal use")),
    ]
    for category, keywords in content_rules:
        if any(kw in combined for kw in keywords):
            return category

    return "dispute_resolution"


def make_chunk_id(jurisdiction: str, statute_file: str, section_number: str) -> str:
    """Build a deterministic, URL-safe unique chunk identifier."""
    slug = re.sub(r"[^a-z0-9]+", "_", statute_file.lower().replace(".pdf", "")).strip("_")
    sec_slug = re.sub(r"[^a-z0-9]+", "_", section_number.lower()).strip("_")
    return f"{jurisdiction}_{slug}_sec_{sec_slug}"


def build_corpus() -> list[dict[str, Any]]:
    """Parse all statutes in `manifest.json` + Supreme Court precedents into JSON chunks."""
    manifest = json.loads((LAWS_DIR / "manifest.json").read_text(encoding="utf-8"))
    corpus: list[dict[str, Any]] = []
    missing_targets: list[str] = []

    for entry in manifest["statutes"]:
        pdf_path = LAWS_DIR / entry["file"]
        jurisdiction = entry["jurisdiction"]
        statute_name = entry["statute_name"]
        scope = entry["scope"]
        target_set = [canonical_sec_num(s) for s in entry.get("target_sections", [])]

        raw_text = clean_pdf_text(pdf_path)
        toc_text, body_text = split_toc_and_body(raw_text)
        toc_titles = parse_toc_titles(toc_text)
        sections = extract_sections(body_text, toc_titles)

        if scope == "targeted_sections":
            by_num = {s["section_number"]: s for s in sections}
            selected: list[dict[str, str]] = []
            for req in target_set:
                sec = by_num.get(req)
                if sec is None:
                    sec = extract_targeted_section_fallback(body_text, req, toc_titles)
                if sec is None:
                    missing_targets.append(f"{entry['file']} :: Sec. {req}")
                else:
                    selected.append(sec)
            sections = selected
        else:
            sections = [
                s
                for s in sections
                if not any(bad in s["title"].lower() for bad in SKIP_TITLE_KEYWORDS)
            ]

        for sec in sections:
            category = classify_category(statute_name, sec["title"], sec["content"])
            assert category in VALID_CATEGORIES, f"Invalid category {category}"

            prefix = "Article" if "Qanun-e-Shahadat" in statute_name else "Section"
            sec_label = f"{prefix} {sec['section_number']}"

            corpus.append(
                {
                    "id": make_chunk_id(jurisdiction, entry["file"], sec["section_number"]),
                    "jurisdiction": jurisdiction,
                    "statute_name": statute_name,
                    "section_number": sec_label,
                    "title": sec["title"],
                    "category": category,
                    "is_precedent": False,
                    "content": sec["content"],
                }
            )

    # Append curated Supreme Court of Pakistan tenancy precedents
    precedents_path = LAWS_DIR / manifest["precedents_file"]
    precedents = json.loads(precedents_path.read_text(encoding="utf-8"))
    for p in precedents:
        assert p["category"] in VALID_CATEGORIES, f"Invalid precedent category: {p['category']}"
        corpus.append(
            {
                "id": p["id"],
                "jurisdiction": p["jurisdiction"],
                "statute_name": p["statute_name"],
                "section_number": p["section_number"],
                "title": p["title"],
                "category": p["category"],
                "is_precedent": True,
                "content": p["content"],
            }
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CORPUS_PATH.write_text(json.dumps(corpus, indent=2, ensure_ascii=False), encoding="utf-8")

    # Print diagnostic summary
    jur_counts = Counter(c["jurisdiction"] for c in corpus)
    cat_counts = Counter(c["category"] for c in corpus)
    statute_counts = Counter(c["statute_name"] for c in corpus)

    print(f"Built legal corpus -> {CORPUS_PATH}")
    print(f"Total structured chunks: {len(corpus)}")
    print("\nBy Jurisdiction:")
    for jur, cnt in sorted(jur_counts.items()):
        print(f"  {jur:<14}: {cnt}")
    print("\nBy Law Category:")
    for cat, cnt in sorted(cat_counts.items()):
        print(f"  {cat:<22}: {cnt}")
    print("\nBy Statute:")
    for st, cnt in sorted(statute_counts.items()):
        print(f"  {st[:68]:<70}: {cnt}")
    if missing_targets:
        print("\nWARNING — Missing targeted sections:")
        for m in missing_targets:
            print(f"  - {m}")
    else:
        print("\nAll targeted federal sections extracted successfully (0 missing).")

    return corpus


if __name__ == "__main__":
    build_corpus()
