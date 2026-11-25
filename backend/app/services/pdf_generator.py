"""
Rentillect — ReportLab Pakistani Legal PDF Generator (Phase 4 / Module 5)

Generates 4 print-ready legal PDF templates stored in private Supabase buckets:
  1. Dynamic-Term Lease Draft (1–60 months, default 11 months) with verified
     party details, Landlord Bank/IBAN, jurisdiction-specific Governing Law,
     and 2 pre-filled witness signature blocks.
  2. Police Tenant Registration Data Sheet (Khidmat Markaz / Police / TRUST).
  3. Formal Notice to Vacate (citing agreed notice period & handover rules).
  4. Lease Renewal & Rent Escalation Offer (auto-calculated PKR terms).
"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Rentillect Deed Palette for authoritative print PDFs
CHINAR_FOREST = colors.HexColor("#0F3D2E")
INKWELL = colors.HexColor("#13201B")
MUTED_SLATE = colors.HexColor("#4C5E56")
LIMESTONE_BG = colors.HexColor("#F4F7F5")
BORDER_MIST = colors.HexColor("#CBD6CF")
SEAL_AMBER = colors.HexColor("#92400E")
AMBER_BG = colors.HexColor("#FFFBEB")

GOVERNING_LAW_META: dict[str, dict[str, str]] = {
    "punjab": {
        "statute": "Punjab Rented Premises Act, 2009 (PRPA 2009)",
        "police_act": "Punjab Information of Temporary Residents Act, 2015",
        "filing_authority": "Rent Registrar & Punjab Police App / Khidmat Markaz (within 15 days)",
        "clause": (
            "This Lease Agreement shall be governed by and construed in accordance with the "
            "Punjab Rented Premises Act, 2009 (PRPA 2009), the Stamp Act, 1899 (E-Stamp Challan 32-A), "
            "and the Punjab Information of Temporary Residents Act, 2015. Pursuant to Sections 5 and 9 "
            "of PRPA 2009, both parties agree to file the executed lease with the Rent Registrar within "
            "15 days to avoid statutory tribunal penalties (10% annual rent on Landlord / 5% on Tenant)."
        ),
    },
    "sindh": {
        "statute": "Sindh Rented Premises Ordinance, 1979 (SRPO 1979)",
        "police_act": "Sindh Information of Temporary Residents Act, 2015",
        "filing_authority": "Rent Controller / Civil Judge Attestation & Sindh Police TRUST Portal (within 48 hours)",
        "clause": (
            "This Lease Agreement shall be governed by the Sindh Rented Premises Ordinance, 1979 "
            "(SRPO 1979), including Section 5 attestation before the Rent Controller, Civil Judge, or "
            "First Class Magistrate, and the Sindh Information of Temporary Residents Act, 2015 "
            "requiring tenant registration on the Sindh Police TRUST Portal within 48 hours."
        ),
    },
    "islamabad": {
        "statute": "Islamabad Rent Restriction Ordinance, 2001 (as amended 2021)",
        "police_act": "ICT Police Tenant Registration Directive",
        "filing_authority": "ICT Rent Controller (within 30 days) & ICT Police / Khidmat Markaz F-6",
        "clause": (
            "This Lease Agreement shall be governed by the Islamabad Rent Restriction Ordinance, 2001 "
            "(IRRO 2001) and the Islamabad Rent Restriction (Amendment) Act, 2021. The executed lease "
            "shall be submitted to the Office of the Rent Controller, Islamabad within 30 days, alongside "
            "tenant verification with ICT Police."
        ),
    },
    "kpk": {
        "statute": "KP Urban Rent Restriction Ordinance, 1959 & KP Rented Buildings Security Act, 2014",
        "police_act": "KP Rented Buildings Security Act, 2014",
        "filing_authority": "Local Police Station submission with 2 CNIC references (within 24 hours)",
        "clause": (
            "This Lease Agreement shall be governed by the Khyber Pakhtunkhwa Urban Rent Restriction "
            "Ordinance, 1959 and the Khyber Pakhtunkhwa Restriction of Rented Buildings (Security) "
            "Act, 2014. Copies of this executed Lease Agreement, Tenant CNIC, and 2 verified references "
            "shall be submitted to the local Police Station within 24 hours of occupancy."
        ),
    },
    "balochistan": {
        "statute": "Balochistan Urban Rent Restriction Ordinance, 1959",
        "police_act": "Balochistan Local Police Station Tenant Intimation",
        "filing_authority": "Local Police Station Tenant Intimation & Stamp Paper Execution",
        "clause": (
            "This Lease Agreement shall be governed by the Balochistan Urban Rent Restriction "
            "Ordinance, 1959 and applicable Stamp Act requirements. Tenant and witness CNIC copies "
            "shall be furnished to the concerned Police Station upon handover of possession."
        ),
    },
    "cantonment": {
        "statute": "Cantonments Rent Restriction Act, 1963",
        "police_act": "Cantonment Board & Local Cantt Police Station Verification",
        "filing_authority": "Cantonment Board Rent Controller & Local Cantt Police Station",
        "clause": (
            "This Lease Agreement pertains to premises situated within a Cantonment area and is "
            "exclusively governed by the Cantonments Rent Restriction Act, 1963 (and NOT provincial "
            "rent statutes). Any rent tribunal or statutory intimation shall be lodged with the "
            "concerned Cantonment Board Rent Controller and Cantt Police Station."
        ),
    },
}


def _safe(value: Any, fallback: str = "Not Provided") -> str:
    """Escape text for ReportLab XML Paragraphs with a clean fallback."""
    if value is None:
        return escape(fallback)
    text = str(value).strip()
    return escape(text if text else fallback)


def _format_pkr(amount: float | int | None) -> str:
    """Format a PKR currency figure cleanly (e.g., `PKR 115,000`)."""
    val = float(amount or 0)
    return f"PKR {val:,.0f}"


def _format_date(raw: date | str | None) -> str:
    if isinstance(raw, date):
        return raw.strftime("%d %B %Y")
    if isinstance(raw, str) and raw:
        try:
            return date.fromisoformat(raw[:10]).strftime("%d %B %Y")
        except ValueError:
            return raw
    return "TBD"


def _build_styles() -> dict[str, ParagraphStyle]:
    """Construct cohesive institutional styles for Rentillect legal documents."""
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "RentillectBrand",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=CHINAR_FOREST,
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "RentillectTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=INKWELL,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "RentillectSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=MUTED_SLATE,
            spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "RentillectSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=CHINAR_FOREST,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "RentillectBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.3,
            leading=13.5,
            textColor=INKWELL,
            spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "RentillectSmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=11.5,
            textColor=MUTED_SLATE,
        ),
        "amber": ParagraphStyle(
            "RentillectAmber",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=12.5,
            textColor=SEAL_AMBER,
        ),
    }


def _kv_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    """Render a clean 2-column institutional key-value table."""
    data = [
        [
            Paragraph(f"<b>{escape(k)}</b>", styles["small"]),
            Paragraph(v, styles["body"]),
        ]
        for k, v in rows
    ]
    table = Table(data, colWidths=[52 * mm, 122 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIMESTONE_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _render_pdf(story: list[Any], title: str) -> bytes:
    """Build an A4 ReportLab PDF document into bytes with a subtle footer."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="Rentillect Legal Compliance Vault",
    )

    def _draw_footer(canvas: Any, doc_obj: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED_SLATE)
        canvas.drawString(
            18 * mm,
            10 * mm,
            "Generated by Rentillect — Print on requisite Stamp Paper / E-Stamp before execution.",
        )
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


def _law_meta(jurisdiction: str) -> dict[str, str]:
    key = (jurisdiction or "islamabad").strip().lower()
    return GOVERNING_LAW_META.get(key, GOVERNING_LAW_META["islamabad"])


# ---------------------------------------------------------------------------
# Template 1: Dynamic-Term Lease Draft (1–60 months, default 11 months)
# ---------------------------------------------------------------------------
def generate_lease_draft_pdf(
    *,
    lease_id: str,
    jurisdiction: str,
    duration_months: int,
    start_date: date | str,
    end_date: date | str,
    monthly_rent: float,
    security_deposit: float,
    advance_rent: float,
    annual_increment_pct: float,
    payment_due_day: int,
    notice_period_days: int,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    guarantors: list[dict[str, Any]],
) -> bytes:
    """Generate a pre-filled Dynamic-Term Pakistani Lease Agreement Draft PDF."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    term_title = f"{duration_months}-Month Residential Lease Agreement"
    story: list[Any] = [
        Paragraph("RENTILLECT — PAKISTANI TENANCY LEASE DRAFT", styles["brand"]),
        Paragraph(escape(term_title), styles["title"]),
        Paragraph(
            f"Governing Statute: {escape(law['statute'])}  |  Lease Reference: {escape(lease_id[:8].upper())}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
    ]

    if duration_months >= 12:
        warning_box = Table(
            [
                [
                    Paragraph(
                        "STATUTORY NOTICE (Registration Act, 1908 Sec. 17): Because this Lease term is "
                        f"{duration_months} months (12 months or longer), compulsory registration before the "
                        "Sub-Registrar is required for legal admissibility in addition to Rent Controller / Police filings.",
                        styles["amber"],
                    )
                ]
            ],
            colWidths=[174 * mm],
        )
        warning_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
                    ("BOX", (0, 0), (-1, -1), 0.75, SEAL_AMBER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend([warning_box, Spacer(1, 6)])

    story.append(
        Paragraph(
            f"This <b>{escape(term_title)}</b> (\"Lease\") is executed on <b>{_format_date(date.today())}</b> "
            f"for a tenancy term commencing on <b>{_format_date(start_date)}</b> and concluding on "
            f"<b>{_format_date(end_date)}</b>, between the Landlord and Tenant identified below.",
            styles["body"],
        )
    )

    # Section 1: Parties
    story.append(Paragraph("1. Contracting Parties", styles["section"]))
    story.append(
        _kv_table(
            [
                ("Landlord (First Party)", _safe(landlord.get("full_name"))),
                ("S/O, D/O, W/O", _safe(landlord.get("father_or_husband_name"))),
                ("Landlord CNIC", _safe(landlord.get("cnic"))),
                ("Landlord Phone & Address", f"{_safe(landlord.get('phone'))} — {_safe(landlord.get('permanent_address'))}"),
                (
                    "Landlord Bank / IBAN",
                    f"{_safe(landlord.get('bank_name'), 'Not Provided')} | IBAN: {_safe(landlord.get('iban'), 'Not Provided')}",
                ),
                ("Tenant (Second Party)", _safe(tenant.get("full_name"))),
                ("S/O, D/O, W/O", _safe(tenant.get("father_or_husband_name"))),
                ("Tenant CNIC", _safe(tenant.get("cnic"))),
                ("Tenant Phone & Address", f"{_safe(tenant.get('phone'))} — {_safe(tenant.get('permanent_address'))}"),
            ],
            styles,
        )
    )

    # Section 2: Demised Premises & Utility Meters
    story.append(Paragraph("2. Demised Premises & Utility Meters", styles["section"]))
    prop_location = ", ".join(
        p for p in [prop.get("street_address"), prop.get("area_name"), prop.get("city_name")] if p
    )
    area_spec = (
        f"{prop.get('area_size')} {str(prop.get('area_unit') or 'marla').replace('_', ' ').title()}"
        if prop.get("area_size")
        else "As inspected"
    )
    story.append(
        _kv_table(
            [
                ("Property Title & Type", f"{_safe(prop.get('title'))} ({_safe(str(prop.get('property_type', '')).replace('_', ' ').title())})"),
                ("Premises Address", _safe(prop_location)),
                ("Size & Jurisdiction", f"{escape(area_spec)}  |  {escape(jurisdiction.upper())}"),
                (
                    "Utility Meter Setup",
                    f"Electricity: {_safe(str(prop.get('electricity_meter') or 'separate').replace('_', ' ').title())}  |  "
                    f"Gas: {_safe(str(prop.get('gas_meter') or 'separate').replace('_', ' ').title())}",
                ),
                ("Society Maintenance Fee", _format_pkr(prop.get("society_maintenance_fee", 0))),
            ],
            styles,
        )
    )

    # Section 3: Financial Terms & Escalation
    story.append(Paragraph("3. Financial Schedule & Escalation Terms", styles["section"]))
    if duration_months < 12:
        escalation_text = (
            f"Monthly rent remains fixed at {_format_pkr(monthly_rent)} throughout this {duration_months}-month Lease. "
            f"Upon mutual renewal, an annual rent increment of {annual_increment_pct:.1f}% shall apply unless renegotiated in writing."
        )
    else:
        escalation_text = (
            f"Monthly rent of {_format_pkr(monthly_rent)} is subject to an annual escalation of "
            f"{annual_increment_pct:.1f}% upon completion of each 12-month tenancy cycle, subject to applicable rent laws."
        )

    story.append(
        _kv_table(
            [
                ("Lease Duration", f"{duration_months} Months ({_format_date(start_date)} to {_format_date(end_date)})"),
                ("Monthly Rent", f"{_format_pkr(monthly_rent)} (due on Day {payment_due_day} of each month)"),
                ("Refundable Security Deposit", _format_pkr(security_deposit)),
                ("Advance Rent Paid", _format_pkr(advance_rent)),
                ("Rent Escalation Clause", escape(escalation_text)),
                ("Termination Notice Period", f"{notice_period_days} days prior written notice by either party"),
            ],
            styles,
        )
    )

    # Section 4: Standard Pakistani Covenants & Governing Law
    story.append(Paragraph("4. Covenants, Maintenance & Governing Law", styles["section"]))
    clauses = [
        f"<b>4.1 Governing Law:</b> {escape(law['clause'])}",
        "<b>4.2 Rent Payment & Receipts:</b> Tenant shall remit monthly rent via IBFT, Raast, crossed cheque, or acknowledged receipt into the Landlord's designated bank account above. Landlord shall issue an official rent receipt for every verified payment.",
        "<b>4.3 Utilities & Handover:</b> Move-in and move-out electricity and gas meter readings shall be jointly recorded. Tenant shall pay all consumed utility bills during occupancy and clear pending dues prior to vacating.",
        "<b>4.4 Repairs & Structural Maintenance:</b> Major structural, roof seepage, and concealed plumbing/electrical defects remain the Landlord's responsibility; routine wear-and-tear consumables and tenant-caused damages remain the Tenant's responsibility.",
        "<b>4.5 Security Deposit Refund:</b> The refundable security deposit shall be returned upon peaceful handover of keys after deducting verified unpaid rent, pending utility bills, and documented tenant-liable repair costs.",
        "<b>4.6 No Unlawful Subletting:</b> Tenant shall use the premises strictly for residential occupancy and shall not sublet or assign the Lease without prior written consent of the Landlord.",
    ]
    for c in clauses:
        story.append(Paragraph(c, styles["body"]))

    # Section 5: Execution & 2 Pre-Filled Witness Blocks
    story.append(Paragraph("5. Signatures & Two Adult Witnesses", styles["section"]))
    w1 = guarantors[0] if len(guarantors) >= 1 else {}
    w2 = guarantors[1] if len(guarantors) >= 2 else {}

    sig_rows = [
        [
            Paragraph(
                f"<b>LANDLORD SIGNATURE</b><br/><br/>____________________________<br/>"
                f"Name: {_safe(landlord.get('full_name'))}<br/>CNIC: {_safe(landlord.get('cnic'))}",
                styles["small"],
            ),
            Paragraph(
                f"<b>TENANT SIGNATURE</b><br/><br/>____________________________<br/>"
                f"Name: {_safe(tenant.get('full_name'))}<br/>CNIC: {_safe(tenant.get('cnic'))}",
                styles["small"],
            ),
        ],
        [
            Paragraph(
                f"<b>WITNESS 1</b><br/><br/>____________________________<br/>"
                f"Name: {_safe(w1.get('name'), '________________')}<br/>"
                f"CNIC: {_safe(w1.get('cnic'), '_____-_______-_')}<br/>"
                f"Phone: {_safe(w1.get('phone'), '____________')} ({_safe(w1.get('relation'), 'Witness')})",
                styles["small"],
            ),
            Paragraph(
                f"<b>WITNESS 2</b><br/><br/>____________________________<br/>"
                f"Name: {_safe(w2.get('name'), '________________')}<br/>"
                f"CNIC: {_safe(w2.get('cnic'), '_____-_______-_')}<br/>"
                f"Phone: {_safe(w2.get('phone'), '____________')} ({_safe(w2.get('relation'), 'Witness')})",
                styles["small"],
            ),
        ],
    ]
    sig_table = Table(sig_rows, colWidths=[87 * mm, 87 * mm])
    sig_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_MIST),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(sig_table)

    return _render_pdf(story, term_title)


# ---------------------------------------------------------------------------
# Template 2: Police Tenant Registration Data Sheet
# ---------------------------------------------------------------------------
def generate_police_registration_sheet_pdf(
    *,
    lease_id: str,
    jurisdiction: str,
    start_date: date | str,
    end_date: date | str,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    guarantors: list[dict[str, Any]],
    custom_notes: str | None = None,
) -> bytes:
    """Generate printable Police Tenant Registration Data Sheet for Khidmat Markaz / TRUST / Police."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    title = "Police Tenant Registration Data Sheet"

    prop_location = ", ".join(
        p for p in [prop.get("street_address"), prop.get("area_name"), prop.get("city_name")] if p
    )
    story: list[Any] = [
        Paragraph("RENTILLECT — STATUTORY POLICE TENANT VERIFICATION PACKET", styles["brand"]),
        Paragraph(title, styles["title"]),
        Paragraph(
            f"Authority: {escape(law['filing_authority'])}  |  Statute: {escape(law['police_act'])}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
        Paragraph("1. Rented Premises & Tenancy Window", styles["section"]),
        _kv_table(
            [
                ("Lease Reference", escape(lease_id[:8].upper())),
                ("Premises Title & Address", f"{_safe(prop.get('title'))} — {_safe(prop_location)}"),
                ("Jurisdiction", escape(jurisdiction.upper())),
                ("Occupancy Period", f"{_format_date(start_date)} to {_format_date(end_date)}"),
            ],
            styles,
        ),
        Paragraph("2. Tenant Particulars (Attach NADRA CNIC Copy)", styles["section"]),
        _kv_table(
            [
                ("Full Name", _safe(tenant.get("full_name"))),
                ("Father / Husband Name", _safe(tenant.get("father_or_husband_name"))),
                ("CNIC Number", _safe(tenant.get("cnic"))),
                ("Mobile Number", _safe(tenant.get("phone"))),
                ("Permanent Address", _safe(tenant.get("permanent_address"))),
            ],
            styles,
        ),
        Paragraph("3. Landlord Particulars", styles["section"]),
        _kv_table(
            [
                ("Full Name", _safe(landlord.get("full_name"))),
                ("Father / Husband Name", _safe(landlord.get("father_or_husband_name"))),
                ("CNIC Number", _safe(landlord.get("cnic"))),
                ("Mobile Number", _safe(landlord.get("phone"))),
                ("Permanent Address", _safe(landlord.get("permanent_address"))),
            ],
            styles,
        ),
        Paragraph("4. Two Verified References / Guarantors", styles["section"]),
    ]

    ref_rows: list[tuple[str, str]] = []
    for idx in range(2):
        g = guarantors[idx] if idx < len(guarantors) else {}
        ref_rows.append(
            (
                f"Reference {idx + 1}",
                f"Name: {_safe(g.get('name'))} | CNIC: {_safe(g.get('cnic'))} | "
                f"Phone: {_safe(g.get('phone'))} | Relation: {_safe(g.get('relation'))}",
            )
        )
    story.append(_kv_table(ref_rows, styles))

    if custom_notes:
        story.append(Paragraph("5. Additional Household / Filing Notes", styles["section"]))
        story.append(Paragraph(_safe(custom_notes), styles["body"]))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Declaration: We solemnly affirm that the particulars above match our NADRA CNIC records "
            "and executed Lease Agreement for submission to the Police Station / Khidmat Markaz / TRUST Portal.",
            styles["small"],
        )
    )
    return _render_pdf(story, title)


# ---------------------------------------------------------------------------
# Template 3: Formal Notice to Vacate
# ---------------------------------------------------------------------------
def generate_notice_to_vacate_pdf(
    *,
    lease_id: str,
    jurisdiction: str,
    start_date: date | str,
    end_date: date | str,
    notice_period_days: int,
    security_deposit: float,
    sender_role: str,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    effective_date: date | str | None = None,
    reason: str | None = None,
    custom_notes: str | None = None,
) -> bytes:
    """Generate a formal Pakistani Notice to Vacate citing notice period & handover."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    title = "Formal Notice to Vacate Rented Premises"
    prop_location = ", ".join(
        p for p in [prop.get("street_address"), prop.get("area_name"), prop.get("city_name")] if p
    )
    served_by = landlord if sender_role == "landlord" else tenant
    recipient = tenant if sender_role == "landlord" else landlord

    story: list[Any] = [
        Paragraph("RENTILLECT — FORMAL LEGAL NOTICE", styles["brand"]),
        Paragraph(title, styles["title"]),
        Paragraph(
            f"Date of Notice: {_format_date(date.today())}  |  Governing Law: {escape(law['statute'])}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
        _kv_table(
            [
                ("From", f"{_safe(served_by.get('full_name'))} ({sender_role.title()}) — CNIC {_safe(served_by.get('cnic'))}"),
                ("To", f"{_safe(recipient.get('full_name'))} — CNIC {_safe(recipient.get('cnic'))}"),
                ("Lease Reference", f"{escape(lease_id[:8].upper())} ({_format_date(start_date)} to {_format_date(end_date)})"),
                ("Premises", f"{_safe(prop.get('title'))}, {_safe(prop_location)}"),
                ("Agreed Notice Period", f"{notice_period_days} days written notice"),
                ("Requested Vacate Date", _format_date(effective_date or end_date)),
            ],
            styles,
        ),
        Paragraph("Notice Statement", styles["section"]),
        Paragraph(
            f"Pursuant to the executed Lease Agreement and the agreed <b>{notice_period_days}-day</b> written notice "
            f"provision under {escape(law['statute'])}, formal notice is hereby served to vacate and hand over "
            f"peaceful possession of the premises on or before <b>{_format_date(effective_date or end_date)}</b>.",
            styles["body"],
        ),
    ]

    if reason:
        story.append(Paragraph(f"<b>Stated Reason:</b> {_safe(reason)}", styles["body"]))
    if custom_notes:
        story.append(Paragraph(f"<b>Additional Instructions:</b> {_safe(custom_notes)}", styles["body"]))

    story.append(Paragraph("Handover & Security Deposit Settlement Protocol", styles["section"]))
    story.append(
        Paragraph(
            f"Both parties shall jointly record final move-out electricity and gas meter readings, inspect premises "
            f"condition, verify paid utility bills, and settle the held Security Deposit of "
            f"<b>{_format_pkr(security_deposit)}</b> in accordance with the Lease Agreement.",
            styles["body"],
        )
    )
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            f"Issued by: <b>{_safe(served_by.get('full_name'))}</b>  |  Date: {_format_date(date.today())}",
            styles["small"],
        )
    )
    return _render_pdf(story, title)


# ---------------------------------------------------------------------------
# Template 4: Lease Renewal & Rent Escalation Offer
# ---------------------------------------------------------------------------
def generate_renewal_offer_pdf(
    *,
    lease_id: str,
    jurisdiction: str,
    current_end_date: date | str,
    current_rent: float,
    renewal_months: int,
    increment_pct: float,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    custom_notes: str | None = None,
) -> bytes:
    """Generate a formal Lease Renewal & Rent Escalation Offer with calculated PKR rent."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    new_rent = round(float(current_rent) * (1.0 + float(increment_pct) / 100.0), 2)
    title = f"{renewal_months}-Month Lease Renewal & Rent Escalation Offer"
    prop_location = ", ".join(
        p for p in [prop.get("street_address"), prop.get("area_name"), prop.get("city_name")] if p
    )

    story: list[Any] = [
        Paragraph("RENTILLECT — LEASE RENEWAL OFFER", styles["brand"]),
        Paragraph(escape(title), styles["title"]),
        Paragraph(
            f"Date Issued: {_format_date(date.today())}  |  Governing Statute: {escape(law['statute'])}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
        _kv_table(
            [
                ("Landlord", f"{_safe(landlord.get('full_name'))} — CNIC {_safe(landlord.get('cnic'))}"),
                ("Tenant", f"{_safe(tenant.get('full_name'))} — CNIC {_safe(tenant.get('cnic'))}"),
                ("Premises", f"{_safe(prop.get('title'))}, {_safe(prop_location)}"),
                ("Current Lease Expiry", _format_date(current_end_date)),
                ("Proposed Renewal Term", f"{renewal_months} Months"),
                ("Current Monthly Rent", _format_pkr(current_rent)),
                ("Proposed Escalation", f"{increment_pct:.1f}%"),
                ("Proposed New Monthly Rent", f"<b>{_format_pkr(new_rent)}</b>"),
            ],
            styles,
        ),
        Paragraph("Renewal Terms", styles["section"]),
        Paragraph(
            f"The Landlord hereby offers to renew the existing Lease Agreement (Ref: {escape(lease_id[:8].upper())}) "
            f"for a further term of <b>{renewal_months} months</b> commencing upon expiry on "
            f"<b>{_format_date(current_end_date)}</b>, at a revised monthly rent of <b>{_format_pkr(new_rent)}</b> "
            f"(reflecting a {increment_pct:.1f}% escalation). All other covenants, utility responsibilities, and "
            "held security deposit terms remain unchanged unless revised in a fresh signed Lease Agreement.",
            styles["body"],
        ),
    ]

    if renewal_months >= 12:
        story.append(
            Paragraph(
                "Note: Renewing for 12 months or longer triggers compulsory Sub-Registrar registration "
                "under Section 17 of the Registration Act, 1908.",
                styles["amber"],
            )
        )
    if custom_notes:
        story.append(Paragraph(f"<b>Additional Notes:</b> {_safe(custom_notes)}", styles["body"]))

    return _render_pdf(story, title)
