"""
Rentillect — Pakistani Lease PII Scrubber (Phase 5C / Module 6: Smart Lease AI)

Redacts personally identifiable information (PII) from extracted lease clauses
before embedding into `lease_clauses` or sending text to Google Gemini:
  - Pakistani 13-digit CNICs (dashed `XXXXX-XXXXXXX-X` and undashed 13 digits)
  - Pakistani IBANs (`PKXX XXXX ...`, 24 alphanumeric chars)
  - Pakistani mobile (`+92 3XX ...`, `03XX ...`) and landline (`051/042/021-...`) numbers
  - Email addresses
  - House / Plot / Street / Flat identifiers (preserving city/sector for legal context)
  - Known party & witness full names (Landlord, Tenant, Father/Husband, Guarantors)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# 1. Pakistani CNIC: 5-7-1 dashed format OR standalone 13-digit number
_CNIC_DASHED_RE = re.compile(r"\b\d{5}-\d{7}-\d\b")
_CNIC_RAW_RE = re.compile(r"(?<!\d)\d{13}(?!\d)")

# 2. Pakistani IBAN: PK + 2 check digits + 4-letter bank code + 16 account chars (spaces/dashes optional)
_PK_IBAN_RE = re.compile(
    r"\bPK\d{2}[\s-]?[A-Z]{4}(?:[\s-]?[A-Z0-9]{4}){4}\b",
    re.IGNORECASE,
)

# 3. Email addresses
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# 4. Pakistani phone numbers:
#    - Mobile: +92 3XX XXXXXXX, 0092 3XX XXXXXXX, 03XX-XXXXXXX, 03XXXXXXXXX
#    - Landline: +92 51/42/21/91/81 XXXXXXX or 051-XXXXXXX / (051) XXXXXXX
_PK_MOBILE_RE = re.compile(
    r"(?:(?:\+92|0092)[\s-]?|(?<!\d)0)3\d{2}[\s-]?\d{7}\b"
)
_PK_LANDLINE_RE = re.compile(
    r"(?:(?:\+92|0092)[\s-]?|\(0|(?<!\d)0)(?:21|42|51|61|71|81|91|41|52|55)\)?[\s-]?\d{7,8}\b"
)

# 5. Street / House / Plot / Apartment numbers (keeps sector/city names like E-11, Rawalpindi Cantt)
#    Requires whitespace (or `#`) before an alphanumeric unit identifier containing at least one digit
#    so normal English/Urdu words starting with "H" (e.g., "Handover", "Hameed") are never matched.
_STREET_HOUSE_RE = re.compile(
    r"\b(?:House|H\.|Plot|Flat|Apt\.?|Apartment|Suite|Shop|Unit|Bungalow)"
    r"(?:\s+(?:No\.?|Number|#)\s*|\s+|#\s*)(?=[A-Za-z0-9/-]*\d)[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)?\b"
    r"(?:\s*\((?:Upper|Lower|Ground|First|Second|Third)\s+(?:Portion|Floor)\))?"
    r"(?:\s*,?\s*(?:Street|St\.|Lane|Gali)\s*(?:(?:No\.?|Number|#)\s*)?(?=[A-Za-z0-9/-]*\d)[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)?)?",
    re.IGNORECASE,
)
_STREET_ONLY_RE = re.compile(
    r"\b(?:Street|St\.|Lane|Gali)\s+(?:(?:No\.?|Number|#)\s*)?(?=[A-Za-z0-9/-]*\d)[A-Za-z0-9]+(?:[-/][A-Za-z0-9]+)?\b",
    re.IGNORECASE,
)


@dataclass
class ScrubResult:
    """PII-redacted text alongside per-category replacement counts for auditability."""

    anonymized_text: str
    redaction_counts: dict[str, int] = field(default_factory=dict)

    @property
    def total_redactions(self) -> int:
        return sum(self.redaction_counts.values())


def _sub_and_count(pattern: re.Pattern[str], repl: str, text: str) -> tuple[str, int]:
    """Run regex substitution and return `(updated_text, replacements_made)`."""
    return pattern.subn(repl, text)


def scrub_pii(
    text: str,
    known_names: list[str] | None = None,
    role_names: dict[str, str] | None = None,
) -> ScrubResult:
    """
    Redact Pakistani personal identifiers from lease text before storage or LLM calls.

    Args:
        text: Raw clause or document text.
        known_names: Optional list of full names (witnesses, father names, etc.)
            to replace with `[REDACTED_NAME]`.
        role_names: Optional mapping such as `{"LANDLORD": "Ali Khan", "TENANT": "Usman Tariq"}`
            to replace with role-preserving tokens (`[LANDLORD_NAME]`, `[TENANT_NAME]`).

    Returns:
        `ScrubResult` containing `anonymized_text` and `redaction_counts`.
    """
    if not text:
        return ScrubResult(anonymized_text="", redaction_counts={})

    counts: dict[str, int] = {}
    out = text

    # Order matters: IBAN and dashed CNIC before raw 13-digit CNIC and phones
    out, n_iban = _sub_and_count(_PK_IBAN_RE, "[REDACTED_IBAN]", out)
    if n_iban:
        counts["iban"] = n_iban

    out, n_cnic_d = _sub_and_count(_CNIC_DASHED_RE, "[REDACTED_CNIC]", out)
    out, n_cnic_r = _sub_and_count(_CNIC_RAW_RE, "[REDACTED_CNIC]", out)
    if n_cnic_d + n_cnic_r:
        counts["cnic"] = n_cnic_d + n_cnic_r

    out, n_email = _sub_and_count(_EMAIL_RE, "[REDACTED_EMAIL]", out)
    if n_email:
        counts["email"] = n_email

    out, n_mob = _sub_and_count(_PK_MOBILE_RE, "[REDACTED_PHONE]", out)
    out, n_land = _sub_and_count(_PK_LANDLINE_RE, "[REDACTED_PHONE]", out)
    if n_mob + n_land:
        counts["phone"] = n_mob + n_land

    # Redact explicit role names and known party/witness/father names BEFORE address regex
    # so names are cleanly scrubbed in full without partial collisions.
    n_names = 0
    if role_names:
        ordered_roles = sorted(
            ((role, name.strip()) for role, name in role_names.items() if name and len(name.strip()) >= 3),
            key=lambda kv: len(kv[1]),
            reverse=True,
        )
        for role, name in ordered_roles:
            token = f"[{role.upper()}_NAME]"
            pat = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
            out, c = pat.subn(token, out)
            n_names += c

    if known_names:
        ordered_names = sorted(
            {n.strip() for n in known_names if n and len(n.strip()) >= 3},
            key=len,
            reverse=True,
        )
        for name in ordered_names:
            pat = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
            out, c = pat.subn("[REDACTED_NAME]", out)
            n_names += c

    if n_names:
        counts["name"] = n_names

    out, n_house = _sub_and_count(_STREET_HOUSE_RE, "[REDACTED_ADDRESS]", out)
    out, n_street = _sub_and_count(_STREET_ONLY_RE, "[REDACTED_ADDRESS]", out)
    if n_house + n_street:
        counts["address"] = n_house + n_street

    return ScrubResult(anonymized_text=out, redaction_counts=counts)
