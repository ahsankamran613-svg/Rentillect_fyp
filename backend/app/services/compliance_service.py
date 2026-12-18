"""
Rentillect — Dynamic Pakistani Compliance Checklist Service (Phase 4 / Module 5)

Generates and manages jurisdiction-specific statutory compliance checklists
across all 6 Pakistani rental regimes (`punjab`, `sindh`, `islamabad`, `kpk`,
`balochistan`, `cantonment`) plus the automatic Registration Act, 1908 Sec. 17
requirement whenever a lease term is 12 months or longer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import uuid

from fastapi import HTTPException, status
from supabase import Client

from app.models.compliance import ComplianceProofSummary, ComplianceStepOut
from app.services.file_validation import PDF_AND_IMAGE_MIMES, validate_uploaded_file

VAULT_BUCKET = "vault"
SIGNED_URL_TTL_SECONDS = 300
MAX_PROOF_BYTES = 15 * 1024 * 1024  # 15 MB


@dataclass(frozen=True)
class ComplianceStepTemplate:
    """Immutable blueprint for a single statutory compliance step."""

    step_key: str
    title: str
    legal_reference: str
    deadline_days: int | None = None
    is_mandatory: bool = True


# Exact 6-jurisdiction Pakistani statutory checklist templates
JURISDICTION_CHECKLIST_MAP: dict[str, tuple[ComplianceStepTemplate, ...]] = {
    "punjab": (
        ComplianceStepTemplate(
            step_key="estamp_challan_32a",
            title="Purchase Punjab E-Stamp Challan 32-A",
            legal_reference="Stamp Act 1899 — Execute lease on Punjab E-Stamp Challan 32-A",
        ),
        ComplianceStepTemplate(
            step_key="witness_signatures",
            title="Obtain 2 Adult Witness Signatures with CNICs",
            legal_reference="PRPA 2009 Sec. 6 — Signed by Landlord, Tenant, and 2 Adult Witnesses",
        ),
        ComplianceStepTemplate(
            step_key="rent_registrar_filing",
            title="File Signed Lease with Rent Registrar",
            legal_reference="PRPA 2009 Sec. 5 & 9 — Avoids 10% Landlord / 5% Tenant Tribunal Fine",
            deadline_days=15,
        ),
        ComplianceStepTemplate(
            step_key="punjab_police_app",
            title="Submit Tenant Details via Punjab Police App / Khidmat Markaz",
            legal_reference="Punjab Info. of Temporary Residents Act 2015 — Police App / Khidmat Markaz",
            deadline_days=15,
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial LESCO/MEPCO & SNGPL Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in electricity and gas readings",
        ),
    ),
    "sindh": (
        ComplianceStepTemplate(
            step_key="stamp_paper",
            title="Execute Lease on Sindh Stamp Paper",
            legal_reference="Stamp Act 1899 — Sindh Stamp Paper Execution",
        ),
        ComplianceStepTemplate(
            step_key="witness_signatures",
            title="Obtain 2 Adult Witness Signatures with CNICs",
            legal_reference="SRPO 1979 — Signed by Landlord, Tenant, and 2 Adult Witnesses",
        ),
        ComplianceStepTemplate(
            step_key="srpo_attestation",
            title="Attest Lease with Rent Controller / Civil Judge / Magistrate",
            legal_reference="SRPO 1979 Sec. 5 — Attestation by Rent Controller, Civil Judge, or Magistrate",
        ),
        ComplianceStepTemplate(
            step_key="sindh_trust_portal",
            title="Register Tenant on Sindh Police TRUST Portal",
            legal_reference="Sindh Info. of Temporary Residents Act 2015 — TRUST Portal (48 hrs)",
            deadline_days=2,
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial K-Electric & SSGC Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in K-Electric and SSGC readings",
        ),
    ),
    "islamabad": (
        ComplianceStepTemplate(
            step_key="stamp_paper",
            title="Execute Lease on ICT Stamp Paper",
            legal_reference="Stamp Act 1899 — ICT Stamp Paper Execution",
        ),
        ComplianceStepTemplate(
            step_key="witness_signatures",
            title="Obtain 2 Adult Witness Signatures with CNICs",
            legal_reference="IRRO 2001 — Signed by Landlord, Tenant, and 2 Adult Witnesses",
        ),
        ComplianceStepTemplate(
            step_key="ict_rent_controller",
            title="Submit Signed Lease to ICT Rent Controller",
            legal_reference="IRRO 2001 / Amendment Act 2021 — Submit Lease to Rent Controller",
            deadline_days=30,
        ),
        ComplianceStepTemplate(
            step_key="ict_police_verification",
            title="Complete ICT Police Tenant Verification",
            legal_reference="ICT Police Tenant Registration — Online Portal / Khidmat Markaz F-6",
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial IESCO & SNGPL Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in IESCO and SNGPL readings",
        ),
    ),
    "kpk": (
        ComplianceStepTemplate(
            step_key="estamp_kp",
            title="Execute Lease on KP E-Stamp Paper",
            legal_reference="Stamp Act 1899 — KP E-Stamp Paper Execution",
        ),
        ComplianceStepTemplate(
            step_key="two_cnic_references",
            title="Verify 2 References with Valid CNICs",
            legal_reference="KP Rented Buildings Security Act 2014 — 2 Verified References with CNICs",
        ),
        ComplianceStepTemplate(
            step_key="kp_police_24h",
            title="Submit Signed Lease & CNICs to Local Police Station",
            legal_reference="KP Security Act 2014 — Submit Lease & CNICs to Local Police Station (24 hrs)",
            deadline_days=1,
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial PESCO & SNGPL Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in PESCO and SNGPL readings",
        ),
    ),
    "balochistan": (
        ComplianceStepTemplate(
            step_key="stamp_paper",
            title="Execute Lease on Balochistan Stamp Paper",
            legal_reference="Stamp Act 1899 — Balochistan Stamp Paper Execution",
        ),
        ComplianceStepTemplate(
            step_key="witness_signatures",
            title="Obtain 2 Adult Witness Signatures with CNICs",
            legal_reference="Balochistan Urban Rent Restriction Ordinance 1959 — 2 Adult Witnesses",
        ),
        ComplianceStepTemplate(
            step_key="police_intimation",
            title="Submit Local Police Station Tenant Intimation",
            legal_reference="Local Police Station Tenant Intimation with Tenant & Witness CNIC copies",
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial QESCO & SSGC Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in QESCO and SSGC readings",
        ),
    ),
    "cantonment": (
        ComplianceStepTemplate(
            step_key="stamp_paper",
            title="Execute Lease on Stamp Paper (Cantonment Jurisdiction)",
            legal_reference="Stamp Paper under Cantonments Rent Restriction Act, 1963",
        ),
        ComplianceStepTemplate(
            step_key="witness_signatures",
            title="Obtain 2 Adult Witness Signatures with CNICs",
            legal_reference="Cantonments Rent Restriction Act, 1963 — 2 Adult Witnesses with CNICs",
        ),
        ComplianceStepTemplate(
            step_key="cantt_board_intimation",
            title="File Lease Record with Cantonment Board / Rent Controller",
            legal_reference="Cantonments Rent Restriction Act, 1963 — Cantonment Board Record Filing",
        ),
        ComplianceStepTemplate(
            step_key="police_verification",
            title="Complete Local Cantt Police Station Verification",
            legal_reference="Local Cantt Police Station Tenant Verification & CNIC Submission",
        ),
        ComplianceStepTemplate(
            step_key="move_in_meters",
            title="Record Initial Utility Meter Readings",
            legal_reference="Utility Handover Protocol — Document move-in electricity and gas readings",
        ),
    ),
}

SUB_REGISTRAR_STEP = ComplianceStepTemplate(
    step_key="sub_registrar_registration",
    title="Register 12+ Month Lease with Sub-Registrar",
    legal_reference=(
        "Registration Act, 1908 Sec. 17 — Compulsory Sub-Registrar registration "
        "for leases of 12 months or longer (terms under 12 months are exempt)"
    ),
    deadline_days=30,
    is_mandatory=True,
)

GOVT_HIRING_AGPR_STEP = ComplianceStepTemplate(
    step_key="govt_hiring_agpr_submission",
    title="Submit Govt Hiring Assessment & AGPR/Treasury Direct-Credit Form",
    legal_reference=(
        "Estate Office / AGPR Hiring Rules — Attach BPS Entitlement Certificate, "
        "Hiring Assessment & Landlord Bank IBAN for Direct Treasury Rent Payout"
    ),
    deadline_days=15,
    is_mandatory=True,
)

# Canonical execution order across all 6 Pakistani jurisdictions so Postgres MVCC
# updates never scramble the displayed compliance checklist sequence.
STEP_EXECUTION_ORDER: dict[str, int] = {
    "estamp_challan_32a": 0,
    "stamp_paper": 0,
    "estamp_kp": 0,
    "witness_signatures": 1,
    "two_cnic_references": 1,
    "rent_registrar_filing": 2,
    "srpo_attestation": 2,
    "ict_rent_controller": 2,
    "cantt_board_intimation": 2,
    "punjab_police_app": 3,
    "sindh_trust_portal": 3,
    "ict_police_verification": 3,
    "kp_police_24h": 3,
    "police_intimation": 3,
    "police_verification": 3,
    "move_in_meters": 4,
    "sub_registrar_registration": 5,
    "govt_hiring_agpr_submission": 6,
}


def build_compliance_steps(
    jurisdiction: str,
    duration_months: int,
    *,
    is_govt_hiring: bool = False,
) -> list[ComplianceStepTemplate]:
    """Return ordered statutory compliance steps for a jurisdiction and lease term.

    All provincial and cantonment registration rules apply even to short-term
    (< 11-month) leases. Terms >= 12 months automatically append the federal
    Registration Act, 1908 Sec. 17 Sub-Registrar step. Government Hiring leases
    append the AGPR/Treasury direct-credit documentation step.
    """
    key = (jurisdiction or "").strip().lower()
    base = list(JURISDICTION_CHECKLIST_MAP.get(key, JURISDICTION_CHECKLIST_MAP["islamabad"]))
    if duration_months >= 12:
        base.append(SUB_REGISTRAR_STEP)
    if is_govt_hiring:
        base.append(GOVT_HIRING_AGPR_STEP)
    return base


def seed_compliance_checklist(
    sb: Client,
    *,
    lease_id: str,
    jurisdiction: str,
    duration_months: int,
    is_govt_hiring: bool = False,
) -> list[dict[str, Any]]:
    """Insert all statutory compliance checklist rows for a newly drafted lease."""
    templates = build_compliance_steps(
        jurisdiction,
        duration_months,
        is_govt_hiring=is_govt_hiring,
    )
    inserted_rows: list[dict[str, Any]] = []

    for tpl in templates:
        record = {
            "lease_id": lease_id,
            "step_key": tpl.step_key,
            "title": tpl.title,
            "legal_reference": tpl.legal_reference,
            "deadline_days": tpl.deadline_days,
            "is_mandatory": tpl.is_mandatory,
            "is_completed": False,
        }
        res = sb.table("compliance_checklists").insert(record).execute()
        if res.data:
            inserted_rows.append(res.data[0])
        else:
            inserted_rows.append(record)

    return inserted_rows


def _create_vault_signed_url(sb: Client, storage_path: str) -> str | None:
    """Create a 5-minute signed URL for viewing a private vault document."""
    try:
        res = sb.storage.from_(VAULT_BUCKET).create_signed_url(
            storage_path,
            SIGNED_URL_TTL_SECONDS,
        )
        if isinstance(res, dict):
            return res.get("signedURL") or res.get("signedUrl") or res.get("signed_url")
        return getattr(res, "signed_url", None) or getattr(res, "signedURL", None)
    except Exception:
        return None


def _compute_step_due_date(anchor_date: date | None, deadline_days: int | None) -> str | None:
    """Compute statutory due date relative to lease start or signature date."""
    if anchor_date is None or deadline_days is None:
        return None
    return (anchor_date + timedelta(days=int(deadline_days))).isoformat()


def _infer_proof_category(step_key: str) -> str:
    """Map a compliance checklist step key to the best-fitting `vault_doc_category`."""
    if "police" in step_key or "trust" in step_key:
        return "police_verification_receipt"
    if "meter" in step_key:
        return "utility_handover_photo"
    if "stamp" in step_key or "sub_registrar" in step_key or "registrar" in step_key or "attestation" in step_key:
        return "signed_estamp_lease"
    return "other"


def hydrate_compliance_steps(
    sb: Client,
    step_rows: list[dict[str, Any]],
    *,
    anchor_date: date | None = None,
    vault_docs_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[ComplianceStepOut]:
    """Attach computed due dates and linked proof document signed URLs to steps."""
    docs_map = dict(vault_docs_by_id or {})
    missing_doc_ids = sorted(
        {
            str(r["proof_document_id"])
            for r in step_rows
            if r.get("proof_document_id") and str(r["proof_document_id"]) not in docs_map
        }
    )
    if missing_doc_ids:
        fetched = (
            sb.table("vault_documents")
            .select("id,title,category,storage_path")
            .in_("id", missing_doc_ids)
            .execute()
        ).data or []
        for d in fetched:
            docs_map[str(d["id"])] = d

    ordered_rows = sorted(
        step_rows,
        key=lambda r: (
            STEP_EXECUTION_ORDER.get(str(r.get("step_key") or ""), 50),
            str(r.get("created_at") or ""),
            str(r.get("id") or ""),
        ),
    )

    hydrated: list[ComplianceStepOut] = []
    for row in ordered_rows:
        proof_summary: ComplianceProofSummary | None = None
        pid = row.get("proof_document_id")
        if pid and str(pid) in docs_map:
            doc = docs_map[str(pid)]
            proof_summary = ComplianceProofSummary(
                id=str(doc["id"]),
                title=str(doc["title"]),
                category=str(doc["category"]),
                signed_url=doc.get("signed_url")
                or _create_vault_signed_url(sb, str(doc["storage_path"])),
            )

        hydrated.append(
            ComplianceStepOut(
                id=str(row["id"]),
                lease_id=str(row["lease_id"]),
                step_key=str(row["step_key"]),
                title=str(row["title"]),
                legal_reference=row.get("legal_reference"),
                deadline_days=row.get("deadline_days"),
                due_date=_compute_step_due_date(anchor_date, row.get("deadline_days")),
                is_mandatory=bool(row.get("is_mandatory", True)),
                is_completed=bool(row.get("is_completed", False)),
                completed_by=str(row["completed_by"]) if row.get("completed_by") else None,
                completed_at=str(row["completed_at"]) if row.get("completed_at") else None,
                proof_document_id=str(pid) if pid else None,
                proof_document=proof_summary,
            )
        )
    return hydrated


def update_compliance_step(
    sb: Client,
    *,
    step_id: str,
    caller_id: str,
    is_completed: bool,
    proof_document_id: str | None = None,
    proof_file_bytes: bytes | None = None,
    proof_filename: str | None = None,
    proof_content_type: str | None = None,
) -> ComplianceStepOut:
    """Mark a compliance step complete/incomplete and optionally upload proof to Vault."""
    step_res = (
        sb.table("compliance_checklists").select("*").eq("id", step_id).limit(1).execute()
    )
    if not step_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Compliance checklist step not found.",
        )
    step = step_res.data[0]
    lease_id = str(step["lease_id"])

    lease_res = (
        sb.table("leases")
        .select("id,landlord_id,tenant_id,start_date,signed_at")
        .eq("id", lease_id)
        .limit(1)
        .execute()
    )
    if not lease_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lease not found.")
    lease = lease_res.data[0]

    if str(caller_id) not in (str(lease["landlord_id"]), str(lease["tenant_id"])):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the landlord or tenant on this lease can update compliance steps.",
        )

    linked_doc_id = proof_document_id or step.get("proof_document_id")

    # Optional inline proof upload saved directly into the private `vault` bucket
    if proof_file_bytes is not None:
        content_type, ext = validate_uploaded_file(
            proof_file_bytes,
            filename=proof_filename,
            allowed_mimes=PDF_AND_IMAGE_MIMES,
            max_bytes=MAX_PROOF_BYTES,
            label="Proof file",
        )
        storage_path = f"{lease_id}/compliance_{step['step_key']}_{uuid.uuid4().hex[:8]}{ext}"

        sb.storage.from_(VAULT_BUCKET).upload(
            path=storage_path,
            file=proof_file_bytes,
            file_options={"content-type": content_type, "upsert": "true"},
        )

        vault_record = {
            "lease_id": lease_id,
            "uploaded_by": caller_id,
            "category": _infer_proof_category(str(step["step_key"])),
            "title": f"Proof: {step['title']}",
            "storage_path": storage_path,
            "metadata": {
                "step_id": step_id,
                "step_key": step["step_key"],
                "original_filename": proof_filename or f"proof{ext}",
            },
        }
        v_ins = sb.table("vault_documents").insert(vault_record).execute()
        if v_ins.data:
            linked_doc_id = str(v_ins.data[0]["id"])
    elif proof_document_id:
        # Ensure referenced proof document belongs to this same lease
        existing_doc = (
            sb.table("vault_documents")
            .select("id,lease_id")
            .eq("id", proof_document_id)
            .limit(1)
            .execute()
        ).data
        if not existing_doc or str(existing_doc[0]["lease_id"]) != lease_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Proof document does not belong to this lease.",
            )

    now_iso = datetime.now(timezone.utc).isoformat()
    update_fields: dict[str, Any] = {
        "is_completed": is_completed,
        "completed_by": caller_id if is_completed else None,
        "completed_at": now_iso if is_completed else None,
        "proof_document_id": linked_doc_id,
    }
    updated = (
        sb.table("compliance_checklists")
        .update(update_fields)
        .eq("id", step_id)
        .execute()
    )
    row = (updated.data or [{**step, **update_fields}])[0]

    anchor = _parse_date_safe(lease.get("start_date"))
    return hydrate_compliance_steps(sb, [row], anchor_date=anchor)[0]


def _parse_date_safe(raw: Any) -> date | None:
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, str) and raw:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None
