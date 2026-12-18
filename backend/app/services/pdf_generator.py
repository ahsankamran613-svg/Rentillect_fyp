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

_REPORTLAB_LOADED = False
colors: Any = None
A4: Any = None
ParagraphStyle: Any = None
getSampleStyleSheet: Any = None
mm: Any = None
HRFlowable: Any = None
Paragraph: Any = None
SimpleDocTemplate: Any = None
Spacer: Any = None
Table: Any = None
TableStyle: Any = None

# Rentillect Deed Palette for authoritative print PDFs (initialized lazily with reportlab)
CHINAR_FOREST: Any = None
INKWELL: Any = None
MUTED_SLATE: Any = None
LIMESTONE_BG: Any = None
BORDER_MIST: Any = None
SEAL_AMBER: Any = None
AMBER_BG: Any = None


def _ensure_reportlab() -> None:
    """Lazy-import ReportLab on first PDF render to avoid paying cold-start import cost."""
    global _REPORTLAB_LOADED, colors, A4, ParagraphStyle, getSampleStyleSheet, mm
    global HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    global CHINAR_FOREST, INKWELL, MUTED_SLATE, LIMESTONE_BG, BORDER_MIST, SEAL_AMBER, AMBER_BG

    if _REPORTLAB_LOADED:
        return

    from reportlab.lib import colors as _colors
    from reportlab.lib.pagesizes import A4 as _A4
    from reportlab.lib.styles import ParagraphStyle as _ParagraphStyle
    from reportlab.lib.styles import getSampleStyleSheet as _getSampleStyleSheet
    from reportlab.lib.units import mm as _mm
    from reportlab.platypus import (
        HRFlowable as _HRFlowable,
        Paragraph as _Paragraph,
        SimpleDocTemplate as _SimpleDocTemplate,
        Spacer as _Spacer,
        Table as _Table,
        TableStyle as _TableStyle,
    )

    colors = _colors
    A4 = _A4
    ParagraphStyle = _ParagraphStyle
    getSampleStyleSheet = _getSampleStyleSheet
    mm = _mm
    HRFlowable = _HRFlowable
    Paragraph = _Paragraph
    SimpleDocTemplate = _SimpleDocTemplate
    Spacer = _Spacer
    Table = _Table
    TableStyle = _TableStyle

    CHINAR_FOREST = colors.HexColor("#0F3D2E")
    INKWELL = colors.HexColor("#13201B")
    MUTED_SLATE = colors.HexColor("#4C5E56")
    LIMESTONE_BG = colors.HexColor("#F4F7F5")
    BORDER_MIST = colors.HexColor("#CBD6CF")
    SEAL_AMBER = colors.HexColor("#92400E")
    AMBER_BG = colors.HexColor("#FFFBEB")
    _REPORTLAB_LOADED = True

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


def _build_styles() -> dict[str, Any]:
    """Construct cohesive institutional styles for Rentillect legal documents."""
    _ensure_reportlab()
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


def _format_premises_location(prop: dict[str, Any]) -> str:
    """Join street address, area, and city without duplicating sector/area names."""
    street = str(prop.get("street_address") or "").strip()
    area = str(prop.get("area_name") or "").strip()
    city = str(prop.get("city_name") or "").strip()
    parts: list[str] = []
    if street:
        parts.append(street)
    if area and area.lower() not in street.lower():
        parts.append(area)
    if city and city.lower() not in f"{street} {area}".lower():
        parts.append(city)
    return ", ".join(parts)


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
                ("Father / Husband Name", _safe(landlord.get("father_or_husband_name"))),
                ("Landlord CNIC", _safe(landlord.get("cnic"))),
                ("Landlord Phone & Address", f"{_safe(landlord.get('phone'))} — {_safe(landlord.get('permanent_address'))}"),
                (
                    "Landlord Bank / IBAN",
                    f"{_safe(landlord.get('bank_name'), 'Not Provided')} | IBAN: {_safe(landlord.get('iban'), 'Not Provided')}",
                ),
                ("Tenant (Second Party)", _safe(tenant.get("full_name"))),
                ("Father / Husband Name", _safe(tenant.get("father_or_husband_name"))),
                ("Tenant CNIC", _safe(tenant.get("cnic"))),
                ("Tenant Phone & Address", f"{_safe(tenant.get('phone'))} — {_safe(tenant.get('permanent_address'))}"),
            ],
            styles,
        )
    )

    # Section 2: Demised Premises & Utility Meters
    story.append(Paragraph("2. Demised Premises & Utility Meters", styles["section"]))
    prop_location = _format_premises_location(prop)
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

    prop_location = _format_premises_location(prop)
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
            f"and executed Lease Agreement for submission to {escape(law['filing_authority'])}.",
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
    prop_location = _format_premises_location(prop)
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
    prop_location = _format_premises_location(prop)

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


# ---------------------------------------------------------------------------
# Template 5: Official Statutory Rent Receipt PDF (Phase 6 / Module 7)
# ---------------------------------------------------------------------------
PAYMENT_METHOD_LABELS: dict[str, str] = {
    "ibft": "Bank Transfer (IBFT)",
    "raast": "Raast Instant Payment",
    "easypaisa_jazzcash": "EasyPaisa / JazzCash",
    "crossed_cheque": "Crossed Cheque",
    "cash": "Cash (Acknowledged)",
    "govt_treasury_direct": "Govt Treasury Direct (AGPR / Accountant General)",
}


def generate_rent_receipt_pdf(
    *,
    receipt_number: str,
    lease_id: str,
    jurisdiction: str,
    period_label: str,
    due_date: date | str,
    amount: float,
    payment_method: str | None,
    transaction_ref: str | None,
    submitted_at: str | None,
    verified_at: str | None,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    notes: str | None = None,
) -> bytes:
    """Generate an Official Statutory Rent Receipt PDF once Landlord verifies payment."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    title = f"Official Rent Receipt — {period_label}"
    prop_location = _format_premises_location(prop)
    method_label = PAYMENT_METHOD_LABELS.get(str(payment_method or ""), "Verified Transfer")

    story: list[Any] = [
        Paragraph("RENTILLECT — OFFICIAL STATUTORY RENT RECEIPT", styles["brand"]),
        Paragraph(escape(title), styles["title"]),
        Paragraph(
            f"Receipt No: {escape(receipt_number)}  |  Lease Ref: {escape(lease_id[:8].upper())}  |  "
            f"Governing Statute: {escape(law['statute'])}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
        Paragraph(
            f"This certifies that <b>{_safe(landlord.get('full_name'))}</b> (Landlord) has received and verified "
            f"full monthly rent of <b>{_format_pkr(amount)}</b> from <b>{_safe(tenant.get('full_name'))}</b> (Tenant) "
            f"for the rental period <b>{escape(period_label)}</b> in respect of the residential premises listed below.",
            styles["body"],
        ),
        Paragraph("Payment & Statutory Record", styles["section"]),
        _kv_table(
            [
                ("Receipt Number", escape(receipt_number)),
                ("Rental Period", escape(period_label)),
                ("Scheduled Due Date", _format_date(due_date)),
                ("Amount Received", f"<b>{_format_pkr(amount)}</b>"),
                ("Payment Channel", escape(method_label)),
                ("Transaction / Cheque Ref", _safe(transaction_ref, "Recorded on slip")),
                ("Slip Submitted On", _format_date(submitted_at)),
                ("Verified On", _format_date(verified_at or date.today())),
            ],
            styles,
        ),
        Paragraph("Parties & Premises", styles["section"]),
        _kv_table(
            [
                ("Premises", f"{_safe(prop.get('title'))}, {_safe(prop_location)}"),
                ("Landlord", f"{_safe(landlord.get('full_name'))} — CNIC {_safe(landlord.get('cnic'))}"),
                (
                    "Landlord Bank / IBAN",
                    f"{_safe(landlord.get('bank_name'), 'Not Provided')} | IBAN: {_safe(landlord.get('iban'), 'Not Provided')}",
                ),
                ("Tenant", f"{_safe(tenant.get('full_name'))} — CNIC {_safe(tenant.get('cnic'))}"),
            ],
            styles,
        ),
    ]

    if notes:
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Verification Notes:</b> {_safe(notes)}", styles["body"]))

    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"Issued digitally in compliance with statutory rent receipt duties under {escape(law['statute'])}. "
            "Retain this receipt in your Lease Vault as primary payment proof for Rent Controller or tribunal proceedings.",
            styles["small"],
        )
    )
    return _render_pdf(story, title)


# ---------------------------------------------------------------------------
# Template 6: Security Deposit Settlement Statement PDF (Phase 6 / Module 7)
# ---------------------------------------------------------------------------
def generate_security_settlement_pdf(
    *,
    settlement_id: str,
    lease_id: str,
    jurisdiction: str,
    status_label: str,
    held_deposit: float,
    unpaid_rent_deduction: float,
    utility_dues_deduction: float,
    maintenance_deduction: float,
    maintenance_items: list[dict[str, Any]],
    other_deductions: list[dict[str, Any]],
    total_deductions: float,
    net_refundable: float,
    shortfall_amount: float,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
) -> bytes:
    """Generate a formal Security Deposit Settlement Statement PDF with itemized accounting."""
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    title = "Security Deposit Settlement Statement"
    prop_location = _format_premises_location(prop)

    story: list[Any] = [
        Paragraph("RENTILLECT — MOVE-OUT SECURITY SETTLEMENT STATEMENT", styles["brand"]),
        Paragraph(title, styles["title"]),
        Paragraph(
            f"Statement Ref: {escape(settlement_id[:8].upper())}  |  Lease Ref: {escape(lease_id[:8].upper())}  |  "
            f"Status: {escape(status_label.title())}  |  Date: {_format_date(date.today())}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
        _kv_table(
            [
                ("Premises", f"{_safe(prop.get('title'))}, {_safe(prop_location)}"),
                ("Governing Statute", escape(law["statute"])),
                ("Landlord", f"{_safe(landlord.get('full_name'))} — CNIC {_safe(landlord.get('cnic'))}"),
                ("Tenant", f"{_safe(tenant.get('full_name'))} — CNIC {_safe(tenant.get('cnic'))}"),
            ],
            styles,
        ),
        Paragraph("1. Deposit Reconciliation Ledger", styles["section"]),
    ]

    ledger_rows: list[list[Any]] = [
        [
            Paragraph("<b>Line Item</b>", styles["small"]),
            Paragraph("<b>Category</b>", styles["small"]),
            Paragraph("<b>Amount (PKR)</b>", styles["small"]),
        ],
        [
            Paragraph("Refundable Security Deposit Held", styles["body"]),
            Paragraph("Credit", styles["small"]),
            Paragraph(f"<b>{_format_pkr(held_deposit)}</b>", styles["body"]),
        ],
        [
            Paragraph("Less: Unpaid / Overdue Rent", styles["body"]),
            Paragraph("Rent Ledger", styles["small"]),
            Paragraph(f"- {_format_pkr(unpaid_rent_deduction)}", styles["body"]),
        ],
        [
            Paragraph("Less: Pending Utility Dues (Move-Out Handover)", styles["body"]),
            Paragraph("Utility Handover", styles["small"]),
            Paragraph(f"- {_format_pkr(utility_dues_deduction)}", styles["body"]),
        ],
        [
            Paragraph("Less: Tenant-Liable Completed Repairs", styles["body"]),
            Paragraph("Maintenance", styles["small"]),
            Paragraph(f"- {_format_pkr(maintenance_deduction)}", styles["body"]),
        ],
    ]

    for item in other_deductions:
        ledger_rows.append(
            [
                Paragraph(f"Less: {_safe(item.get('reason'), 'Other deduction')}", styles["body"]),
                Paragraph("Itemized", styles["small"]),
                Paragraph(f"- {_format_pkr(item.get('amount', 0))}", styles["body"]),
            ]
        )

    ledger_rows.extend(
        [
            [
                Paragraph("<b>Total Verified Deductions</b>", styles["body"]),
                Paragraph("Subtotal", styles["small"]),
                Paragraph(f"<b>{_format_pkr(total_deductions)}</b>", styles["body"]),
            ],
            [
                Paragraph("<b>NET REFUNDABLE TO TENANT</b>", styles["body"]),
                Paragraph("Final Payout", styles["small"]),
                Paragraph(f"<b>{_format_pkr(net_refundable)}</b>", styles["body"]),
            ],
        ]
    )

    ledger_table = Table(ledger_rows, colWidths=[96 * mm, 36 * mm, 42 * mm])
    ledger_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                ("BACKGROUND", (0, -1), (-1, -1), LIMESTONE_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                ("LINEABOVE", (0, -1), (-1, -1), 1.2, CHINAR_FOREST),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(ledger_table)

    if shortfall_amount > 0:
        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                f"Notice: Total verified deductions ({_format_pkr(total_deductions)}) exceed the held security deposit "
                f"({_format_pkr(held_deposit)}). Net refundable payout is clamped at PKR 0, leaving an uncovered "
                f"balance of {_format_pkr(shortfall_amount)} subject to mutual settlement.",
                styles["amber"],
            )
        )

    if maintenance_items:
        story.append(Paragraph("2. Synced Tenant-Liable Maintenance Breakdown", styles["section"]))
        m_rows: list[list[Any]] = [
            [
                Paragraph("<b>Ticket Ref</b>", styles["small"]),
                Paragraph("<b>Repair Description</b>", styles["small"]),
                Paragraph("<b>Actual Cost</b>", styles["small"]),
            ]
        ]
        for mt in maintenance_items:
            tid = str(mt.get("ticket_id", ""))[:8].upper()
            m_rows.append(
                [
                    Paragraph(escape(tid), styles["small"]),
                    Paragraph(_safe(mt.get("description")), styles["body"]),
                    Paragraph(_format_pkr(mt.get("actual_cost", 0)), styles["body"]),
                ]
            )
        m_table = Table(m_rows, colWidths=[28 * mm, 108 * mm, 38 * mm])
        m_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(m_table)

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Both parties may review and confirm this statement in Rentillect. Any unresolved disagreement regarding "
            "deductions may be escalated directly to Platform Mediation with this statement attached.",
            styles["small"],
        )
    )
    return _render_pdf(story, title)


# ---------------------------------------------------------------------------
# Template 7: Chronological Tenancy & Dispute Evidence Dossier PDF (Phase 7 / M9)
# ---------------------------------------------------------------------------
def generate_dispute_evidence_pdf(
    *,
    room_id: str,
    lease: dict[str, Any] | None,
    jurisdiction: str,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    compliance_steps: list[dict[str, Any]],
    rent_payments: list[dict[str, Any]],
    maintenance_tickets: list[dict[str, Any]],
    chat_messages: list[dict[str, Any]],
    compiled_at: str,
) -> bytes:
    """Compile an authoritative Chronological Tenancy & Dispute Evidence PDF.

    Combines Lease summary, Jurisdiction Compliance Checklist status, Rent Payment
    ledger, Maintenance ticket history, and Timestamped Chat archive into one
    tamper-evident mediation dossier for Rentillect Admin or Rent Controller review.
    """
    styles = _build_styles()
    law = _law_meta(jurisdiction)
    title = "Chronological Tenancy & Dispute Evidence Dossier"
    prop_location = _format_premises_location(prop)
    lease_ref = str(lease["id"])[:8].upper() if lease and lease.get("id") else "PRE-LEASE"

    story: list[Any] = [
        Paragraph("RENTILLECT — CHRONOLOGICAL TENANCY & DISPUTE EVIDENCE DOSSIER", styles["brand"]),
        Paragraph(title, styles["title"]),
        Paragraph(
            f"Room Ref: {escape(room_id[:8].upper())}  |  Lease Ref: {escape(lease_ref)}  |  "
            f"Compiled: {_format_date(compiled_at)}  |  Governing Statute: {escape(law['statute'])}",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=CHINAR_FOREST, spaceAfter=8),
    ]

    # 1. Lease Summary & Contracting Parties
    story.append(Paragraph("1. Tenancy & Contracting Parties Summary", styles["section"]))
    summary_rows: list[tuple[str, str]] = [
        ("Premises", f"{_safe(prop.get('title'))} — {_safe(prop_location)}"),
        ("Legal Jurisdiction", f"{escape(jurisdiction.upper())} ({escape(law['statute'])})"),
        (
            "Landlord",
            f"{_safe(landlord.get('full_name'))} | CNIC: {_safe(landlord.get('cnic'))} | Phone: {_safe(landlord.get('phone'))}",
        ),
        (
            "Tenant",
            f"{_safe(tenant.get('full_name'))} | CNIC: {_safe(tenant.get('cnic'))} | Phone: {_safe(tenant.get('phone'))}",
        ),
    ]
    if lease:
        summary_rows.extend(
            [
                ("Lease Status & Term", f"{_safe(str(lease.get('status', '')).title())} ({_format_date(lease.get('start_date'))} to {_format_date(lease.get('end_date'))})"),
                (
                    "Monthly Rent / Security",
                    f"{_format_pkr(lease.get('monthly_rent'))} / mo  |  Held Deposit: {_format_pkr(lease.get('security_deposit'))}",
                ),
            ]
        )
    else:
        summary_rows.append(("Lease Status", "No executed lease linked yet (Pre-lease inquiry thread)"))
    story.append(_kv_table(summary_rows, styles))

    # 2. Compliance Checklist Status
    story.append(Paragraph("2. Statutory Compliance Checklist Status", styles["section"]))
    if compliance_steps:
        comp_rows: list[list[Any]] = [
            [
                Paragraph("<b>Statutory Step</b>", styles["small"]),
                Paragraph("<b>Legal Reference</b>", styles["small"]),
                Paragraph("<b>Status</b>", styles["small"]),
            ]
        ]
        for step in compliance_steps:
            done_text = (
                f"Completed ({_format_date(step.get('completed_at'))})"
                if step.get("is_completed")
                else "Pending"
            )
            comp_rows.append(
                [
                    Paragraph(_safe(step.get("title")), styles["body"]),
                    Paragraph(_safe(step.get("legal_reference"), "Statutory requirement"), styles["small"]),
                    Paragraph(escape(done_text), styles["small"]),
                ]
            )
        comp_table = Table(comp_rows, colWidths=[66 * mm, 72 * mm, 36 * mm])
        comp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(comp_table)
    else:
        story.append(Paragraph("No statutory compliance checklist records are linked to this thread.", styles["small"]))

    # 3. Rent Payment Ledger
    story.append(Paragraph("3. Rent Payment Ledger", styles["section"]))
    if rent_payments:
        pay_rows: list[list[Any]] = [
            [
                Paragraph("<b>Period</b>", styles["small"]),
                Paragraph("<b>Amount</b>", styles["small"]),
                Paragraph("<b>Channel / Ref</b>", styles["small"]),
                Paragraph("<b>Status</b>", styles["small"]),
            ]
        ]
        for p in rent_payments:
            period_str = f"{int(p.get('period_month') or 1):02d}/{p.get('period_year')}"
            channel = PAYMENT_METHOD_LABELS.get(str(p.get("payment_method") or ""), "—")
            ref = str(p.get("transaction_ref") or "—")
            pay_rows.append(
                [
                    Paragraph(escape(period_str), styles["small"]),
                    Paragraph(_format_pkr(p.get("amount")), styles["body"]),
                    Paragraph(f"{escape(channel)} ({escape(ref)})", styles["small"]),
                    Paragraph(escape(str(p.get("status", "unpaid")).replace("_", " ").title()), styles["small"]),
                ]
            )
        pay_table = Table(pay_rows, colWidths=[26 * mm, 36 * mm, 74 * mm, 38 * mm])
        pay_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(pay_table)
    else:
        story.append(Paragraph("No scheduled monthly rent ledger entries recorded yet.", styles["small"]))

    # 4. Maintenance & Repair Log
    story.append(Paragraph("4. Maintenance & Repair Ticket Log", styles["section"]))
    if maintenance_tickets:
        mt_rows: list[list[Any]] = [
            [
                Paragraph("<b>Category / Liability</b>", styles["small"]),
                Paragraph("<b>Complaint & Reasoning</b>", styles["small"]),
                Paragraph("<b>Status / Cost</b>", styles["small"]),
            ]
        ]
        for t in maintenance_tickets:
            cat = str(t.get("category") or "general").replace("_", " ").title()
            resp = str(t.get("responsibility") or "pending").title()
            cost_str = (
                _format_pkr(t.get("actual_cost"))
                if t.get("actual_cost") is not None
                else "Pending"
            )
            deduct_note = " (Deduct from security)" if t.get("deduct_from_security") else ""
            mt_rows.append(
                [
                    Paragraph(f"<b>{escape(cat)}</b><br/>{escape(resp)} liable", styles["small"]),
                    Paragraph(_safe(t.get("description")), styles["body"]),
                    Paragraph(
                        f"{escape(str(t.get('status', '')).replace('_', ' ').title())}<br/>{escape(cost_str)}{escape(deduct_note)}",
                        styles["small"],
                    ),
                ]
            )
        mt_table = Table(mt_rows, colWidths=[40 * mm, 92 * mm, 42 * mm])
        mt_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(mt_table)
    else:
        story.append(Paragraph("No maintenance tickets recorded for this tenancy.", styles["small"]))

    # 5. Timestamped Chat Archive
    story.append(Paragraph("5. Timestamped Communication & Event Log", styles["section"]))
    if chat_messages:
        msg_rows: list[list[Any]] = [
            [
                Paragraph("<b>Timestamp (UTC)</b>", styles["small"]),
                Paragraph("<b>Sender & Type</b>", styles["small"]),
                Paragraph("<b>Message / Structured Event</b>", styles["small"]),
            ]
        ]
        for m in chat_messages[-150:]:
            ts = str(m.get("created_at") or "")[:19].replace("T", " ")
            sender_name = str(m.get("sender_name") or "Participant")
            m_type = str(m.get("message_type") or "text").replace("_", " ").title()
            body = str(m.get("content") or "")
            if m.get("attachment_tag"):
                body = f"{body} [Attachment: {m['attachment_tag']}]".strip()
            msg_rows.append(
                [
                    Paragraph(escape(ts or "—"), styles["small"]),
                    Paragraph(f"<b>{escape(sender_name)}</b><br/>{escape(m_type)}", styles["small"]),
                    Paragraph(_safe(body, "(Attachment only)"), styles["body"]),
                ]
            )
        msg_table = Table(msg_rows, colWidths=[34 * mm, 40 * mm, 100 * mm])
        msg_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIMESTONE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_MIST),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(msg_table)
    else:
        story.append(Paragraph("No chat messages recorded in this room.", styles["small"]))

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Certification: This chronological dossier was compiled directly from Rentillect's verified tenancy records "
            "for dispute mediation or Rent Controller submission under the Electronic Transactions Ordinance, 2002.",
            styles["small"],
        )
    )
    return _render_pdf(story, title)
