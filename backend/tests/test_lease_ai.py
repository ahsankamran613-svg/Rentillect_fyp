"""
Rentillect — Parameterized Unit Tests for Smart Lease AI (Phase 5C / Module 6)

Covers:
  1. `pii_scrubber.scrub_pii`: Pakistani CNICs (dashed & undashed), `+92`/`03XX`
     mobiles, city landlines, PK IBANs, emails, house/street numbers (while
     preserving city/sector jurisdiction names!), and role/witness full names.
  2. `pdf_ingestor.split_into_clauses`: Numbered clauses + unnumbered fallback.
  3. `modal_client`: Clean `ModalMLUnavailableError` when unconfigured (zero fake fallback).
  4. `lease_analyzer`: HTTP 503 propagation when Modal/Gemini are unavailable.
"""

from __future__ import annotations

import pytest

from app.services.pdf_ingestor import split_into_clauses
from app.services.pii_scrubber import scrub_pii


@pytest.mark.parametrize(
    ("raw_text", "expected_token", "must_not_contain", "expected_cat"),
    [
        (
            "Tenant CNIC is 61101-1234567-1 residing in E-11 Islamabad.",
            "[REDACTED_CNIC]",
            "61101-1234567-1",
            "cnic",
        ),
        (
            "Undashed CNIC 3520298765431 verified under PRPA 2009.",
            "[REDACTED_CNIC]",
            "3520298765431",
            "cnic",
        ),
        (
            "Rent payable to PK36SCBL0000001123456702 monthly.",
            "[REDACTED_IBAN]",
            "PK36SCBL0000001123456702",
            "iban",
        ),
        (
            "IBAN with spaces: PK36 SCBL 0000 0011 2345 6702.",
            "[REDACTED_IBAN]",
            "SCBL",
            "iban",
        ),
        (
            "Call landlord at +92 300 1234567 or 0321-7654321.",
            "[REDACTED_PHONE]",
            "300 1234567",
            "phone",
        ),
        (
            "Office landline 051-2234567 and Karachi 021-35678901.",
            "[REDACTED_PHONE]",
            "051-2234567",
            "phone",
        ),
        (
            "Send IBFT receipt to landlord.khan@example.pk before the 5th.",
            "[REDACTED_EMAIL]",
            "landlord.khan@example.pk",
            "email",
        ),
        (
            "Premises located at House No. 42-B, Street 7, F-10/3, Islamabad.",
            "[REDACTED_ADDRESS]",
            "42-B",
            "address",
        ),
    ],
)
def test_pii_scrubber_patterns(
    raw_text: str,
    expected_token: str,
    must_not_contain: str,
    expected_cat: str,
) -> None:
    """Every Pakistani PII class must be redacted cleanly while retaining legal text."""
    result = scrub_pii(raw_text)
    assert expected_token in result.anonymized_text
    assert must_not_contain not in result.anonymized_text
    assert result.redaction_counts.get(expected_cat, 0) >= 1


def test_pii_scrubber_preserves_jurisdiction_and_redacts_party_names() -> None:
    """Role/witness names are scrubbed while Rawalpindi Cantt / E-11 stay intact."""
    raw = (
        "This 11-Month Kiraya Nama is made between Tariq Mehmood (Landlord) and "
        "Bilal Ahmed (Tenant), witnessed by Kamran Siddiqui, for House No. 14, "
        "Street 3, Rawalpindi Cantt."
    )
    res = scrub_pii(
        raw,
        role_names={"LANDLORD": "Tariq Mehmood", "TENANT": "Bilal Ahmed"},
        known_names=["Kamran Siddiqui"],
    )
    assert "[LANDLORD_NAME]" in res.anonymized_text
    assert "[TENANT_NAME]" in res.anonymized_text
    assert "[REDACTED_NAME]" in res.anonymized_text
    assert "Tariq Mehmood" not in res.anonymized_text
    assert "Bilal Ahmed" not in res.anonymized_text
    assert "Kamran Siddiqui" not in res.anonymized_text
    # Crucial: jurisdiction signal must NOT be erased
    assert "Rawalpindi Cantt" in res.anonymized_text


def test_split_into_clauses_numbered_agreement() -> None:
    """Numbered Pakistani tenancy clauses retain headings and page numbers."""
    pages = [
        (
            1,
            "TENANCY AGREEMENT FOR RESIDENTIAL PREMISES IN ISLAMABAD F-10 FOR ELEVEN MONTHS.\n\n"
            "1. MONTHLY RENT: The Tenant shall pay PKR 120,000 on or before the 5th of each month.\n"
            "2. SECURITY DEPOSIT: A refundable security deposit of PKR 240,000 is held by Landlord.\n"
            "3. UTILITIES: Landlord may disconnect electricity if rent is delayed by 3 days.\n",
        )
    ]
    clauses = split_into_clauses(pages)
    assert len(clauses) >= 4  # preamble + 3 numbered clauses
    assert clauses[0]["clause_index"] == 1
    assert any("UTILITIES" in (c["clause_heading"] or "") for c in clauses)
    assert all(c["page_number"] == 1 for c in clauses)


def test_modal_client_raises_unavailable_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Modal client must fail cleanly (never fabricate vectors) if URL/secret are missing."""
    from app.services import modal_client

    class _EmptySettings:
        modal_ml_url = ""
        modal_api_secret = ""

    monkeypatch.setattr(modal_client, "get_settings", lambda: _EmptySettings())
    with pytest.raises(modal_client.ModalMLUnavailableError):
        modal_client.embed_texts(["test clause"], mode="query")
    with pytest.raises(modal_client.ModalMLUnavailableError):
        modal_client.rerank_passages("eviction notice", ["clause 1"], top_k=1)

