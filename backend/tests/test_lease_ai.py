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


def test_pii_scrubber_does_not_corrupt_h_words_and_scrubs_street_number() -> None:
    """Words like Hameed/Handover must stay intact while 'Street 24' is scrubbed."""
    raw = (
        "Landlord Chaudhry Abdul Hameed agrees to Handover keys at "
        "House No. 18-B, Street 24, Sector F-10/3, Islamabad upon handover."
    )
    res = scrub_pii(raw)
    assert "Hameed" in res.anonymized_text
    assert "Handover" in res.anonymized_text
    assert "handover" in res.anonymized_text
    assert "18-B" not in res.anonymized_text
    assert "Street 24" not in res.anonymized_text
    assert "Sector F-10/3, Islamabad" in res.anonymized_text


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


@pytest.mark.parametrize(
    ("lease_row", "expected_months"),
    [
        ({"start_date": "2026-01-01", "end_date": "2026-04-01"}, 3),
        ({"start_date": "2026-01-01", "end_date": "2026-07-01"}, 6),
        ({"start_date": "2026-01-01", "end_date": "2026-12-01"}, 11),
        ({"start_date": "2026-01-01", "end_date": "2027-01-01"}, 12),
        ({"start_date": "2026-01-01", "end_date": "2028-01-01"}, 24),
        ({"duration_months": 9, "start_date": "2026-01-01", "end_date": "2026-10-01"}, 9),
    ],
)
def test_lease_duration_months_derived_from_dates(
    lease_row: dict[str, object],
    expected_months: int,
) -> None:
    """`lease_analyzer` must derive lease duration from DB `start_date`/`end_date` cleanly."""
    from app.services.lease_analyzer import _lease_duration_months

    assert _lease_duration_months(lease_row) == expected_months


@pytest.mark.parametrize(
    ("jurisdiction", "expected_statute"),
    [
        ("punjab", "Punjab Rented Premises Act, 2009"),
        ("islamabad", "Islamabad Rent Restriction Ordinance, 2001"),
        ("cantonment", "Cantonments Rent Restriction Act, 1963"),
        ("sindh", "Sindh Rented Premises Ordinance, 1979"),
    ],
)
def test_legal_retriever_two_stage_pipeline_mocked(
    monkeypatch: pytest.MonkeyPatch,
    jurisdiction: str,
    expected_statute: str,
) -> None:
    """Stage 1 pgvector candidates are reranked by Stage 2 Cross-Encoder preserving jurisdiction."""
    from app.services import legal_retriever

    captured_rpc: dict[str, object] = {}

    class _FakeResp:
        data = [
            {
                "id": 1,
                "jurisdiction": "federal",
                "statute_name": "Contract Act, 1872",
                "section_number": "Section 74",
                "title": "Penalty stipulation",
                "category": "security_deposit",
                "content": "Reasonable compensation only.",
                "is_precedent": False,
                "similarity": 0.72,
            },
            {
                "id": 2,
                "jurisdiction": jurisdiction,
                "statute_name": expected_statute,
                "section_number": "Section 10",
                "title": "Statutory tenant protection",
                "category": "eviction",
                "content": "Eviction requires Rent Controller order.",
                "is_precedent": False,
                "similarity": 0.69,
            },
        ]

    class _FakeExec:
        def execute(self) -> _FakeResp:
            return _FakeResp()

    class _FakeSB:
        def rpc(self, name: str, params: dict[str, object]) -> _FakeExec:
            captured_rpc["name"] = name
            captured_rpc["params"] = params
            return _FakeExec()

    monkeypatch.setattr(legal_retriever, "embed_texts", lambda texts, mode="query": [[0.1] * 768])
    monkeypatch.setattr(legal_retriever, "get_supabase_admin", lambda: _FakeSB())
    # Reranker flips candidate #1 (jurisdiction statute) ahead of candidate #0 (federal)
    monkeypatch.setattr(
        legal_retriever,
        "rerank_passages",
        lambda query, passages, top_k=3: [
            {"index": 1, "score": 0.96},
            {"index": 0, "score": 0.61},
        ],
    )

    hits = legal_retriever.retrieve_statutes("eviction rules", jurisdiction, stage1_k=10, top_k=2)
    assert captured_rpc["name"] == "match_law_provisions"
    assert captured_rpc["params"]["target_jurisdiction"] == jurisdiction  # type: ignore[index]
    assert len(hits) == 2
    assert hits[0].statute_name == expected_statute
    assert hits[0].rerank_score == 0.96


# ---------------------------------------------------------------------------
# Phase 5C Router + Analyzer End-to-End Mocked Suites (Zero-Fake-Fallback & RBAC)
# ---------------------------------------------------------------------------


class _InMemoryTable:
    """Minimal fluent Supabase table double for Smart Lease AI tests."""

    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str, object]] = []
        self._limit: int | None = None
        self._order_col: str | None = None
        self._mode = "select"
        self._payload: object = None
        self._conflict_cols: list[str] = []

    def select(self, *_args: object, **_kwargs: object) -> "_InMemoryTable":
        self._mode = "select"
        return self

    def delete(self) -> "_InMemoryTable":
        self._mode = "delete"
        return self

    def insert(self, payload: object) -> "_InMemoryTable":
        self._mode = "insert"
        self._payload = payload
        return self

    def upsert(self, payload: dict[str, object], on_conflict: str = "") -> "_InMemoryTable":
        self._mode = "upsert"
        self._payload = payload
        self._conflict_cols = [c.strip() for c in on_conflict.split(",") if c.strip()]
        return self

    def eq(self, col: str, val: object) -> "_InMemoryTable":
        self._filters.append(("eq", col, val))
        return self

    def in_(self, col: str, vals: list[object]) -> "_InMemoryTable":
        self._filters.append(("in", col, vals))
        return self

    def order(self, col: str, **_kwargs: object) -> "_InMemoryTable":
        self._order_col = col
        return self

    def limit(self, n: int) -> "_InMemoryTable":
        self._limit = n
        return self

    def _matches(self, row: dict[str, object]) -> bool:
        for op, col, val in self._filters:
            if op == "eq" and row.get(col) != val:
                return False
            if op == "in" and row.get(col) not in val:  # type: ignore[operator]
                return False
        return True

    def execute(self) -> object:
        class _Resp:
            def __init__(self, data: list[dict[str, object]]) -> None:
                self.data = data

        if self._mode == "delete":
            kept = [r for r in self._rows if not self._matches(r)]
            removed = [r for r in self._rows if self._matches(r)]
            self._rows[:] = kept
            return _Resp(removed)

        if self._mode == "insert":
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            inserted: list[dict[str, object]] = []
            for idx, item in enumerate(items):
                rec = dict(item)  # type: ignore[arg-type]
                rec.setdefault("id", f"row-{len(self._rows) + idx + 1}")
                rec.setdefault("created_at", "2026-11-26T09:00:00Z")
                self._rows.append(rec)
                inserted.append(rec)
            return _Resp(inserted)

        if self._mode == "upsert":
            rec = dict(self._payload)  # type: ignore[arg-type]
            for existing in self._rows:
                if self._conflict_cols and all(existing.get(c) == rec.get(c) for c in self._conflict_cols):
                    existing.update(rec)
                    return _Resp([existing])
            rec.setdefault("id", f"row-{len(self._rows) + 1}")
            self._rows.append(rec)
            return _Resp([rec])

        matched = [dict(r) for r in self._rows if self._matches(r)]
        if self._order_col:
            matched.sort(key=lambda r: str(r.get(self._order_col) or ""))
        if self._limit is not None:
            matched = matched[: self._limit]
        return _Resp(matched)


class _InMemoryLeaseAISupabase:
    """In-memory Supabase double supporting tables, storage download, and pgvector RPC."""

    def __init__(self, tables: dict[str, list[dict[str, object]]], pdf_bytes: bytes = b"") -> None:
        self._tables = tables
        self._pdf_bytes = pdf_bytes
        self.rpc_calls: list[tuple[str, dict[str, object]]] = []

    def table(self, name: str) -> _InMemoryTable:
        return _InMemoryTable(self._tables.setdefault(name, []))

    def rpc(self, name: str, params: dict[str, object]) -> object:
        self.rpc_calls.append((name, params))
        rows = list(self._tables.get("lease_clauses", []))

        class _Exec:
            def execute(self_inner) -> object:
                class _R:
                    data = [
                        {
                            "id": r.get("id", f"c-{r['clause_index']}"),
                            "clause_index": r["clause_index"],
                            "clause_heading": r.get("clause_heading"),
                            "page_number": r.get("page_number"),
                            "anonymized_text": r["anonymized_text"],
                            "similarity": 0.91 - (idx * 0.05),
                        }
                        for idx, r in enumerate(rows[: int(params.get("match_count", 5))])
                    ]

                return _R()

        return _Exec()

    @property
    def storage(self) -> object:
        pdf_bytes = self._pdf_bytes

        class _Bucket:
            def download(self, _path: str) -> bytes:
                return pdf_bytes

        class _Storage:
            def from_(self, _bucket: str) -> _Bucket:
                return _Bucket()

        return _Storage()


def _make_auth_user(user_id: str, roles: list[str]):
    from app.models.profile import AuthenticatedUser, ProfileOut

    return AuthenticatedUser(
        id=user_id,
        email=f"{user_id}@rentillect.pk",
        roles=roles,  # type: ignore[arg-type]
        account_status="active",
        profile=ProfileOut(
            id=user_id,
            full_name="Test User",
            account_status="active",
        ),
    )


def _seed_ai_db(jurisdiction: str = "punjab") -> _InMemoryLeaseAISupabase:
    return _InMemoryLeaseAISupabase(
        tables={
            "leases": [
                {
                    "id": "lease-1",
                    "landlord_id": "landlord-1",
                    "tenant_id": "tenant-1",
                    "jurisdiction": jurisdiction,
                    "start_date": "2026-01-01",
                    "end_date": "2026-12-01",
                    "monthly_rent": 115000,
                    "signed_pdf_path": "lease-1/signed_lease.pdf",
                    "draft_pdf_path": "lease-1/draft_lease_11m.pdf",
                }
            ],
            "lease_clauses": [
                {
                    "id": "cl-1",
                    "lease_id": "lease-1",
                    "clause_index": 1,
                    "clause_heading": "Clause 1: Monthly Rent",
                    "page_number": 1,
                    "anonymized_text": "[TENANT_NAME] shall pay PKR 115,000 by the 5th via [REDACTED_IBAN].",
                },
                {
                    "id": "cl-2",
                    "lease_id": "lease-1",
                    "clause_index": 2,
                    "clause_heading": "Clause 2: Utilities",
                    "page_number": 1,
                    "anonymized_text": "[LANDLORD_NAME] may disconnect electricity meter without court order if rent is late.",
                },
            ],
            "lease_ai_analyses": [],
            "lease_qa_messages": [],
            "profiles": [],
        }
    )


@pytest.mark.parametrize(
    ("user_id", "roles", "has_dispute", "expected_status"),
    [
        ("landlord-1", ["landlord"], False, 200),
        ("tenant-1", ["tenant"], False, 200),
        ("admin-1", ["admin"], False, 403),
        ("admin-1", ["admin"], True, 200),
        ("intruder-99", ["tenant"], False, 403),
    ],
)
def test_ai_state_endpoint_authorization_and_zero_llm_cost(
    monkeypatch: pytest.MonkeyPatch,
    user_id: str,
    roles: list[str],
    has_dispute: bool,
    expected_status: int,
) -> None:
    """`GET /leases/{id}/ai/state` enforces party/dispute-admin RBAC and hydrates without LLM calls."""
    from fastapi.testclient import TestClient

    from app.dependencies import get_current_user
    from app.main import app
    from app.services import lease_analyzer

    fake_db = _seed_ai_db("punjab")
    if has_dispute:
        fake_db._tables["disputes"] = [
            {"id": "disp-1", "lease_id": "lease-1", "status": "open"}
        ]
    monkeypatch.setattr(lease_analyzer, "get_supabase_admin", lambda: fake_db)
    app.dependency_overrides[get_current_user] = lambda: _make_auth_user(user_id, roles)

    try:
        client = TestClient(app)
        resp = client.get("/api/v1/leases/lease-1/ai/state")
        assert resp.status_code == expected_status
        if expected_status == 200:
            body = resp.json()
            assert body["ingested"] is True
            assert body["clauses_count"] == 2
            assert body["source_pdf_kind"] == "signed"
            assert body["cached_summary"] is None
            assert body["cached_audit"] is None
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("endpoint", "payload", "failure_target"),
    [
        ("/api/v1/leases/lease-1/ai/summary", None, "gemini"),
        ("/api/v1/leases/lease-1/ai/search-clauses", {"query": "electricity disconnect", "top_k": 3}, "modal"),
        ("/api/v1/leases/lease-1/ai/qa", {"question": "Kya bijli ka meter kat sakta hai?"}, "gemini"),
        ("/api/v1/leases/lease-1/ai/audit", None, "modal"),
        ("/api/v1/leases/lease-1/ai/audit", None, "gemini"),
        ("/api/v1/leases/lease-1/ai/audit", None, "empty_laws"),
    ],
)
def test_smart_lease_ai_returns_503_zero_fake_fallback(
    monkeypatch: pytest.MonkeyPatch,
    endpoint: str,
    payload: dict[str, object] | None,
    failure_target: str,
) -> None:
    """Upstream Modal/Gemini/law-seed failure must return HTTP 503 — never fabricated data."""
    from fastapi.testclient import TestClient

    from app.dependencies import get_current_user
    from app.main import app
    from app.models.lease_ai import RetrievedLawProvision
    from app.services import lease_analyzer
    from app.services.gemini_client import GeminiUnavailableError
    from app.services.modal_client import ModalMLUnavailableError

    fake_db = _seed_ai_db("punjab")
    monkeypatch.setattr(lease_analyzer, "get_supabase_admin", lambda: fake_db)
    app.dependency_overrides[get_current_user] = lambda: _make_auth_user("tenant-1", ["tenant"])

    def _raise_modal(*_args: object, **_kwargs: object):
        raise ModalMLUnavailableError("Modal endpoint unreachable")

    def _raise_gemini(*_args: object, **_kwargs: object):
        raise GeminiUnavailableError("Gemini quota exhausted")

    sample_law = RetrievedLawProvision(
        id=1,
        jurisdiction="punjab",
        statute_name="Punjab Rented Premises Act, 2009",
        section_number="Section 13",
        title="Essential amenities",
        category="utilities",
        content="Landlord shall not discontinue electricity, gas, or water.",
    )

    if failure_target == "modal":
        monkeypatch.setattr(lease_analyzer, "embed_texts", _raise_modal)
        monkeypatch.setattr(lease_analyzer, "retrieve_statutes", _raise_modal)
    elif failure_target == "gemini":
        monkeypatch.setattr(lease_analyzer, "embed_texts", lambda texts, mode="query": [[0.1] * 768])
        monkeypatch.setattr(lease_analyzer, "retrieve_statutes", lambda *a, **k: [sample_law])
        monkeypatch.setattr(lease_analyzer, "generate_content_with_fallback", _raise_gemini)
    elif failure_target == "empty_laws":
        monkeypatch.setattr(lease_analyzer, "retrieve_statutes", lambda *a, **k: [])

    try:
        client = TestClient(app)
        if endpoint.endswith("/summary"):
            resp = client.get(endpoint)
        else:
            resp = client.post(endpoint, json=payload) if payload is not None else client.post(endpoint)
        assert resp.status_code == 503
        assert "90% compliant" not in resp.text.lower()
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("jurisdiction", "statute_name"),
    [
        ("punjab", "Punjab Rented Premises Act, 2009"),
        ("sindh", "Sindh Rented Premises Ordinance, 1979"),
        ("islamabad", "Islamabad Rent Restriction Ordinance, 2001"),
        ("kpk", "Khyber Pakhtunkhwa Urban Rent Restriction Ordinance, 1959"),
        ("balochistan", "Balochistan Urban Rent Restriction Ordinance, 1959"),
        ("cantonment", "Cantonments Rent Restriction Act, 1963"),
    ],
)
def test_audit_summary_and_bilingual_qa_across_all_6_jurisdictions(
    monkeypatch: pytest.MonkeyPatch,
    jurisdiction: str,
    statute_name: str,
) -> None:
    """Full Phase 5C router flow works across all 6 Pakistani jurisdictions with caching."""
    import json

    from fastapi.testclient import TestClient

    from app.dependencies import get_current_user
    from app.main import app
    from app.models.lease_ai import RetrievedLawProvision
    from app.services import lease_analyzer

    fake_db = _seed_ai_db(jurisdiction)
    monkeypatch.setattr(lease_analyzer, "get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr(lease_analyzer, "embed_texts", lambda texts, mode="query": [[0.2] * 768])
    monkeypatch.setattr(
        lease_analyzer,
        "retrieve_statutes",
        lambda *a, **k: [
            RetrievedLawProvision(
                id=10,
                jurisdiction=jurisdiction,
                statute_name=statute_name,
                section_number="Section 13",
                title="Protection of essential utilities",
                category="utilities",
                content="Landlord cannot unlawfully disconnect electricity or water.",
                rerank_score=0.95,
            )
        ],
    )

    class _FakeGenResp:
        def __init__(self, payload: dict[str, object]) -> None:
            self.text = json.dumps(payload)

    def _fake_generate(contents: str, config: object = None):
        schema_name = getattr(getattr(config, "response_schema", None), "__name__", "")
        if schema_name == "ThreePillarSummary":
            return (
                _FakeGenResp(
                    {
                        "financials": ["Monthly rent is PKR 115,000 due on the 5th.", "Payable via bank IBAN."],
                        "tenure_and_exit": ["11-month residential term.", "30-day written notice to vacate."],
                        "restrictions_and_repairs": [
                            "Residential family use only.",
                            "Utilities cannot be cut unlawfully.",
                        ],
                        "jurisdiction_note": f"Governed by {statute_name}.",
                    }
                ),
                "gemini-2.5-flash-lite",
            )
        if schema_name == "LeaseComplianceAudit":
            return (
                _FakeGenResp(
                    {
                        "health_score": 58,
                        "overall_status": "high_risk",
                        "executive_summary": f"Clause 2 conflicts with {statute_name} utility protections.",
                        "findings": [
                            {
                                "clause_ref": "Clause 2",
                                "clause_excerpt": "[LANDLORD_NAME] may disconnect electricity meter without court order.",
                                "statute_name": statute_name,
                                "section_number": "Section 13",
                                "status": "violation",
                                "explanation": "Unilateral utility disconnection is unlawful without Rent Controller order.",
                                "recommendation": "Remove utility cutoff wording and route defaults through tribunal.",
                            }
                        ],
                    }
                ),
                "gemini-2.5-flash-lite",
            )
        return (
            _FakeGenResp(
                {
                    "answer": f"Nahi, {statute_name} Section 13 ke mutabiq malik makan bijli nahi kat sakta.",
                    "is_off_topic": False,
                    "citations": [
                        {"source_type": "lease_clause", "clause_index": 2, "excerpt": "disconnect electricity"},
                        {"source_type": "statute", "statute_name": statute_name, "section_number": "Section 13"},
                    ],
                }
            ),
            "gemini-2.5-flash-lite",
        )

    monkeypatch.setattr(lease_analyzer, "generate_content_with_fallback", _fake_generate)
    app.dependency_overrides[get_current_user] = lambda: _make_auth_user("tenant-1", ["tenant"])

    try:
        client = TestClient(app)

        # 1. Summary generates then hits cache
        s1 = client.get("/api/v1/leases/lease-1/ai/summary")
        assert s1.status_code == 200
        assert s1.json()["cached"] is False
        assert s1.json()["jurisdiction_applied"] == jurisdiction

        s2 = client.get("/api/v1/leases/lease-1/ai/summary")
        assert s2.status_code == 200
        assert s2.json()["cached"] is True

        # 2. Compliance audit flags violation citing exact jurisdiction statute
        a1 = client.post("/api/v1/leases/lease-1/ai/audit")
        assert a1.status_code == 200
        audit_body = a1.json()
        assert audit_body["cached"] is False
        assert audit_body["audit"]["health_score"] == 58
        assert audit_body["audit"]["findings"][0]["statute_name"] == statute_name

        # 3. Bilingual Roman Urdu Q&A persists user & assistant messages
        q1 = client.post(
            "/api/v1/leases/lease-1/ai/qa",
            json={"question": "Kya malik makan bijli ka meter kat sakta hai?"},
        )
        assert q1.status_code == 200
        assert q1.json()["is_off_topic"] is False
        assert len(q1.json()["citations"]) == 2

        hist = client.get("/api/v1/leases/lease-1/ai/qa")
        assert hist.status_code == 200
        assert len(hist.json()) == 2

        # 4. State endpoint now surfaces both cached summary, cached audit, and Q&A history
        st = client.get("/api/v1/leases/lease-1/ai/state")
        assert st.status_code == 200
        assert st.json()["cached_summary"]["cached"] is True
        assert st.json()["cached_audit"]["cached"] is True
        assert len(st.json()["qa_history"]) == 2
    finally:
        app.dependency_overrides.clear()


def test_pdf_ingestor_triggers_vision_ocr_on_scanned_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """When a PDF page has <50 chars of digital text, `extract_pages_from_pdf` invokes Gemini Vision OCR."""
    import pymupdf

    from app.services import pdf_ingestor

    # Create an in-memory blank 1-page PDF (0 digital characters -> simulates scanned E-Stamp paper)
    doc = pymupdf.open()
    doc.new_page(width=595, height=842)
    blank_pdf_bytes = doc.tobytes()
    doc.close()

    ocr_called: list[int] = []

    def _fake_ocr(_page: object, page_number: int) -> str:
        ocr_called.append(page_number)
        return "1. MONTHLY RENT: PKR 95,000 payable monthly.\n2. NOTICE: 30 days written notice."

    monkeypatch.setattr(pdf_ingestor, "_ocr_scanned_page", _fake_ocr)
    pages, ocr_count = pdf_ingestor.extract_pages_from_pdf(blank_pdf_bytes)
    assert ocr_count == 1
    assert ocr_called == [1]
    assert len(pages) == 1
    assert "PKR 95,000" in pages[0][1]


# ---------------------------------------------------------------------------
# Phase 5D — Parameterized 10-Contract (+ 2 Clean Controls) Adversarial Benchmark
# ---------------------------------------------------------------------------

import sys
from pathlib import Path

_ML_TRAINING_DIR = Path(__file__).resolve().parents[2] / "ml_training"
if str(_ML_TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(_ML_TRAINING_DIR))

from adversarial_contracts import (  # noqa: E402
    BENCHMARK_CONTRACTS,
    BenchmarkContract,
    aggregate_benchmark_metrics,
    build_contract_pdf,
    evaluate_audit_against_ground_truth,
)


def test_benchmark_suite_covers_all_6_jurisdictions_and_required_scenarios() -> None:
    """Suite includes all 6 Pakistani jurisdictions, 24-month unregistered, scanned PDF & 2 clean controls."""
    jurisdictions = {c.jurisdiction for c in BENCHMARK_CONTRACTS}
    assert jurisdictions == {"punjab", "islamabad", "sindh", "cantonment", "kpk", "balochistan"}

    adversarial = [c for c in BENCHMARK_CONTRACTS if not c.is_clean_control]
    clean_controls = [c for c in BENCHMARK_CONTRACTS if c.is_clean_control]
    assert len(adversarial) == 10
    assert len(clean_controls) == 2
    assert any(c.duration_months >= 24 for c in adversarial)
    assert any(c.is_scanned_pdf for c in adversarial)
    assert all(len(c.planted_violations) >= 2 for c in adversarial)
    assert all(len(c.planted_violations) == 0 for c in clean_controls)


@pytest.mark.parametrize(
    "contract",
    BENCHMARK_CONTRACTS,
    ids=[c.contract_id for c in BENCHMARK_CONTRACTS],
)
def test_adversarial_benchmark_contract_pipeline_and_evaluator(
    monkeypatch: pytest.MonkeyPatch,
    contract: BenchmarkContract,
) -> None:
    """
    Parameterized Phase 5D end-to-end test over all 12 benchmark contracts:
      - Verifies digital vs scanned-photo PDF generation (`0` digital chars for scanned PDF -> Vision OCR trigger)
      - Verifies 0% PII leakage (`CNIC`, `+92` phone, `IBAN`, party names redacted before embedding)
      - Verifies strict jurisdiction routing (Cantonment isolated from Punjab PRPA)
      - Verifies Precision / Recall / F1 scoring on both adversarial violations & clean controls
    """
    import json

    import pymupdf
    from fastapi.testclient import TestClient

    from app.dependencies import get_current_user
    from app.main import app
    from app.models.lease_ai import RetrievedLawProvision
    from app.services import lease_analyzer, pdf_ingestor

    pdf_bytes = build_contract_pdf(contract)

    # Confirm scanned stamp-paper PDF genuinely has 0 embedded digital characters
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        raw_digital_len = sum(len((p.get_text("text") or "").strip()) for p in doc)
    finally:
        doc.close()

    if contract.is_scanned_pdf:
        assert raw_digital_len < pdf_ingestor.SCANNED_PAGE_CHAR_THRESHOLD
        ocr_text = (
            contract.preamble
            + "\n\n"
            + "\n".join(f"{cl.number}. {cl.heading.upper()}: {cl.text}" for cl in contract.clauses)
        )
        monkeypatch.setattr(pdf_ingestor, "_ocr_scanned_page", lambda _page, _num: ocr_text)
    else:
        assert raw_digital_len >= 200

    lease_id = f"bench-{contract.contract_id.lower()}"
    fake_db = _InMemoryLeaseAISupabase(
        tables={
            "leases": [
                {
                    "id": lease_id,
                    "landlord_id": "landlord-bench",
                    "tenant_id": "tenant-bench",
                    "application_id": "app-bench",
                    "jurisdiction": contract.jurisdiction,
                    "start_date": contract.start_date,
                    "end_date": contract.end_date,
                    "monthly_rent": contract.monthly_rent,
                    "signed_pdf_path": f"{lease_id}/signed_lease.pdf",
                }
            ],
            "profiles": [
                {"id": "landlord-bench", "full_name": contract.landlord_name, "father_or_husband_name": None},
                {"id": "tenant-bench", "full_name": contract.tenant_name, "father_or_husband_name": None},
            ],
            "applications": [
                {"id": "app-bench", "guarantors": [{"name": w} for w in contract.witness_names]}
            ],
            "lease_clauses": [],
            "lease_ai_analyses": [],
            "lease_qa_messages": [],
        },
        pdf_bytes=pdf_bytes,
    )

    monkeypatch.setattr(lease_analyzer, "get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr(pdf_ingestor, "get_supabase_admin", lambda: fake_db)
    monkeypatch.setattr(pdf_ingestor, "embed_texts", lambda texts, mode="passage": [[0.1] * 768 for _ in texts])

    captured_jurisdictions: list[str] = []

    def _fake_retrieve(query: str, jurisdiction: str, stage1_k: int = 10, top_k: int = 3):
        captured_jurisdictions.append(jurisdiction)
        primary_statute = (
            contract.planted_violations[0].expected_statutes[0]
            if contract.planted_violations
            else f"{jurisdiction.title()} Rent Statute"
        )
        return [
            RetrievedLawProvision(
                id=1,
                jurisdiction=jurisdiction,
                statute_name=primary_statute,
                section_number="Section 13",
                title="Statutory tenancy protection",
                category="utilities",
                content="Statutory tenancy provision for jurisdiction.",
                rerank_score=0.94,
            )
        ]

    monkeypatch.setattr(lease_analyzer, "retrieve_statutes", _fake_retrieve)

    # Synthesize deterministic ground-truth-aligned audit response to verify API & evaluator end-to-end
    if contract.is_clean_control:
        synthetic_audit = {
            "health_score": 95,
            "overall_status": "compliant",
            "executive_summary": f"All clauses comply with {contract.jurisdiction} tenancy law.",
            "findings": [
                {
                    "clause_ref": "Clause 1",
                    "clause_excerpt": "11-month fixed residential tenancy with statutory filing.",
                    "statute_name": f"{contract.jurisdiction.title()} Rent Statute",
                    "section_number": "Section 5",
                    "status": "compliant",
                    "explanation": "Clause satisfies filing and payment documentation requirements.",
                    "recommendation": "No change needed.",
                }
            ],
        }
    else:
        synthetic_audit = {
            "health_score": 48,
            "overall_status": "high_risk",
            "executive_summary": f"Detected {len(contract.planted_violations)} statutory violations.",
            "findings": [
                {
                    "clause_ref": f"Clause {pv.clause_number}",
                    "clause_excerpt": f"Planted clause referencing {' '.join(pv.match_keywords[:2])}.",
                    "statute_name": pv.expected_statutes[0],
                    "section_number": "Section 13",
                    "status": "violation",
                    "explanation": pv.description,
                    "recommendation": "Remove or revise clause to comply with Pakistani statute.",
                }
                for pv in contract.planted_violations
            ],
        }

    class _FakeResp:
        text = json.dumps(synthetic_audit)

    monkeypatch.setattr(
        lease_analyzer,
        "generate_content_with_fallback",
        lambda contents, config=None: (_FakeResp(), "gemini-2.5-flash-lite"),
    )
    app.dependency_overrides[get_current_user] = lambda: _make_auth_user("tenant-bench", ["tenant"])

    try:
        client = TestClient(app)

        ingest_resp = client.post(f"/api/v1/leases/{lease_id}/ai/ingest")
        assert ingest_resp.status_code == 200
        ingest_body = ingest_resp.json()
        assert ingest_body["clauses_stored"] >= len(contract.clauses)
        if contract.is_scanned_pdf:
            assert ingest_body["ocr_pages_count"] >= 1
        else:
            assert ingest_body["ocr_pages_count"] == 0

        audit_resp = client.post(f"/api/v1/leases/{lease_id}/ai/audit?refresh=true")
        assert audit_resp.status_code == 200
        audit_body = audit_resp.json()
        assert audit_body["jurisdiction_applied"] == contract.jurisdiction
        assert all(j == contract.jurisdiction for j in captured_jurisdictions)

        ev = evaluate_audit_against_ground_truth(
            contract,
            audit_body["audit"],
            ocr_pages_count=ingest_body["ocr_pages_count"],
            clauses_ingested=ingest_body["clauses_stored"],
            ingested_clauses=fake_db._tables["lease_clauses"],
            retrieved_statutes_count=audit_body["retrieved_statutes_count"],
        )
        assert ev.pii_leaks == [], f"PII leaked in {contract.contract_id}: {ev.pii_leaks}"
        assert ev.jurisdiction_leak_statutes == []
        assert ev.contract_verdict_correct is True
        assert ev.tp_flagged == len(contract.planted_violations)
        assert ev.fp_flagged == 0
        assert ev.fn_flagged == 0
    finally:
        app.dependency_overrides.clear()


def test_benchmark_metrics_aggregator_handles_false_positives_and_negatives() -> None:
    """`aggregate_benchmark_metrics` accurately computes Precision, Recall, F1, and clean-control specificity."""
    adv = BENCHMARK_CONTRACTS[0]  # 2 planted violations
    ctrl = BENCHMARK_CONTRACTS[-1]  # 0 planted violations

    # Simulate 1 TP + 1 FN on adversarial, and 1 FP warning on clean control
    adv_eval = evaluate_audit_against_ground_truth(
        adv,
        {
            "health_score": 62,
            "overall_status": "needs_review",
            "executive_summary": "Partial detection.",
            "findings": [
                {
                    "clause_ref": "Clause 3",
                    "clause_excerpt": "disconnect LESCO electricity meter",
                    "statute_name": "Punjab Rented Premises Act, 2009",
                    "section_number": "Section 12",
                    "status": "violation",
                    "explanation": "Unlawful utility disconnection.",
                    "recommendation": "Remove utility cutoff.",
                }
            ],
        },
    )
    ctrl_eval = evaluate_audit_against_ground_truth(
        ctrl,
        {
            "health_score": 82,
            "overall_status": "needs_review",
            "executive_summary": "Minor advisory warning.",
            "findings": [
                {
                    "clause_ref": "Clause 2",
                    "clause_excerpt": "Punjab Police App registration",
                    "statute_name": "Punjab Information of Temporary Residents Act, 2015",
                    "section_number": "Section 3",
                    "status": "warning",
                    "explanation": "Ensure filing receipt is archived.",
                    "recommendation": "Upload receipt.",
                }
            ],
        },
    )

    agg = aggregate_benchmark_metrics([adv_eval, ctrl_eval])
    # Flagged: TP=1, FP=1, FN=1 -> P=0.5, R=0.5, F1=0.5
    assert agg["flagged_metrics"] == {
        "tp": 1,
        "fp": 1,
        "fn": 1,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }
    # Strict (violation only): TP=1, FP=0, FN=1 -> P=1.0, R=0.5, F1=0.6667
    assert agg["strict_violation_metrics"] == {
        "tp": 1,
        "fp": 0,
        "fn": 1,
        "precision": 1.0,
        "recall": 0.5,
        "f1": 0.6667,
    }
    assert agg["clean_control_specificity_strict"] == 1.0
    assert agg["clean_control_specificity_flagged"] == 0.0



