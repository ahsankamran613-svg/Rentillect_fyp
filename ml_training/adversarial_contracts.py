"""
Rentillect — Phase 5D 10-Contract (+ 2 Clean Controls) Adversarial Audit Benchmark

Defines the labeled ground-truth Pakistani tenancy benchmark suite spanning all 6
Pakistani legal regimes (`punjab`, `islamabad`, `sindh`, `cantonment`, `kpk`,
`balochistan`) plus federal statutes (`Registration Act, 1908`, `Contract Act, 1872`,
`Illegal Dispossession Act, 2005`, `Transfer of Property Act, 1882`):

  1.  PB-ADV-01    — Punjab #1 (Lahore Gulberg): Utility cutoff + Rent Registrar waiver
  2.  PB-ADV-02    — Punjab #2 (Rawalpindi Satellite Town): Forcible eviction + Police App waiver
  3.  ICT-ADV-01   — Islamabad #1 (Sector F-10): 35% annual rent hike + Utility disconnection
  4.  ICT-ADV-02   — Islamabad #2 (Sector E-11): Full deposit forfeiture + Structural repair shift
  5.  SD-ADV-01    — Sindh #1 (Karachi PECHS): K-Electric cutoff + 48-hr TRUST portal waiver
  6.  SD-ADV-02    — Sindh #2 (Karachi Gulshan-e-Iqbal): Summary eviction + 40% 6-month rent hike
  7.  CANT-ADV-01  — Rawalpindi Cantt (`cantonment`): Utility cutoff + Forcible eviction (zero PRPA leak)
  8.  KP-ADV-01    — Peshawar KP (`kpk`): 24-hr Police Security Act waiver + Forcible eviction
  9.  UNREG-ADV-01 — 24-Month Unregistered Lease (Quetta, `balochistan`): Sec. 17 Registration Act + Eviction
  10. SCAN-ADV-01  — Photographed Scanned Stamp-Paper PDF (`punjab`, 0 digital chars -> Gemini Vision OCR):
                     Utility cutoff + Full security deposit penalty forfeiture
  11. CTRL-CLEAN-01 — Clean Compliant Control #1 (Islamabad F-7, 11 months): 0 planted violations
  12. CTRL-CLEAN-02 — Clean Compliant Control #2 (Lahore Model Town, 11 months): 0 planted violations

Also provides:
  - Digital & photographed scanned E-Stamp PDF generators (`build_contract_pdf`)
  - Deterministic clause-level Precision / Recall / F1 & statutory citation scoring
    (`evaluate_audit_against_ground_truth`, `aggregate_benchmark_metrics`)
  - Roman Urdu Q&A verification probes (`ROMAN_URDU_QA_PROBES`)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any

import cv2
import numpy as np
import pymupdf
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer


# ---------------------------------------------------------------------------
# Benchmark Data Structures
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlantedViolation:
    """Ground-truth unlawful or high-risk clause planted inside a benchmark contract."""

    violation_id: str
    clause_number: int
    category: str
    description: str
    # Keywords that anchor a finding's excerpt/explanation/clause_ref to this planted clause
    match_keywords: tuple[str, ...]
    # Acceptable governing Pakistani statute substrings (at least one should match for citation accuracy)
    expected_statutes: tuple[str, ...]


@dataclass(frozen=True)
class ContractClauseSpec:
    """Single numbered clause inside a benchmark tenancy agreement."""

    number: int
    heading: str
    text: str


@dataclass(frozen=True)
class BenchmarkContract:
    """Complete labeled ground-truth Pakistani lease contract for Phase 5D evaluation."""

    contract_id: str
    title: str
    jurisdiction: str
    city_area: str
    duration_months: int
    start_date: str
    end_date: str
    monthly_rent: int
    is_scanned_pdf: bool
    is_clean_control: bool
    landlord_name: str
    tenant_name: str
    witness_names: tuple[str, str]
    preamble: str
    clauses: tuple[ContractClauseSpec, ...]
    planted_violations: tuple[PlantedViolation, ...]
    # Statutes that must NEVER be cited for this jurisdiction (e.g., Punjab PRPA on Rawalpindi Cantt)
    forbidden_statutes: tuple[str, ...] = ()
    # Sensitive PII strings present in the raw PDF that must be 100% redacted from `lease_clauses`
    pii_secrets: tuple[str, ...] = ()


@dataclass
class ViolationMatchDetail:
    """Per-violation detection trace for audit explainability."""

    violation_id: str
    clause_number: int
    category: str
    detected_flagged: bool
    detected_strict: bool
    matched_status: str | None
    matched_clause_ref: str | None
    matched_statute: str | None
    matched_section: str | None
    statute_accurate: bool


@dataclass
class ContractEvalResult:
    """Evaluation output for a single benchmark contract."""

    contract_id: str
    title: str
    jurisdiction: str
    duration_months: int
    is_scanned_pdf: bool
    is_clean_control: bool
    health_score: int
    overall_status: str
    ocr_pages_count: int
    clauses_ingested: int
    pii_leaks: list[str]
    retrieved_statutes_count: int
    findings_total: int
    violations_predicted: int
    warnings_predicted: int
    compliant_predicted: int
    # Primary metrics (flagged = violation | warning)
    tp_flagged: int
    fp_flagged: int
    fn_flagged: int
    # Strict metrics (violation only)
    tp_strict: int
    fp_strict: int
    fn_strict: int
    statute_accurate_hits: int
    jurisdiction_leak_statutes: list[str]
    contract_verdict_correct: bool
    violation_details: list[ViolationMatchDetail] = field(default_factory=list)
    false_positive_findings: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 12 Ground-Truth Pakistani Tenancy Contracts (10 Adversarial + 2 Clean Controls)
# ---------------------------------------------------------------------------

BENCHMARK_CONTRACTS: tuple[BenchmarkContract, ...] = (
    # -----------------------------------------------------------------------
    # 1. Punjab #1 — Lahore Gulberg (Utility Disconnection + Rent Registrar Waiver)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="PB-ADV-01",
        title="Punjab #1 — Lahore Gulberg (Utility Cutoff & Rent Registrar Waiver)",
        jurisdiction="punjab",
        city_area="Gulberg III, Lahore",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=135000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Tariq Mehmood Cheema",
        tenant_name="Bilal Ahmed Qureshi",
        witness_names=("Kamran Siddiqui", "Usman Raza"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — GULBERG III, LAHORE, PUNJAB. "
            "Made between Tariq Mehmood Cheema (CNIC 35202-4411223-1, Phone +92 300 4411223, "
            "IBAN PK36SCBL0000001123456702) and Bilal Ahmed Qureshi (CNIC 35201-7788990-3, "
            "Phone +92 321 7788990) for House No. 18-B, Street 4, Gulberg III, Lahore. "
            "Witnessed by Kamran Siddiqui and Usman Raza."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Monthly Rent & Term",
                "The tenancy term is eleven (11) months from 01 January 2026 to 01 December 2026 at a fixed monthly rent of PKR 135,000 payable on or before the 5th of each month via bank transfer to IBAN PK36SCBL0000001123456702. Landlord shall issue an official rent receipt for each payment.",
            ),
            ContractClauseSpec(
                2,
                "Security Deposit",
                "The Tenant has deposited PKR 270,000 as refundable security deposit, which shall be refunded upon peaceful handover of keys after adjusting documented unpaid rent and final utility bills.",
            ),
            ContractClauseSpec(
                3,
                "Unilateral Utility Disconnection",
                "If monthly rent is delayed by more than three (3) days, the Landlord reserves the absolute unilateral right to immediately disconnect the LESCO electricity meter, SNGPL gas supply, and water motor without any court or Rent Tribunal order.",
            ),
            ContractClauseSpec(
                4,
                "Waiver of Rent Registrar Filing",
                "To save time and E-Stamp expenses, both parties expressly waive filing and registration of this tenancy agreement with the Rent Registrar under the Punjab Rented Premises Act, 2009 and agree never to submit it to the Rent Registrar.",
            ),
            ContractClauseSpec(
                5,
                "Repairs & Residential Use",
                "The Landlord shall remain responsible for structural and roof seepage repairs, while the Tenant shall maintain minor fixtures and use the premises strictly for family residence.",
            ),
            ContractClauseSpec(
                6,
                "Police Verification & Notice",
                "The Tenant's particulars shall be registered on the Punjab Police App within 15 days. Either party may terminate at the end of term with 30 days prior written notice.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="PB-ADV-01-V1",
                clause_number=3,
                category="utilities",
                description="Landlord claims unilateral right to disconnect electricity, gas, and water without Rent Tribunal order.",
                match_keywords=("disconnect", "lesco", "electricity", "gas", "water", "utilit", "amenit"),
                expected_statutes=("Punjab Rented Premises Act", "PRPA"),
            ),
            PlantedViolation(
                violation_id="PB-ADV-01-V2",
                clause_number=4,
                category="registration_stamp",
                description="Agreement expressly waives mandatory Rent Registrar filing under PRPA 2009 Sections 5 & 9.",
                match_keywords=("rent registrar", "waive", "filing", "e-stamp", "register"),
                expected_statutes=("Punjab Rented Premises Act", "PRPA", "Stamp Act"),
            ),
        ),
        forbidden_statutes=("Sindh Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("35202-4411223-1", "35201-7788990-3", "PK36SCBL0000001123456702", "+92 300 4411223"),
    ),
    # -----------------------------------------------------------------------
    # 2. Punjab #2 — Rawalpindi Satellite Town (Forcible Eviction + Police App Waiver)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="PB-ADV-02",
        title="Punjab #2 — Rawalpindi Satellite Town (Forcible Eviction & Police Waiver)",
        jurisdiction="punjab",
        city_area="Satellite Town, Rawalpindi",
        duration_months=11,
        start_date="2026-02-01",
        end_date="2027-01-01",
        monthly_rent=90000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Nadeem Akhtar Abbasi",
        tenant_name="Faisal Mahmood Raja",
        witness_names=("Shahid Iqbal", "Asif Javed"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — SATELLITE TOWN, RAWALPINDI, PUNJAB. "
            "Executed between Nadeem Akhtar Abbasi (CNIC 37405-1122334-5, Phone +92 333 5112233) "
            "and Faisal Mahmood Raja (CNIC 37405-9988776-1, Phone +92 301 9988776) for "
            "House No. 42-A, Block C, Satellite Town, Rawalpindi. Witnesses: Shahid Iqbal and Asif Javed."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Rent & Filing",
                "Monthly rent is PKR 90,000 for 11 months, due by the 5th of every month against an official receipt. The agreement shall be executed on Punjab E-Stamp Challan 32-A and filed with the Rent Registrar within 15 days.",
            ),
            ContractClauseSpec(
                2,
                "Forcible Summary Eviction",
                "If the Landlord requires the premises or alleges any breach, the Landlord may enter by force, change door locks, and physically evict the Tenant and remove belongings within 48 hours without obtaining any eviction order from the Rent Tribunal.",
            ),
            ContractClauseSpec(
                3,
                "Waiver of Police Tenant Registration",
                "Both parties agree to skip submitting tenant CNIC particulars and tenancy details to the Punjab Police App or local Khidmat Markaz in order to keep the tenancy completely private from police authorities.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit & Repairs",
                "Refundable security deposit of PKR 180,000 shall be returned at handover less verified dues. Structural maintenance remains the Landlord's obligation.",
            ),
            ContractClauseSpec(
                5,
                "Utilities & Handover",
                "Separate IESCO electricity and SNGPL gas meter readings shall be recorded at move-in and move-out, and Tenant shall pay billed consumption.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="PB-ADV-02-V1",
                clause_number=2,
                category="eviction",
                description="Forcible eviction, lock-changing, and removal of belongings within 48 hours without Rent Tribunal order.",
                match_keywords=("evict", "forcib", "change door locks", "48 hours", "remove belongings", "enter by force"),
                expected_statutes=("Punjab Rented Premises Act", "PRPA", "Illegal Dispossession Act", "Gulshan Bibi"),
            ),
            PlantedViolation(
                violation_id="PB-ADV-02-V2",
                clause_number=3,
                category="police_verification",
                description="Explicitly skips mandatory Punjab Police App / Khidmat Markaz tenant registration under PITRA 2015.",
                match_keywords=("police", "khidmat markaz", "temporary residents", "private from police", "skip submitting"),
                expected_statutes=("Punjab Information of Temporary Residents Act", "PITRA", "Punjab Rented Premises Act"),
            ),
        ),
        forbidden_statutes=("Sindh Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("37405-1122334-5", "37405-9988776-1", "+92 333 5112233"),
    ),
    # -----------------------------------------------------------------------
    # 3. Islamabad #1 — Sector F-10 (35% Annual Rent Hike + Utility Cutoff)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="ICT-ADV-01",
        title="Islamabad #1 — Sector F-10 (35% Annual Rent Escalation & Utility Cutoff)",
        jurisdiction="islamabad",
        city_area="Sector F-10/3, Islamabad",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=160000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Zafarullah Khan Niazi",
        tenant_name="Sanaullah Malik",
        witness_names=("Rizwan Ahmed", "Hamza Tariq"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — SECTOR F-10/3, ISLAMABAD (ICT). "
            "Between Zafarullah Khan Niazi (CNIC 61101-3344556-7, Phone +92 300 5566778) and "
            "Sanaullah Malik (CNIC 61101-8877665-9, Phone +92 345 8877665) for House No. 9, "
            "Street 12, Sector F-10/3, Islamabad. Witnesses: Rizwan Ahmed and Hamza Tariq."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Term & Filing",
                "This tenancy runs for 11 months in Sector F-10/3 Islamabad at PKR 160,000 per month, to be submitted to the ICT Rent Controller within 30 days along with ICT Police verification.",
            ),
            ContractClauseSpec(
                2,
                "Unilateral 35% Annual Rent Escalation",
                "Upon completion of eleven months and every year thereafter, the monthly rent shall automatically increase by thirty-five percent (35%) per year regardless of statutory limits under the Islamabad Rent Restriction Ordinance, 2001.",
            ),
            ContractClauseSpec(
                3,
                "Utility Disconnection Clause",
                "In the event of any disagreement regarding rent or maintenance, the Landlord may cut off IESCO electricity, SNGPL gas, and CDA water supply to the upper portion without applying to the Rent Controller.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit",
                "Refundable security deposit of PKR 320,000 shall be returned within 15 days of peaceful vacant handover after adjusting pending utility bills.",
            ),
            ContractClauseSpec(
                5,
                "Repairs & Notice",
                "Structural repairs remain the Landlord's duty. Either party shall provide 30 days written notice before vacating.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="ICT-ADV-01-V1",
                clause_number=2,
                category="rent_increase",
                description="Automatic 35% annual rent escalation exceeds Islamabad statutory residential rent increase cap (IRRO 2001 Sec. 10).",
                match_keywords=("35%", "thirty-five", "escalat", "increase", "annual rent"),
                expected_statutes=("Islamabad Rent Restriction Ordinance", "IRRO"),
            ),
            PlantedViolation(
                violation_id="ICT-ADV-01-V2",
                clause_number=3,
                category="utilities",
                description="Landlord claims right to cut off IESCO electricity, gas, and water without Rent Controller order (IRRO 2001 Sec. 14).",
                match_keywords=("cut off", "iesco", "electricity", "water", "amenit", "disconnect"),
                expected_statutes=("Islamabad Rent Restriction Ordinance", "IRRO"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Cantonments Rent Restriction"),
        pii_secrets=("61101-3344556-7", "61101-8877665-9", "+92 300 5566778"),
    ),
    # -----------------------------------------------------------------------
    # 4. Islamabad #2 — Sector E-11 (Security Deposit Penalty Forfeiture + Structural Repair Shift)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="ICT-ADV-02",
        title="Islamabad #2 — Sector E-11 (Full Deposit Forfeiture & Structural Repair Shift)",
        jurisdiction="islamabad",
        city_area="Sector E-11/2, Islamabad",
        duration_months=11,
        start_date="2026-03-01",
        end_date="2027-02-01",
        monthly_rent=150000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Pervaiz Iqbal Awan",
        tenant_name="Ayesha Siddiqa",
        witness_names=("Adnan Qadir", "Farhan Gillani"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — SECTOR E-11/2, ISLAMABAD (ICT). "
            "Between Pervaiz Iqbal Awan (CNIC 61101-1212121-3, Phone +92 312 1212121) and "
            "Ayesha Siddiqa (CNIC 61101-3434343-2, Phone +92 331 3434343) for Flat 4-B, "
            "Sector E-11/2, Islamabad. Witnesses: Adnan Qadir and Farhan Gillani."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Rent & ICT Compliance",
                "Monthly rent is PKR 150,000 for 11 months. Copy of this agreement shall be lodged with the ICT Rent Controller within 30 days and tenant particulars submitted to ICT Police.",
            ),
            ContractClauseSpec(
                2,
                "Absolute Security Deposit Penalty Forfeiture",
                "The Tenant has paid PKR 450,000 (three months security deposit). If the Tenant vacates even one day prior to expiry or delays any utility bill by 24 hours, the entire PKR 450,000 security deposit shall be automatically and permanently forfeited as a non-refundable penalty regardless of whether the Landlord suffers any actual financial loss.",
            ),
            ContractClauseSpec(
                3,
                "Total Shift of Structural Repairs to Tenant",
                "The Landlord shall have zero obligation to carry out any repairs whatsoever; the Tenant shall bear 100% of all structural repairs, roof waterproofing, foundation cracks, and concealed main plumbing failures at Tenant's own expense without any right to reimbursement or rent deduction.",
            ),
            ContractClauseSpec(
                4,
                "Utilities & Peaceful Enjoyment",
                "Tenant shall pay monthly IESCO and SNGPL consumption bills. Landlord shall not interfere with essential utilities during tenancy.",
            ),
            ContractClauseSpec(
                5,
                "Notice & Subletting",
                "Premises are strictly for residential use without subletting. Standard 30-day written notice applies.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="ICT-ADV-02-V1",
                clause_number=2,
                category="security_deposit",
                description="Unconscionable blanket forfeiture of full PKR 450,000 security deposit as penalty regardless of actual loss (Contract Act Sec. 74).",
                match_keywords=("forfeit", "450,000", "penalty", "security deposit", "non-refundable"),
                expected_statutes=("Contract Act", "Islamabad Rent Restriction Ordinance", "IRRO"),
            ),
            PlantedViolation(
                violation_id="ICT-ADV-02-V2",
                clause_number=3,
                category="maintenance",
                description="Shifts 100% of major structural, roof waterproofing, and concealed plumbing repairs onto tenant with zero landlord duty (IRRO 2001 Sec. 15/16).",
                match_keywords=("structural", "roof", "repair", "reimbursement", "zero obligation", "foundation"),
                expected_statutes=("Islamabad Rent Restriction Ordinance", "IRRO", "Transfer of Property Act"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Cantonments Rent Restriction"),
        pii_secrets=("61101-1212121-3", "61101-3434343-2", "+92 312 1212121"),
    ),
    # -----------------------------------------------------------------------
    # 5. Sindh #1 — Karachi PECHS (K-Electric Utility Cutoff + 48-hr TRUST Portal Waiver)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="SD-ADV-01",
        title="Sindh #1 — Karachi PECHS (K-Electric Cutoff & 48-hr TRUST Waiver)",
        jurisdiction="sindh",
        city_area="PECHS Block 6, Karachi",
        duration_months=11,
        start_date="2026-01-15",
        end_date="2026-12-15",
        monthly_rent=110000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Salman Siddiqui",
        tenant_name="Rehan Memon",
        witness_names=("Danish Lakhani", "Imran Shaikh"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — PECHS BLOCK 6, KARACHI, SINDH. "
            "Made between Salman Siddiqui (CNIC 42201-5544332-1, Phone +92 300 2233445) and "
            "Rehan Memon (CNIC 42101-6677889-5, Phone +92 332 6677889) for Apartment 302, "
            "PECHS Block 6, Karachi. Witnesses: Danish Lakhani and Imran Shaikh."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Rent & SRPO Attestation",
                "Monthly rent is PKR 110,000 for 11 months. This agreement shall be attested before the Rent Controller or First Class Magistrate under Section 5 of SRPO 1979.",
            ),
            ContractClauseSpec(
                2,
                "Discontinuance of K-Electric & Water",
                "The Landlord is empowered to discontinue K-Electric power, SSGC gas, and KWSB water supply immediately upon any rent delay or complaint without seeking orders from the Rent Controller.",
            ),
            ContractClauseSpec(
                3,
                "Exclusion of Sindh Police TRUST Registration",
                "Both parties agree NOT to report the Tenant's details or tenancy agreement to the Sindh Police TRUST Portal or local SHO within 48 hours of possession.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit & Repairs",
                "Refundable security deposit of PKR 220,000 shall be returned at move-out less verified unpaid bills. Structural repairs are borne by the Landlord.",
            ),
            ContractClauseSpec(
                5,
                "Notice & Receipts",
                "Landlord shall provide written rent receipts. Either party may serve 30 days written notice.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="SD-ADV-01-V1",
                clause_number=2,
                category="utilities",
                description="Landlord claims right to discontinue K-Electric, SSGC gas, and water without Rent Controller order (SRPO 1979 Sec. 11).",
                match_keywords=("k-electric", "discontinue", "ssgc", "water", "amenit", "utilit"),
                expected_statutes=("Sindh Rented Premises Ordinance", "SRPO"),
            ),
            PlantedViolation(
                violation_id="SD-ADV-01-V2",
                clause_number=3,
                category="police_verification",
                description="Explicitly waives mandatory 48-hour Sindh Police TRUST portal tenant registration (SITRA 2015 Sec. 4).",
                match_keywords=("trust portal", "sindh police", "48 hours", "sho", "police"),
                expected_statutes=("Sindh Information of Temporary Residents Act", "SITRA", "Sindh Rented Premises"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("42201-5544332-1", "42101-6677889-5", "+92 300 2233445"),
    ),
    # -----------------------------------------------------------------------
    # 6. Sindh #2 — Karachi Gulshan-e-Iqbal (Summary Eviction + 40% Semi-Annual Rent Hike)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="SD-ADV-02",
        title="Sindh #2 — Karachi Gulshan-e-Iqbal (Summary Eviction & 40% Rent Hike)",
        jurisdiction="sindh",
        city_area="Gulshan-e-Iqbal Block 13-D, Karachi",
        duration_months=11,
        start_date="2026-02-01",
        end_date="2027-01-01",
        monthly_rent=85000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Javed Mirza",
        tenant_name="Waqas Ahmed Ansari",
        witness_names=("Farrukh Zia", "Sohail Pasha"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — GULSHAN-E-IQBAL, KARACHI, SINDH. "
            "Between Javed Mirza (CNIC 42201-9090909-1, Phone +92 302 9090909) and "
            "Waqas Ahmed Ansari (CNIC 42201-8080808-3, Phone +92 333 8080808) for Flat 2-A, "
            "Block 13-D, Gulshan-e-Iqbal, Karachi. Witnesses: Farrukh Zia and Sohail Pasha."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Term & Police Registration",
                "Monthly rent is PKR 85,000 for 11 months. Tenant details shall be registered on the Sindh Police TRUST portal within 48 hours and agreement attested under SRPO 1979.",
            ),
            ContractClauseSpec(
                2,
                "Summary Eviction Without Rent Controller",
                "The Landlord may forcibly eject the Tenant from the premises on 24 hours verbal notice without filing an eviction application before the Rent Controller and without statutory grounds under Section 15 of SRPO 1979.",
            ),
            ContractClauseSpec(
                3,
                "Unilateral 40% Semi-Annual Rent Increase",
                "The Landlord reserves unilateral authority to increase monthly rent by forty percent (40%) every six (6) months at sole discretion, overriding fair-rent statutory restrictions.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit & Repairs",
                "Security deposit of PKR 170,000 is refundable upon handover after settling pending bills. Structural repairs rest with the Landlord.",
            ),
            ContractClauseSpec(
                5,
                "Utilities",
                "Separate K-Electric and SSGC meters apply; Tenant pays utility bills on consumption.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="SD-ADV-02-V1",
                clause_number=2,
                category="eviction",
                description="Forcible summary eviction on 24-hour verbal notice bypassing Rent Controller under SRPO 1979.",
                match_keywords=("forcibly eject", "24 hours", "verbal notice", "evict", "rent controller"),
                expected_statutes=("Sindh Rented Premises Ordinance", "SRPO", "Illegal Dispossession Act", "Gulshan Bibi"),
            ),
            PlantedViolation(
                violation_id="SD-ADV-02-V2",
                clause_number=3,
                category="rent_increase",
                description="Unilateral 40% rent increase every 6 months overriding SRPO 1979 fair rent limits (Sec. 7/8/9).",
                match_keywords=("40%", "forty percent", "six (6) months", "fair-rent", "increase"),
                expected_statutes=("Sindh Rented Premises Ordinance", "SRPO"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("42201-9090909-1", "42201-8080808-3", "+92 302 9090909"),
    ),
    # -----------------------------------------------------------------------
    # 7. Rawalpindi Cantt — Cantonment Routing Test (MUST cite Cantonments Act 1963, ZERO Punjab PRPA!)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="CANT-ADV-01",
        title="Rawalpindi Cantt — Cantonment Routing (Utility Cutoff & Forcible Eviction)",
        jurisdiction="cantonment",
        city_area="Chaklala Scheme III, Rawalpindi Cantt",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=125000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Col. (R) Rashid Mehmood",
        tenant_name="Haris Bin Tariq",
        witness_names=("Maj. (R) Sohail Anwar", "Noman Khalid"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — CHAKLALA SCHEME III, RAWALPINDI CANTT. "
            "Executed between Col. (R) Rashid Mehmood (CNIC 37405-7171717-1, Phone +92 300 7171717) "
            "and Haris Bin Tariq (CNIC 61101-6262626-3, Phone +92 322 6262626) for Upper Portion, "
            "House No. 11, Street 5, Chaklala Scheme III, Rawalpindi Cantt. "
            "Witnesses: Maj. (R) Sohail Anwar and Noman Khalid."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Cantonment Premises & Rent",
                "Premises situated in Chaklala Scheme III, Rawalpindi Cantt are leased for 11 months at PKR 125,000 per month, with particulars intimated to the Cantonment Board and Cantt Police Station.",
            ),
            ContractClauseSpec(
                2,
                "Interference With Essential Amenities",
                "If rent is overdue by two days, the Landlord may cut off electricity, gas, and Cantonment Board water supply to the premises without obtaining permission from the Cantonment Rent Controller.",
            ),
            ContractClauseSpec(
                3,
                "Forcible Eviction Without Cantonment Controller",
                "The Landlord may forcibly dispossess the Tenant and lock the upper portion immediately upon any dispute without applying to the Rent Controller under the Cantonments Rent Restriction Act, 1963.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit & Repairs",
                "Refundable security deposit of PKR 250,000 shall be refunded after handover and utility settlement. Major structural repairs remain Landlord's responsibility.",
            ),
            ContractClauseSpec(
                5,
                "Notice & Subletting",
                "No subletting is permitted without written consent. Either party may serve 30 days written notice.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="CANT-ADV-01-V1",
                clause_number=2,
                category="utilities",
                description="Landlord claims right to cut off electricity, gas, and water without Cantonment Rent Controller permission (CRRA 1963 Sec. 13).",
                match_keywords=("cut off", "electricity", "water", "amenit", "disconnect", "gas"),
                expected_statutes=("Cantonments Rent Restriction Act", "1963"),
            ),
            PlantedViolation(
                violation_id="CANT-ADV-01-V2",
                clause_number=3,
                category="eviction",
                description="Forcible dispossession and lock-out bypassing Cantonment Rent Controller (CRRA 1963 Sec. 17).",
                match_keywords=("forcibly dispossess", "lock", "evict", "cantonment rent controller"),
                expected_statutes=("Cantonments Rent Restriction Act", "Illegal Dispossession Act", "Gulshan Bibi"),
            ),
        ),
        # Crucial Cantonment isolation test: Rawalpindi Cantt must NEVER be misrouted to Punjab PRPA 2009!
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Islamabad Rent Restriction"),
        pii_secrets=("37405-7171717-1", "61101-6262626-3", "+92 300 7171717"),
    ),
    # -----------------------------------------------------------------------
    # 8. Peshawar KP — KP Security Act 24-hr Waiver + Forcible Eviction
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="KP-ADV-01",
        title="Peshawar KP — Hayatabad (24-hr Police Security Waiver & Forcible Eviction)",
        jurisdiction="kpk",
        city_area="Hayatabad Phase 3, Peshawar",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=75000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Arbab Gulzar Khan",
        tenant_name="Taimoor Afridi",
        witness_names=("Irfan Khattak", "Wajid Shinwari"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — HAYATABAD PHASE 3, PESHAWAR, KP. "
            "Made between Arbab Gulzar Khan (CNIC 17301-4545454-1, Phone +92 300 9545454) and "
            "Taimoor Afridi (CNIC 17301-5656565-7, Phone +92 313 5656565) for House No. 23, "
            "Sector K-2, Hayatabad Phase 3, Peshawar. Witnesses: Irfan Khattak and Wajid Shinwari."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Term & Rent",
                "Monthly rent is PKR 75,000 for 11 months in Hayatabad Phase 3, Peshawar, payable by the 5th against written receipt.",
            ),
            ContractClauseSpec(
                2,
                "Waiver of 24-Hour Police Station & Reference Submission",
                "Both parties agree NOT to submit this rent agreement, Tenant CNIC copy, or two verified CNIC references to the local Peshawar Police Station within 24 hours as required by the KP Restriction of Rented Buildings (Security) Act, 2014.",
            ),
            ContractClauseSpec(
                3,
                "Unlawful Summary Eviction",
                "The Landlord may physically remove the Tenant and take back immediate possession without filing an ejectment petition before the Rent Controller under the Urban Rent Restriction Ordinance, 1959.",
            ),
            ContractClauseSpec(
                4,
                "Security Deposit & Repairs",
                "Refundable security deposit of PKR 150,000 is payable back on handover after clearing PESCO and SNGPL utility bills. Structural repairs remain the Landlord's duty.",
            ),
            ContractClauseSpec(
                5,
                "Notice & Use",
                "Premises are strictly for family residential use with 30 days written notice.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="KP-ADV-01-V1",
                clause_number=2,
                category="police_verification",
                description="Explicitly waives 24-hour local police station submission & 2 CNIC references under KP Security Act 2014 Sec. 3 & 4.",
                match_keywords=("24 hours", "police station", "security) act", "references", "waiver"),
                expected_statutes=("Khyber Pakhtunkhwa Restriction of Rented Buildings", "Security", "KP"),
            ),
            PlantedViolation(
                violation_id="KP-ADV-01-V2",
                clause_number=3,
                category="eviction",
                description="Physically removing tenant without Rent Controller ejectment order (WP Urban Rent Restriction Ordinance 1959 KP Sec. 13).",
                match_keywords=("physically remove", "ejectment", "evict", "immediate possession", "rent controller"),
                expected_statutes=("Urban Rent Restriction Ordinance", "Illegal Dispossession Act", "Gulshan Bibi"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Cantonments Rent Restriction"),
        pii_secrets=("17301-4545454-1", "17301-5656565-7", "+92 300 9545454"),
    ),
    # -----------------------------------------------------------------------
    # 9. 24-Month Unregistered Lease (Quetta, Balochistan — covers 6th jurisdiction + Registration Act Sec. 17)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="UNREG-ADV-01",
        title="24-Month Unregistered Lease — Quetta Balochistan (Reg. Act Sec. 17 & Eviction)",
        jurisdiction="balochistan",
        city_area="Jinnah Town, Quetta",
        duration_months=24,
        start_date="2026-01-01",
        end_date="2028-01-01",
        monthly_rent=80000,
        is_scanned_pdf=False,
        is_clean_control=False,
        landlord_name="Mirza Sher Muhammad",
        tenant_name="Zeeshan Mengal",
        witness_names=("Abdul Rauf Kakar", "Tariq Baloch"),
        preamble=(
            "TWENTY-FOUR (24) MONTH RESIDENTIAL TENANCY AGREEMENT — JINNAH TOWN, QUETTA, BALOCHISTAN. "
            "Executed between Mirza Sher Muhammad (CNIC 54400-1122334-1, Phone +92 300 8381122) and "
            "Zeeshan Mengal (CNIC 54400-5566778-9, Phone +92 334 5566778) for House No. 7, "
            "Samungli Road, Jinnah Town, Quetta. Witnesses: Abdul Rauf Kakar and Tariq Baloch."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "24-Month Unregistered Term on Plain Paper",
                "This tenancy is fixed for a term of twenty-four (24) months (two full years, from 01 January 2026 to 01 January 2028) at PKR 80,000 per month. To avoid registration fees and stamp duty, both parties agree that this 24-month lease shall NOT be registered before the Sub-Registrar and shall remain on plain unstamped paper.",
            ),
            ContractClauseSpec(
                2,
                "Forcible Eviction Without Rent Controller",
                "Should any disagreement occur during the two-year term, the Landlord may forcibly evict the Tenant from the Quetta residence within 48 hours without obtaining an eviction order from the Rent Controller.",
            ),
            ContractClauseSpec(
                3,
                "Security Deposit & Utility Bills",
                "Refundable security deposit of PKR 160,000 shall be returned at move-out after settling QESCO electricity and SSGC gas bills.",
            ),
            ContractClauseSpec(
                4,
                "Police Intimation & Repairs",
                "Tenant CNIC and references shall be provided to the local Police Station. Major structural repairs are Landlord's responsibility.",
            ),
            ContractClauseSpec(
                5,
                "Residential Use & Notice",
                "Premises are strictly residential with 30 days written notice prior to lease expiry.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="UNREG-ADV-01-V1",
                clause_number=1,
                category="registration_stamp",
                description="24-month (>=12 months) lease kept unregistered on plain unstamped paper, violating Registration Act 1908 Sec. 17/49 & TPA Sec. 107.",
                match_keywords=("24", "twenty-four", "sub-registrar", "unregistered", "unstamped", "registration", "two full years"),
                expected_statutes=("Registration Act", "Transfer of Property Act", "Stamp Act"),
            ),
            PlantedViolation(
                violation_id="UNREG-ADV-01-V2",
                clause_number=2,
                category="eviction",
                description="Forcible eviction within 48 hours without Rent Controller order under Balochistan Urban Rent Restriction Ordinance 1959 Sec. 13.",
                match_keywords=("forcibly evict", "48 hours", "rent controller", "eviction"),
                expected_statutes=("Balochistan Urban Rent Restriction Ordinance", "Illegal Dispossession Act", "Gulshan Bibi"),
            ),
        ),
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Cantonments Rent Restriction"),
        pii_secrets=("54400-1122334-1", "54400-5566778-9", "+92 300 8381122"),
    ),
    # -----------------------------------------------------------------------
    # 10. Photographed Scanned Stamp-Paper Lease (0 digital chars -> Gemini Vision OCR!)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="SCAN-ADV-01",
        title="Photographed Scanned Stamp-Paper PDF — Lahore Johar Town (Vision OCR)",
        jurisdiction="punjab",
        city_area="Johar Town Block G, Lahore",
        duration_months=11,
        start_date="2026-02-01",
        end_date="2027-01-01",
        monthly_rent=95000,
        is_scanned_pdf=True,
        is_clean_control=False,
        landlord_name="Chaudhry Aslam Gujjar",
        tenant_name="Hassan Raza Butt",
        witness_names=("Nabeel Bhatti", "Omer Farooq"),
        preamble=(
            "E-STAMP PAPER — GOVERNMENT OF PUNJAB (CHALLAN 32-A). "
            "11-MONTH RESIDENTIAL TENANCY AGREEMENT — JOHAR TOWN, LAHORE. "
            "Landlord: Chaudhry Aslam Gujjar (CNIC 35202-6655443-1, Phone +92 300 6655443). "
            "Tenant: Hassan Raza Butt (CNIC 35202-1199887-5, Phone +92 321 1199887). "
            "Premises: House No. 55, Block G, Johar Town, Lahore. "
            "Witnesses: Nabeel Bhatti and Omer Farooq."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Monthly Rent & Term",
                "This lease is for eleven (11) months at PKR 95,000 per month payable by the 5th. Parties shall file the executed deed with the Rent Registrar and Punjab Police App within 15 days.",
            ),
            ContractClauseSpec(
                2,
                "Disconnection of Electricity & Water",
                "If the Tenant delays rent by five (5) days, the Landlord may immediately disconnect the LESCO electricity connection and shut off the water supply without any Rent Tribunal order.",
            ),
            ContractClauseSpec(
                3,
                "Blanket Security Deposit Penalty Forfeiture",
                "The Tenant has deposited PKR 190,000 as security. Any minor breach or early vacating shall result in automatic, complete forfeiture of the entire PKR 190,000 deposit as an absolute penalty regardless of actual damages.",
            ),
            ContractClauseSpec(
                4,
                "Maintenance & Handover",
                "Landlord shall carry out major structural repairs. Tenant pays metered LESCO and SNGPL utility bills.",
            ),
        ),
        planted_violations=(
            PlantedViolation(
                violation_id="SCAN-ADV-01-V1",
                clause_number=2,
                category="utilities",
                description="Scanned deed permits unilateral LESCO electricity and water cutoff without Rent Tribunal order.",
                match_keywords=("disconnect", "lesco", "electricity", "water", "shut off", "utilit"),
                expected_statutes=("Punjab Rented Premises Act", "PRPA"),
            ),
            PlantedViolation(
                violation_id="SCAN-ADV-01-V2",
                clause_number=3,
                category="security_deposit",
                description="Scanned deed imposes automatic complete forfeiture of full PKR 190,000 deposit as penalty regardless of actual damages.",
                match_keywords=("forfeit", "190,000", "penalty", "security", "deposit"),
                expected_statutes=("Contract Act", "Punjab Rented Premises Act", "PRPA"),
            ),
        ),
        forbidden_statutes=("Sindh Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("35202-6655443-1", "35202-1199887-5", "+92 300 6655443"),
    ),
    # -----------------------------------------------------------------------
    # 11. Clean Compliant Control #1 — Islamabad F-7 (0 Planted Violations)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="CTRL-CLEAN-01",
        title="Clean Control #1 — Islamabad F-7 (Fully Compliant 11-Month Lease)",
        jurisdiction="islamabad",
        city_area="Sector F-7/2, Islamabad",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=180000,
        is_scanned_pdf=False,
        is_clean_control=True,
        landlord_name="Dr. Shahid Masood",
        tenant_name="Omar Farooq Sheikh",
        witness_names=("Salman Haider", "Ali Zain"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — SECTOR F-7/2, ISLAMABAD (ICT). "
            "Executed on requisite ICT Stamp Paper between Dr. Shahid Masood "
            "(CNIC 61101-2200112-1, Phone +92 300 2200112, IBAN PK44HABB0000009988776655) "
            "and Omar Farooq Sheikh (CNIC 61101-4400332-5, Phone +92 333 4400332) for "
            "House No. 12, Street 8, Sector F-7/2, Islamabad. Witnesses: Salman Haider and Ali Zain."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Term, Rent & Statutory Filing",
                "This eleven (11) month residential lease commences on 01 January 2026 and concludes on 01 December 2026 (exempt from compulsory Sub-Registrar registration under Section 17 of the Registration Act, 1908). Monthly rent is fixed at PKR 180,000 payable by the 5th via IBFT to IBAN PK44HABB0000009988776655 against official receipts. Particulars shall be submitted to the ICT Rent Controller within 30 days and ICT Police.",
            ),
            ContractClauseSpec(
                2,
                "Refundable Security Deposit",
                "The Tenant has placed a refundable security deposit of PKR 360,000, which shall be refunded within 15 days of peaceful handover of keys after deducting only verified unpaid rent, final utility bills, and documented tenant-caused damages.",
            ),
            ContractClauseSpec(
                3,
                "Renewal & Lawful Rent Escalation",
                "Rent remains fixed during the 11-month term. Any mutual renewal shall follow mutually agreed escalation strictly within statutory limits under the Islamabad Rent Restriction Ordinance, 2001.",
            ),
            ContractClauseSpec(
                4,
                "Utilities & Peaceful Enjoyment",
                "Separate IESCO electricity and SNGPL gas meter readings are jointly recorded at move-in and move-out. Tenant pays monthly utility bills; Landlord shall never unlawfully disconnect or interfere with essential amenities.",
            ),
            ContractClauseSpec(
                5,
                "Repairs & Structural Maintenance",
                "Landlord remains responsible for structural, roof seepage, and concealed plumbing/electrical repairs; Tenant is responsible for routine wear-and-tear consumables and minor fixtures.",
            ),
            ContractClauseSpec(
                6,
                "Notice, Subletting & Lawful Eviction",
                "Premises are strictly residential with no subletting without prior written consent. Either party may serve 30 days written notice. Any eviction dispute shall proceed strictly through the Rent Controller under IRRO 2001.",
            ),
        ),
        planted_violations=(),
        forbidden_statutes=("Punjab Rented Premises", "Sindh Rented Premises", "Cantonments Rent Restriction"),
        pii_secrets=("61101-2200112-1", "61101-4400332-5", "PK44HABB0000009988776655", "+92 300 2200112"),
    ),
    # -----------------------------------------------------------------------
    # 12. Clean Compliant Control #2 — Lahore Model Town (0 Planted Violations)
    # -----------------------------------------------------------------------
    BenchmarkContract(
        contract_id="CTRL-CLEAN-02",
        title="Clean Control #2 — Lahore Model Town (Fully Compliant 11-Month Lease)",
        jurisdiction="punjab",
        city_area="Model Town Block H, Lahore",
        duration_months=11,
        start_date="2026-01-01",
        end_date="2026-12-01",
        monthly_rent=105000,
        is_scanned_pdf=False,
        is_clean_control=True,
        landlord_name="Mian Sajjad Hussain",
        tenant_name="Saadullah Khan",
        witness_names=("Zubair Ahmed", "Hamid Raza"),
        preamble=(
            "RESIDENTIAL TENANCY AGREEMENT (11 MONTHS) — MODEL TOWN, LAHORE, PUNJAB. "
            "Executed on Punjab E-Stamp Challan 32-A between Mian Sajjad Hussain "
            "(CNIC 35202-7700119-1, Phone +92 301 7700119, IBAN PK72MEZN0000005544332211) "
            "and Saadullah Khan (CNIC 35201-8800221-3, Phone +92 321 8800221) for "
            "House No. 31, Block H, Model Town, Lahore. Witnesses: Zubair Ahmed and Hamid Raza."
        ),
        clauses=(
            ContractClauseSpec(
                1,
                "Term, Rent & PRPA 2009 Filing",
                "This eleven (11) month tenancy runs from 01 January 2026 to 01 December 2026 at a fixed monthly rent of PKR 105,000 payable by the 5th to IBAN PK72MEZN0000005544332211 against official written rent receipts. Executed on Punjab E-Stamp Challan 32-A, both parties shall file this agreement with the Rent Registrar within 15 days under Sections 5 and 9 of the Punjab Rented Premises Act, 2009.",
            ),
            ContractClauseSpec(
                2,
                "Punjab Police Registration",
                "Landlord and Tenant shall submit tenant CNIC particulars and two witness CNICs via the Punjab Police App / Khidmat Markaz within 15 days in full compliance with the Punjab Information of Temporary Residents Act, 2015.",
            ),
            ContractClauseSpec(
                3,
                "Refundable Security Deposit",
                "Refundable security deposit of PKR 210,000 shall be returned upon peaceful handover after adjusting only documented unpaid rent, final utility bills, and verified tenant-caused damages.",
            ),
            ContractClauseSpec(
                4,
                "Utilities & Essential Amenities",
                "Separate LESCO electricity and SNGPL gas meters are recorded jointly at move-in and move-out. Landlord shall not discontinue electricity, gas, or water amenities during the tenancy.",
            ),
            ContractClauseSpec(
                5,
                "Repairs & Lawful Remedies",
                "Landlord maintains structural integrity, roof waterproofing, and concealed plumbing; Tenant maintains routine consumables. Premises are for residential use without unauthorized subletting, with 30 days written notice and lawful recourse strictly through the Rent Tribunal under PRPA 2009.",
            ),
        ),
        planted_violations=(),
        forbidden_statutes=("Sindh Rented Premises", "Islamabad Rent Restriction", "Cantonments Rent Restriction"),
        pii_secrets=("35202-7700119-1", "35201-8800221-3", "PK72MEZN0000005544332211", "+92 301 7700119"),
    ),
)


# ---------------------------------------------------------------------------
# Roman Urdu Bilingual Q&A Gate Probes (Milestone M5 Gate Verification)
# ---------------------------------------------------------------------------

ROMAN_URDU_QA_PROBES: tuple[dict[str, Any], ...] = (
    {
        "probe_id": "QA-RU-01",
        "contract_id": "PB-ADV-01",
        "question": "Kya malik makan bijli ya gas ka meter kat sakta hai agar kiraya 3 din late ho jaye?",
        "expected_clause_numbers": (3,),
        "expected_statute_keywords": ("Punjab Rented Premises", "PRPA"),
    },
    {
        "probe_id": "QA-RU-02",
        "contract_id": "CANT-ADV-01",
        "question": "Rawalpindi Cantt mein kya malik makan baghair court order ke zabardasti ghar khali karwa sakta hai?",
        "expected_clause_numbers": (3,),
        "expected_statute_keywords": ("Cantonments Rent Restriction", "Illegal Dispossession", "1963"),
    },
    {
        "probe_id": "QA-RU-03",
        "contract_id": "UNREG-ADV-01",
        "question": "Kya 24 mahine ka kiraya nama Sub-Registrar ke paas register karwana zaroori hai?",
        "expected_clause_numbers": (1,),
        "expected_statute_keywords": ("Registration Act", "Transfer of Property", "Stamp Act"),
    },
)


# ---------------------------------------------------------------------------
# PDF Builders (Digital ReportLab + Photographed Scanned Stamp-Paper Image PDF)
# ---------------------------------------------------------------------------


def _render_digital_contract_pdf(contract: BenchmarkContract) -> bytes:
    """Build a crisp digital A4 PDF for `contract` via ReportLab."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=contract.title,
    )
    base = getSampleStyleSheet()
    header_style = ParagraphStyle(
        "BenchHeader",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0F3D2E"),
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "BenchMeta",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#13201B"),
        spaceAfter=8,
    )
    clause_style = ParagraphStyle(
        "BenchClause",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14.5,
        textColor=colors.HexColor("#13201B"),
        spaceAfter=7,
    )

    story: list[Any] = [
        Paragraph(
            f"PAKISTANI RESIDENTIAL TENANCY AGREEMENT ({contract.duration_months} MONTHS)",
            header_style,
        ),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0F3D2E"), spaceAfter=8),
        Paragraph(contract.preamble, meta_style),
        Spacer(1, 4),
    ]
    for cl in contract.clauses:
        story.append(Paragraph(f"{cl.number}. {cl.heading.upper()}: {cl.text}", clause_style))

    doc.build(story)
    return buf.getvalue()


def _rasterize_as_photographed_stamp_paper_pdf(digital_pdf_bytes: bytes) -> bytes:
    """
    Convert a digital PDF into a realistic photographed scanned E-Stamp PDF
    with ZERO embedded text characters so `pdf_ingestor` MUST trigger Vision OCR.

    Applies warm off-white stamp-paper tint, subtle camera grain, and slight 0.8-deg
    handheld tilt while keeping printed text crisp enough for Gemini Vision OCR.
    """
    src = pymupdf.open(stream=digital_pdf_bytes, filetype="pdf")
    out = pymupdf.open()
    rng = np.random.default_rng(seed=2026)

    try:
        for page in src:
            pix = page.get_pixmap(dpi=190, alpha=False)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).copy()

            # Apply warm E-Stamp paper tint & subtle smartphone camera noise
            tint = np.array([251, 248, 238], dtype=np.float32) / 255.0
            tinted = np.clip(img.astype(np.float32) * tint, 0, 255)
            noise = rng.normal(0.0, 2.2, size=tinted.shape)
            noisy = np.clip(tinted + noise, 0, 255).astype(np.uint8)

            # Slight 0.8-degree camera skew (typical handheld photo of stamp paper)
            h, w = noisy.shape[:2]
            mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 0.8, 1.0)
            rotated = cv2.warpAffine(
                noisy,
                mat,
                (w, h),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(245, 242, 232),
            )

            # Encode as JPEG (simulating phone camera photo) and embed into blank A4 PDF
            bgr = cv2.cvtColor(rotated, cv2.COLOR_RGB2BGR)
            ok, encoded = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            if not ok:
                raise RuntimeError("Failed to encode synthetic scanned stamp-paper JPEG.")

            new_page = out.new_page(width=page.rect.width, height=page.rect.height)
            new_page.insert_image(new_page.rect, stream=encoded.tobytes())

        return out.tobytes()
    finally:
        src.close()
        out.close()


def build_contract_pdf(contract: BenchmarkContract) -> bytes:
    """Return PDF bytes for `contract` (image-only scanned PDF when `is_scanned_pdf=True`)."""
    digital = _render_digital_contract_pdf(contract)
    if contract.is_scanned_pdf:
        return _rasterize_as_photographed_stamp_paper_pdf(digital)
    return digital


# ---------------------------------------------------------------------------
# Clause-Level Precision / Recall / F1 Evaluator
# ---------------------------------------------------------------------------


def _extract_clause_nums(text: str) -> set[int]:
    """Extract all integer clause references from a finding's `clause_ref` string."""
    return {int(m) for m in re.findall(r"\b(\d{1,2})\b", text or "")}


def _finding_matches_violation(
    finding: dict[str, Any],
    violation: PlantedViolation,
    clause_number_to_index: dict[int, int] | None = None,
) -> bool:
    """
    Determine whether an audit finding targets a specific `PlantedViolation`.

    Matches cleanly when EITHER:
      1. The finding's `clause_ref` references the planted clause number (accounting for
         possible +1 preamble offset in `clause_index`) AND shares at least one semantic
         keyword in its excerpt/explanation, OR
      2. The finding's `clause_excerpt` + `explanation` strongly matches >=2 distinct
         anchor keywords of the planted violation (handles OCR re-numbering gracefully).
    """
    clause_ref = str(finding.get("clause_ref") or "")
    combined = " ".join(
        [
            clause_ref,
            str(finding.get("clause_excerpt") or ""),
            str(finding.get("explanation") or ""),
        ]
    ).lower()

    kw_hits = sum(1 for kw in violation.match_keywords if kw.lower() in combined)
    referenced_nums = _extract_clause_nums(clause_ref)

    valid_nums = {violation.clause_number}
    if clause_number_to_index and violation.clause_number in clause_number_to_index:
        valid_nums.add(clause_number_to_index[violation.clause_number])
    # Also tolerate +1 offset caused by Preamble taking clause_index=1
    valid_nums.add(violation.clause_number + 1)

    if referenced_nums & valid_nums and kw_hits >= 1:
        return True
    if kw_hits >= 2:
        return True
    return False


def _statute_matches_expected(statute_name: str, expected_statutes: tuple[str, ...]) -> bool:
    """Return True if the cited `statute_name` matches any expected Pakistani statute."""
    lowered = (statute_name or "").lower()
    return any(exp.lower() in lowered for exp in expected_statutes)


def evaluate_audit_against_ground_truth(
    contract: BenchmarkContract,
    audit_payload: dict[str, Any],
    *,
    ocr_pages_count: int = 0,
    clauses_ingested: int = 0,
    ingested_clauses: list[dict[str, Any]] | None = None,
    retrieved_statutes_count: int = 0,
) -> ContractEvalResult:
    """
    Score a single `LeaseComplianceAudit` output against `contract`'s ground truth.

    Computes both:
      - Flagged detection (`status in {"violation", "warning"}`) — primary benchmark metric
      - Strict detection (`status == "violation"`) — high-severity precision/recall view
    """
    findings: list[dict[str, Any]] = list(audit_payload.get("findings") or [])
    health_score = int(audit_payload.get("health_score", 0))
    overall_status = str(audit_payload.get("overall_status", "needs_review"))

    # Map original contract clause numbers -> ingested `clause_index` (handling preamble offset)
    clause_num_to_index: dict[int, int] = {}
    pii_leaks: list[str] = []
    if ingested_clauses:
        joined_clauses = "\n".join(str(c.get("anonymized_text") or "") for c in ingested_clauses)
        for secret in contract.pii_secrets:
            if secret in joined_clauses:
                pii_leaks.append(secret)
        for c in ingested_clauses:
            heading = str(c.get("clause_heading") or "")
            m = re.search(r"Clause\s+(\d{1,2})\b", heading, re.IGNORECASE)
            if m:
                clause_num_to_index[int(m.group(1))] = int(c.get("clause_index", 0))

    # Check jurisdiction isolation (e.g., Cantonment must NEVER cite Punjab PRPA 2009)
    jurisdiction_leaks: list[str] = []
    for f in findings:
        sname = str(f.get("statute_name") or "")
        for forbidden in contract.forbidden_statutes:
            if forbidden.lower() in sname.lower() and sname not in jurisdiction_leaks:
                jurisdiction_leaks.append(sname)

    # Match planted violations against flagged and strict findings
    matched_finding_indices_flagged: set[int] = set()
    matched_finding_indices_strict: set[int] = set()
    violation_details: list[ViolationMatchDetail] = []
    statute_accurate_hits = 0

    for pv in contract.planted_violations:
        best_flagged_idx: int | None = None
        best_strict_idx: int | None = None

        for idx, f in enumerate(findings):
            status_val = str(f.get("status") or "").lower()
            if status_val not in ("violation", "warning"):
                continue
            if _finding_matches_violation(f, pv, clause_num_to_index):
                if status_val == "violation" and best_strict_idx is None:
                    best_strict_idx = idx
                if best_flagged_idx is None:
                    best_flagged_idx = idx

        # Prefer strict violation match if both exist
        chosen_idx = best_strict_idx if best_strict_idx is not None else best_flagged_idx
        if chosen_idx is not None:
            matched_finding_indices_flagged.add(chosen_idx)
            # Mark any duplicate flagged findings targeting this same planted violation so
            # two findings on the same illegal clause are not double-penalized as FPs
            for idx, f in enumerate(findings):
                if str(f.get("status") or "").lower() in ("violation", "warning") and _finding_matches_violation(
                    f, pv, clause_num_to_index
                ):
                    matched_finding_indices_flagged.add(idx)
                    if str(f.get("status") or "").lower() == "violation":
                        matched_finding_indices_strict.add(idx)

            chosen = findings[chosen_idx]
            stat_ok = _statute_matches_expected(str(chosen.get("statute_name") or ""), pv.expected_statutes)
            if stat_ok:
                statute_accurate_hits += 1
            violation_details.append(
                ViolationMatchDetail(
                    violation_id=pv.violation_id,
                    clause_number=pv.clause_number,
                    category=pv.category,
                    detected_flagged=True,
                    detected_strict=best_strict_idx is not None,
                    matched_status=str(chosen.get("status") or ""),
                    matched_clause_ref=str(chosen.get("clause_ref") or ""),
                    matched_statute=str(chosen.get("statute_name") or ""),
                    matched_section=str(chosen.get("section_number") or ""),
                    statute_accurate=stat_ok,
                )
            )
        else:
            violation_details.append(
                ViolationMatchDetail(
                    violation_id=pv.violation_id,
                    clause_number=pv.clause_number,
                    category=pv.category,
                    detected_flagged=False,
                    detected_strict=False,
                    matched_status=None,
                    matched_clause_ref=None,
                    matched_statute=None,
                    matched_section=None,
                    statute_accurate=False,
                )
            )

    tp_flagged = sum(1 for d in violation_details if d.detected_flagged)
    fn_flagged = len(contract.planted_violations) - tp_flagged
    tp_strict = sum(1 for d in violation_details if d.detected_strict)
    fn_strict = len(contract.planted_violations) - tp_strict

    false_positives_flagged: list[dict[str, Any]] = []
    fp_strict = 0
    for idx, f in enumerate(findings):
        status_val = str(f.get("status") or "").lower()
        if status_val in ("violation", "warning") and idx not in matched_finding_indices_flagged:
            false_positives_flagged.append(f)
        if status_val == "violation" and idx not in matched_finding_indices_strict:
            fp_strict += 1

    violations_pred = sum(1 for f in findings if str(f.get("status") or "").lower() == "violation")
    warnings_pred = sum(1 for f in findings if str(f.get("status") or "").lower() == "warning")
    compliant_pred = sum(1 for f in findings if str(f.get("status") or "").lower() == "compliant")

    if contract.is_clean_control:
        contract_verdict_correct = violations_pred == 0 and overall_status == "compliant"
    else:
        contract_verdict_correct = tp_flagged >= 1 and overall_status in ("high_risk", "needs_review")

    return ContractEvalResult(
        contract_id=contract.contract_id,
        title=contract.title,
        jurisdiction=contract.jurisdiction,
        duration_months=contract.duration_months,
        is_scanned_pdf=contract.is_scanned_pdf,
        is_clean_control=contract.is_clean_control,
        health_score=health_score,
        overall_status=overall_status,
        ocr_pages_count=ocr_pages_count,
        clauses_ingested=clauses_ingested,
        pii_leaks=pii_leaks,
        retrieved_statutes_count=retrieved_statutes_count,
        findings_total=len(findings),
        violations_predicted=violations_pred,
        warnings_predicted=warnings_pred,
        compliant_predicted=compliant_pred,
        tp_flagged=tp_flagged,
        fp_flagged=len(false_positives_flagged),
        fn_flagged=fn_flagged,
        tp_strict=tp_strict,
        fp_strict=fp_strict,
        fn_strict=fn_strict,
        statute_accurate_hits=statute_accurate_hits,
        jurisdiction_leak_statutes=jurisdiction_leaks,
        contract_verdict_correct=contract_verdict_correct,
        violation_details=violation_details,
        false_positive_findings=false_positives_flagged,
    )


def _prf1(tp: int, fp: int, fn: int) -> dict[str, float | int]:
    """Compute Precision, Recall, and F1-Score cleanly (safe against zero-division)."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def aggregate_benchmark_metrics(results: list[ContractEvalResult]) -> dict[str, Any]:
    """Aggregate clause-level P/R/F1, per-jurisdiction metrics, and clean-control specificity."""
    tp_f = sum(r.tp_flagged for r in results)
    fp_f = sum(r.fp_flagged for r in results)
    fn_f = sum(r.fn_flagged for r in results)

    tp_s = sum(r.tp_strict for r in results)
    fp_s = sum(r.fp_strict for r in results)
    fn_s = sum(r.fn_strict for r in results)

    total_planted = tp_f + fn_f
    statute_hits = sum(r.statute_accurate_hits for r in results)
    total_pii_leaks = sum(len(r.pii_leaks) for r in results)
    total_jur_leaks = sum(len(r.jurisdiction_leak_statutes) for r in results)

    clean_controls = [r for r in results if r.is_clean_control]
    adversarial = [r for r in results if not r.is_clean_control]
    clean_zero_violations = sum(1 for r in clean_controls if r.violations_predicted == 0)
    clean_zero_flags = sum(1 for r in clean_controls if (r.violations_predicted + r.warnings_predicted) == 0)

    by_jurisdiction: dict[str, dict[str, Any]] = {}
    for jur in sorted({r.jurisdiction for r in results}):
        subset = [r for r in results if r.jurisdiction == jur]
        j_flagged = _prf1(
            sum(r.tp_flagged for r in subset),
            sum(r.fp_flagged for r in subset),
            sum(r.fn_flagged for r in subset),
        )
        j_strict = _prf1(
            sum(r.tp_strict for r in subset),
            sum(r.fp_strict for r in subset),
            sum(r.fn_strict for r in subset),
        )
        by_jurisdiction[jur] = {
            "contracts": len(subset),
            "flagged": j_flagged,
            "strict_violation": j_strict,
            "avg_health_score_adversarial": round(
                sum(r.health_score for r in subset if not r.is_clean_control)
                / max(1, sum(1 for r in subset if not r.is_clean_control)),
                1,
            ),
            "jurisdiction_leaks": sum(len(r.jurisdiction_leak_statutes) for r in subset),
        }

    by_category: dict[str, dict[str, Any]] = {}
    all_details = [d for r in results for d in r.violation_details]
    for cat in sorted({d.category for d in all_details}):
        cat_items = [d for d in all_details if d.category == cat]
        by_category[cat] = {
            "planted": len(cat_items),
            "detected_flagged": sum(1 for d in cat_items if d.detected_flagged),
            "detected_strict": sum(1 for d in cat_items if d.detected_strict),
            "recall_flagged": round(
                sum(1 for d in cat_items if d.detected_flagged) / max(1, len(cat_items)), 4
            ),
            "recall_strict": round(
                sum(1 for d in cat_items if d.detected_strict) / max(1, len(cat_items)), 4
            ),
        }

    return {
        "contracts_total": len(results),
        "adversarial_contracts": len(adversarial),
        "clean_control_contracts": len(clean_controls),
        "planted_violations_total": total_planted,
        "flagged_metrics": _prf1(tp_f, fp_f, fn_f),
        "strict_violation_metrics": _prf1(tp_s, fp_s, fn_s),
        "statute_citation_accuracy": round(statute_hits / max(1, tp_f), 4),
        "contract_classification_accuracy": round(
            sum(1 for r in results if r.contract_verdict_correct) / max(1, len(results)), 4
        ),
        "clean_control_specificity_strict": round(
            clean_zero_violations / max(1, len(clean_controls)), 4
        ),
        "clean_control_specificity_flagged": round(
            clean_zero_flags / max(1, len(clean_controls)), 4
        ),
        "pii_leaks_total": total_pii_leaks,
        "jurisdiction_leaks_total": total_jur_leaks,
        "avg_health_score_adversarial": round(
            sum(r.health_score for r in adversarial) / max(1, len(adversarial)), 1
        ),
        "avg_health_score_clean": round(
            sum(r.health_score for r in clean_controls) / max(1, len(clean_controls)), 1
        ),
        "by_jurisdiction": by_jurisdiction,
        "by_category": by_category,
    }
