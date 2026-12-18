"""
Rentillect — Seed 003: Demo Personas, Multi-Jurisdiction Tenancies & 50 Listings (Phase 8C+)

Idempotently seeds the complete viva/demo environment in Supabase + Cloudinary + Modal:
  1. 3 Public Demo Personas + 3 Background Counterparty Profiles + Preserved Admin:
       - landlord@demo.rentillect.pk  (Chaudhry Tariq Mehmood — 30 listings, active ICT F-10/3
                                       lease, flagged Cantt draft lease with illegal clauses,
                                       and 2 competing applicants on Rawalpindi Cantt)
       - tenant@demo.rentillect.pk    (Amina Siddiqui — active ICT F-10/3 lease with pre-cached
                                       Smart Lease AI, bilingual Q&A, receipts, repairs & chat)
       - dual@demo.rentillect.pk      (Hamza Javed Qureshi — 20 listings, active Month-11
                                       expiring Punjab/Lahore lease ready for Settlement/Renewal,
                                       1 incoming applicant, + Tenant-side Cantt application)
       - admin@rentillect.pk          (Admin only — verified/preserved, never exposed on /login,
                                       with 3 realistic disputes: open, under_mediation, resolved)
  2. 50 Realistic Pakistani Listings covering ALL 45 seeded areas across all 6 cities
     and all 6 legal jurisdictions (`islamabad`, `punjab`, `sindh`, `kpk`, `balochistan`, `cantonment`),
     backed by a curated ~18-image Cloudinary photo bank under `rentillect-demo/`.
  3. 3 Contrasting Multi-Jurisdiction Tenancies with Pre-Cached Smart Lease AI:
       - Islamabad ICT (IRRO 2001): Active Month-3 lease (92/100 Compliant + bilingual Q&A)
       - Lahore Cantt (Cantonments Act 1963): Flagged Draft lease (52/100 High Risk catching 3 illegal clauses)
       - Lahore Gulberg (PRPA 2009): Expiring Month-11 lease (88/100 + Move-Out Handover + Settlement draft)

Usage:
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe database\\seeds\\003_demo_accounts_and_listings.py
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe database\\seeds\\003_demo_accounts_and_listings.py --reset
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cv2
import numpy as np
from dateutil.relativedelta import relativedelta
from dotenv import load_dotenv
from supabase import Client, create_client

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from specimen_docs import (  # noqa: E402
    render_raast_slip_png,
    render_smart_id_back_png,
    render_smart_id_front_png,
)

from app.models.lease_ai import (  # noqa: E402
    AuditFinding,
    LeaseComplianceAudit,
    QACitation,
    ThreePillarSummary,
)
from app.services.application_service import calculate_advisory_fit_score  # noqa: E402
from app.services.compliance_service import seed_compliance_checklist  # noqa: E402
from app.services.pdf_generator import (  # noqa: E402
    generate_dispute_evidence_pdf,
    generate_lease_draft_pdf,
    generate_rent_receipt_pdf,
)
from app.services.pdf_ingestor import ingest_lease_pdf  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Demo Personas Specification (matches frontend/src/lib/demoAccounts.ts)
# ---------------------------------------------------------------------------
DEMO_USERS: list[dict[str, Any]] = [
    {
        "key": "landlord",
        "email": "landlord@demo.rentillect.pk",
        "password": "DemoLandlord#2026",
        "roles": ["landlord"],
        "profile": {
            "full_name": "Chaudhry Tariq Mehmood",
            "father_or_husband_name": "Chaudhry Abdul Hameed",
            "phone": "+923005112233",
            "cnic": "61101-4829103-1",
            "permanent_address": "House 18-B, Street 24, Sector F-10/3, Islamabad",
            "bank_name": "Meezan Bank Limited",
            "iban": "PK36MEZN0002140104928172",
            "account_status": "active",
        },
    },
    {
        "key": "tenant",
        "email": "tenant@demo.rentillect.pk",
        "password": "DemoTenant#2026",
        "roles": ["tenant"],
        "profile": {
            "full_name": "Amina Siddiqui",
            "father_or_husband_name": "Javed Iqbal Siddiqui",
            "phone": "+923215446677",
            "cnic": "37405-7192845-2",
            "permanent_address": "House 42, Lane 6, Chaklala Scheme III, Rawalpindi",
            "bank_name": "Standard Chartered Pakistan",
            "iban": "PK74SCBL0000001123456702",
            "account_status": "active",
        },
    },
    {
        "key": "dual",
        "email": "dual@demo.rentillect.pk",
        "password": "DemoDual#2026",
        "roles": ["landlord", "tenant"],
        "profile": {
            "full_name": "Hamza Javed Qureshi",
            "father_or_husband_name": "Javed Akhtar Qureshi",
            "phone": "+923335778899",
            "cnic": "35202-6381920-5",
            "permanent_address": "House 14-C, Block K, Gulberg II, Lahore",
            "bank_name": "Habib Bank Limited (HBL)",
            "iban": "PK48HABB0009127900451203",
            "account_status": "active",
        },
    },
]

SHOWCASE_PROPERTY_TITLE = "10 Marla Modern Upper Portion — Sector F-10/3, Islamabad"
PENDING_APP_PROPERTY_TITLE = "1 Kanal Independent Lower Portion — Rawalpindi Cantt"
DUAL_LEASE_PROPERTY_TITLE = "10 Marla Designer Upper Portion — Gulberg III, Lahore"
FLAGGED_CANTT_PROPERTY_TITLE = "1 Kanal Brand-New Upper Portion — DHA Phase 5, Lahore Cantt"

# Non-public background counterparties used to populate competing applicants,
# the flagged Cantonment draft lease, and Dual-Role's Month-11 Lahore tenancy.
# Never exposed on `/login`.
BACKGROUND_COUNTERPARTIES: list[dict[str, Any]] = [
    {
        "key": "bg_bilal",
        "email": "bilal.ahmed@seed.rentillect.pk",
        "password": "SeedCounterparty#2026",
        "roles": ["tenant"],
        "profile": {
            "full_name": "Bilal Ahmed Khan",
            "father_or_husband_name": "Tariq Mahmood Khan",
            "phone": "+923014455889",
            "cnic": "35201-8492013-7",
            "permanent_address": "House 9-A, Model Town Extension, Lahore",
            "bank_name": "United Bank Limited (UBL)",
            "iban": "PK52UNIL0109000248190312",
            "account_status": "active",
        },
    },
    {
        "key": "bg_zainab",
        "email": "zainab.farooq@seed.rentillect.pk",
        "password": "SeedCounterparty#2026",
        "roles": ["tenant"],
        "profile": {
            "full_name": "Zainab Farooq Malik",
            "father_or_husband_name": "Farooq Ahmed Malik",
            "phone": "+923228811440",
            "cnic": "35202-9104827-4",
            "permanent_address": "House 27, Block H, Johar Town, Lahore",
            "bank_name": "Bank Alfalah Limited",
            "iban": "PK29ALFH0028001007812345",
            "account_status": "active",
        },
    },
    {
        "key": "bg_saad",
        "email": "saad.mahmood@seed.rentillect.pk",
        "password": "SeedCounterparty#2026",
        "roles": ["tenant"],
        "profile": {
            "full_name": "Saad Mahmood Butt",
            "father_or_husband_name": "Mahmood-ul-Hassan Butt",
            "phone": "+923455901122",
            "cnic": "37405-4421908-3",
            "permanent_address": "Street 11, Satellite Town, Rawalpindi",
            "bank_name": "Faysal Bank Limited",
            "iban": "PK61FAYS3014301000089124",
            "account_status": "active",
        },
    },
    {
        "key": "bg_sadia",
        "email": "sadia.nawaz@seed.rentillect.pk",
        "password": "SeedCounterparty#2026",
        "roles": ["tenant"],
        "profile": {
            "full_name": "Dr. Sadia Nawaz",
            "father_or_husband_name": "Muhammad Nawaz Chaudhry",
            "phone": "+923345109988",
            "cnic": "61101-7723410-8",
            "permanent_address": "House 61, Street 9, Sector G-10/4, Islamabad",
            "bank_name": "MCB Bank Limited",
            "iban": "PK88MUCB0112000456712309",
            "account_status": "active",
        },
    },
]

# Curated royalty-free Unsplash residential & interior URLs mirrored into Cloudinary
# once under `rentillect-demo/*` so every listing loads fast over Cloudinary CDN.
CURATED_PHOTO_SOURCES: dict[str, list[tuple[str, str]]] = {
    "full_house": [
        ("rentillect-demo/house-01", "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/house-02", "https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/house-03", "https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=1400&q=80"),
    ],
    "upper_portion": [
        ("rentillect-demo/upper-01", "https://images.unsplash.com/photo-1600566753376-12c8ab7fb75b?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/upper-02", "https://images.unsplash.com/photo-1600585154526-990dced4db0d?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/upper-03", "https://images.unsplash.com/photo-1613490493576-7fde63acd811?auto=format&fit=crop&w=1400&q=80"),
    ],
    "lower_portion": [
        ("rentillect-demo/lower-01", "https://images.unsplash.com/photo-1600047509807-ba8f99d2cdde?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/lower-02", "https://images.unsplash.com/photo-1600585152220-90363fe7e115?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/lower-03", "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=1400&q=80"),
    ],
    "apartment": [
        ("rentillect-demo/apt-01", "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/apt-02", "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/apt-03", "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1400&q=80"),
    ],
    "annex": [
        ("rentillect-demo/annex-01", "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/annex-02", "https://images.unsplash.com/photo-1554995207-c18c203602cb?auto=format&fit=crop&w=1400&q=80"),
    ],
    "hostel_room": [
        ("rentillect-demo/hostel-01", "https://images.unsplash.com/photo-1595526114035-0d45ed16cfbf?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/hostel-02", "https://images.unsplash.com/photo-1540518614846-7eded433c457?auto=format&fit=crop&w=1400&q=80"),
    ],
    "commercial": [
        ("rentillect-demo/comm-01", "https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=1400&q=80"),
        ("rentillect-demo/comm-02", "https://images.unsplash.com/photo-1497366811353-6870744d04b2?auto=format&fit=crop&w=1400&q=80"),
    ],
}

# 5 extra high-traffic sector specs to bring 45 seeded areas -> exactly 50 listings
EXTRA_HIGH_TRAFFIC_SPECS: list[dict[str, Any]] = [
    {
        "city": "Islamabad",
        "area": "F-7",
        "title": "1 Kanal Renovated Executive House — Sector F-7/2, Islamabad",
        "property_type": "full_house",
        "area_size": 1,
        "area_unit": "kanal",
        "rent_amount": 385000,
        "bedrooms": 5,
        "bathrooms": 6,
        "is_furnished": True,
        "furnishing_status": "furnished",
        "govt_hiring_mode": "not_eligible",
        "view_count": 312,
        "occupancy_preference": "family_only",
        "electricity_meter": "separate",
        "gas_meter": "separate",
        "amenities": ["ups_solar", "parking", "servant_quarter", "lawn", "cctv"],
        "owner_key": "landlord",
    },
    {
        "city": "Islamabad",
        "area": "E-11",
        "title": "2-Bed Margalla View Serviced Apartment — E-11/3, Islamabad",
        "property_type": "apartment",
        "area_size": 1350,
        "area_unit": "sq_ft",
        "rent_amount": 82000,
        "bedrooms": 2,
        "bathrooms": 2,
        "is_furnished": False,
        "furnishing_status": "semi_furnished",
        "govt_hiring_mode": "accepted",
        "govt_hiring_bps_min": 16,
        "govt_hiring_bps_max": 20,
        "govt_hiring_notes": "Accepts Federal Govt Hiring (PIMS / FDE / AGPR direct credit) as well as private tenants.",
        "view_count": 295,
        "occupancy_preference": "any",
        "electricity_meter": "separate",
        "gas_meter": "lpg_cylinder",
        "amenities": ["elevator", "backup_generator", "parking", "security_24_7"],
        "owner_key": "dual",
    },
    {
        "city": "Rawalpindi",
        "area": "Rawalpindi Cantt",
        "title": "10 Marla Corner Family House near Peshawar Road — Rawalpindi Cantt",
        "property_type": "full_house",
        "area_size": 10,
        "area_unit": "marla",
        "rent_amount": 135000,
        "bedrooms": 4,
        "bathrooms": 4,
        "is_furnished": False,
        "furnishing_status": "semi_furnished",
        "govt_hiring_mode": "only",
        "govt_hiring_bps_min": 17,
        "govt_hiring_bps_max": 21,
        "govt_hiring_notes": "Govt Hiring Only — Federal / Provincial officers (BPS 17–21) via AGPR direct bank credit.",
        "view_count": 230,
        "occupancy_preference": "family_only",
        "electricity_meter": "separate",
        "gas_meter": "separate",
        "amenities": ["sweet_water", "parking", "ups_solar", "terrace"],
        "owner_key": "dual",
    },
    {
        "city": "Lahore",
        "area": "DHA Phase 1-6 (Cantt Board)",
        "title": "1 Kanal Brand-New Upper Portion — DHA Phase 5, Lahore Cantt",
        "property_type": "upper_portion",
        "area_size": 1,
        "area_unit": "kanal",
        "rent_amount": 165000,
        "bedrooms": 3,
        "bathrooms": 4,
        "is_furnished": False,
        "furnishing_status": "unfurnished",
        "govt_hiring_mode": "not_eligible",
        "view_count": 274,
        "occupancy_preference": "family_only",
        "electricity_meter": "separate",
        "gas_meter": "separate",
        "amenities": ["ups_solar", "parking", "servant_quarter", "security_24_7"],
        "owner_key": "landlord",
    },
    {
        "city": "Karachi",
        "area": "Clifton Cantt",
        "title": "3-Bed Sea-Breeze Luxury Flat — Block 2 Clifton Cantt, Karachi",
        "property_type": "apartment",
        "area_size": 2100,
        "area_unit": "sq_ft",
        "rent_amount": 195000,
        "bedrooms": 3,
        "bathrooms": 3,
        "is_furnished": True,
        "furnishing_status": "furnished",
        "govt_hiring_mode": "not_eligible",
        "view_count": 289,
        "occupancy_preference": "family_only",
        "electricity_meter": "separate",
        "gas_meter": "separate",
        "amenities": ["elevator", "backup_generator", "sweet_water", "parking", "security_24_7"],
        "owner_key": "dual",
    },
]


def load_env() -> None:
    env_path = ROOT_DIR / "backend" / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def get_client() -> Client:
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        raise SystemExit("ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in backend/.env")
    return create_client(url, key)


def configure_cloudinary() -> None:
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "").strip(),
        api_key=os.getenv("CLOUDINARY_API_KEY", "").strip(),
        api_secret=os.getenv("CLOUDINARY_API_SECRET", "").strip(),
        secure=True,
    )


def ensure_cloudinary_photo_bank() -> dict[str, list[dict[str, str]]]:
    """Ensure curated property images exist in Cloudinary under `rentillect-demo/`."""
    configure_cloudinary()
    bank: dict[str, list[dict[str, str]]] = {}

    # Fetch existing assets in `rentillect-demo/` in a single API call
    existing_map: dict[str, str] = {}
    try:
        res = cloudinary.api.resources(
            type="upload",
            prefix="rentillect-demo/",
            max_results=100,
        )
        for item in res.get("resources", []):
            existing_map[item["public_id"]] = item["secure_url"]
    except Exception as exc:
        print(f"  [warn] Could not list existing Cloudinary folder: {exc}")

    fallback_urls: list[dict[str, str]] = []
    for ptype, entries in CURATED_PHOTO_SOURCES.items():
        bank[ptype] = []
        for public_id, source_url in entries:
            if public_id in existing_map:
                entry = {"public_id": public_id, "url": existing_map[public_id]}
                bank[ptype].append(entry)
                fallback_urls.append(entry)
                continue
            try:
                uploaded = cloudinary.uploader.upload(
                    source_url,
                    public_id=public_id,
                    overwrite=False,
                    resource_type="image",
                    format="webp",
                    transformation=[{"width": 1280, "crop": "limit", "quality": "auto"}],
                )
                entry = {
                    "public_id": uploaded["public_id"],
                    "url": uploaded["secure_url"],
                }
                bank[ptype].append(entry)
                fallback_urls.append(entry)
                print(f"  [cloudinary] Uploaded {public_id}")
            except Exception as exc:
                print(f"  [warn] Failed to upload {public_id} ({exc}); will use fallback")

    # Guarantee every property type has at least 2 photos
    for ptype, items in bank.items():
        if not items and fallback_urls:
            bank[ptype] = fallback_urls[:2]
        elif len(items) == 1 and len(fallback_urls) >= 2:
            extra = next((f for f in fallback_urls if f["public_id"] != items[0]["public_id"]), fallback_urls[0])
            bank[ptype].append(extra)

    return bank


def ensure_admin_account(sb: Client) -> str:
    """Verify/preserve the platform Admin account without touching its password."""
    admin_email = os.getenv("ADMIN_EMAIL", "admin@rentillect.pk")
    admin_password = os.getenv("ADMIN_PASSWORD", "RentillectAdmin#2026")
    admin_name = os.getenv("ADMIN_FULL_NAME", "Rentillect Platform Admin")

    existing_users = sb.auth.admin.list_users()
    admin_user = next((u for u in existing_users if u.email == admin_email), None)
    if admin_user is None:
        created = sb.auth.admin.create_user(
            {
                "email": admin_email,
                "password": admin_password,
                "email_confirm": True,
                "user_metadata": {"full_name": admin_name},
            }
        )
        admin_id = created.user.id
        print(f"  [admin] Created {admin_email} ({admin_id})")
    else:
        admin_id = admin_user.id

    sb.table("profiles").upsert(
        {
            "id": admin_id,
            "full_name": admin_name,
            "phone": "+923000000001",
            "account_status": "active",
        }
    ).execute()
    sb.table("user_roles").upsert(
        {"user_id": admin_id, "role": "admin"},
        on_conflict="user_id,role",
    ).execute()
    return admin_id


def ensure_demo_users(sb: Client) -> dict[str, dict[str, Any]]:
    """Idempotently create/update the 3 public demo personas + background counterparties."""
    existing_users = sb.auth.admin.list_users()
    by_email = {u.email: u for u in existing_users if u.email}

    users_out: dict[str, dict[str, Any]] = {}
    for spec in [*DEMO_USERS, *BACKGROUND_COUNTERPARTIES]:
        email = spec["email"]
        existing = by_email.get(email)
        if existing is None:
            created = sb.auth.admin.create_user(
                {
                    "email": email,
                    "password": spec["password"],
                    "email_confirm": True,
                    "user_metadata": {"full_name": spec["profile"]["full_name"]},
                }
            )
            uid = created.user.id
            print(f"  [auth] Created seed user {email} ({uid})")
        else:
            uid = existing.id
            # Keep demo password deterministic so 1-click /login always succeeds
            sb.auth.admin.update_user_by_id(
                uid,
                {"password": spec["password"], "email_confirm": True},
            )

        # Ensure CNIC uniqueness does not collide with stale non-demo rows
        profile_row = {"id": uid, **spec["profile"]}
        sb.table("profiles").upsert(profile_row).execute()

        # Sync exact roles so pure Landlord/Tenant stay single-role and Dual stays dual-role
        sb.table("user_roles").delete().eq("user_id", uid).execute()
        sb.table("user_roles").insert(
            [{"user_id": uid, "role": role} for role in spec["roles"]]
        ).execute()

        users_out[spec["key"]] = {
            "id": uid,
            "email": email,
            **profile_row,
            "roles": spec["roles"],
        }
    return users_out


def reset_demo_records(sb: Client, demo_user_ids: list[str]) -> None:
    """Cleanly delete all data owned by or involving the 3 demo personas."""
    if not demo_user_ids:
        return
    print("  [reset] Cleaning existing demo properties, leases, chats & disputes...")

    # Collect demo property & lease IDs first
    props_res = sb.table("properties").select("id").in_("owner_id", demo_user_ids).execute()
    prop_ids = [r["id"] for r in (props_res.data or [])]

    leases_res = (
        sb.table("leases")
        .select("id")
        .or_(
            ",".join(
                [f"landlord_id.eq.{uid}" for uid in demo_user_ids]
                + [f"tenant_id.eq.{uid}" for uid in demo_user_ids]
            )
        )
        .execute()
    )
    lease_ids = [r["id"] for r in (leases_res.data or [])]

    # Delete property reviews written by demo/background users
    try:
        sb.table("property_reviews").delete().in_("reviewer_id", demo_user_ids).execute()
    except Exception:
        pass

    # Delete disputes raised by or against demo users
    sb.table("disputes").delete().in_("raised_by", demo_user_ids).execute()
    sb.table("disputes").delete().in_("against_user_id", demo_user_ids).execute()

    # Delete chat rooms involving demo users (cascades chat_messages)
    sb.table("chat_rooms").delete().in_("landlord_id", demo_user_ids).execute()
    sb.table("chat_rooms").delete().in_("tenant_id", demo_user_ids).execute()

    # Delete leases (cascades compliance_checklists, vault_documents, lease_clauses,
    # lease_ai_analyses, lease_qa_messages, rent_payments, utility_handovers,
    # security_settlements, maintenance_tickets)
    if lease_ids:
        # Clear parent_lease_id self-references first if any renewal was tested
        sb.table("leases").update({"parent_lease_id": None}).in_("id", lease_ids).execute()
        sb.table("leases").delete().in_("id", lease_ids).execute()

    # Delete applications by demo users or on demo properties (cascades tenant_verifications)
    sb.table("applications").delete().in_("applicant_id", demo_user_ids).execute()
    if prop_ids:
        sb.table("applications").delete().in_("property_id", prop_ids).execute()
        sb.table("properties").delete().in_("id", prop_ids).execute()

    print(f"  [reset] Removed {len(prop_ids)} demo properties and {len(lease_ids)} demo leases.")


def _make_sample_document_png(title: str, lines: list[str], *, blurry: bool = False) -> bytes:
    """Render a Civic Navy PNG document image (optionally blurred to demo OpenCV quality warnings)."""
    img = np.full((640, 1000, 3), 246, dtype=np.uint8)
    # Deep Civic Navy header bar (BGR for #13213C) + Burnished Brass accent rule (BGR for #B4690E)
    cv2.rectangle(img, (0, 0), (1000, 96), (60, 33, 19), -1)
    cv2.rectangle(img, (0, 96), (1000, 102), (14, 105, 180), -1)
    cv2.rectangle(img, (24, 24), (976, 616), (210, 220, 223), 2)
    cv2.putText(img, title, (44, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (255, 255, 255), 2, cv2.LINE_AA)

    y = 162
    for line in lines:
        cv2.putText(img, line, (48, y), cv2.FONT_HERSHEY_SIMPLEX, 0.76, (42, 23, 15), 2, cv2.LINE_AA)
        y += 54

    # Add crisp grid/seal geometry to ensure high Laplacian sharpness
    stamp_color = (60, 28, 190) if blurry else (110, 118, 15)  # Crimson if flagged, Verified Jade otherwise
    stamp_text = "RE-SCAN" if blurry else "VERIFIED"
    cv2.rectangle(img, (750, 470), (945, 580), stamp_color, 2)
    cv2.putText(img, stamp_text, (775, 535), cv2.FONT_HERSHEY_SIMPLEX, 0.75, stamp_color, 2, cv2.LINE_AA)

    if blurry:
        img = cv2.GaussianBlur(img, (15, 15), 0)

    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise RuntimeError("Failed to encode sample PNG")
    return buf.tobytes()


def _upload_storage_bytes(sb: Client, bucket: str, path: str, data: bytes, content_type: str) -> None:
    """Upload or overwrite an object in a private Supabase Storage bucket."""
    sb.storage.from_(bucket).upload(
        path,
        data,
        file_options={"content-type": content_type, "upsert": "true"},
    )


def _build_area_listing_spec(
    idx: int,
    city_name: str,
    area: dict[str, Any],
    owner_key: str,
) -> dict[str, Any]:
    """Build a realistic Pakistani listing tailored to a city, sector, and jurisdiction."""
    area_name = area["name"]
    jurisdiction = area["jurisdiction"]

    # Special pinned showcase listing (F-10 Islamabad)
    if city_name == "Islamabad" and area_name == "F-10":
        return {
            "title": SHOWCASE_PROPERTY_TITLE,
            "description": (
                "Sunlit 10 Marla newly painted upper portion in Sector F-10/3 with separate entrance, "
                "independent IESCO electricity and SNGPL gas meters, covered car porch, and walking distance "
                "to F-10 Markaz and Fatima Jinnah Park (F-9)."
            ),
            "property_type": "upper_portion",
            "status": "occupied",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 115000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 2500,
            "bedrooms": 3,
            "bathrooms": 3,
            "is_furnished": False,
            "furnishing_status": "semi_furnished",
            "govt_hiring_mode": "accepted",
            "govt_hiring_bps_min": 17,
            "govt_hiring_bps_max": 20,
            "govt_hiring_notes": "Federal Estate Office / AGPR 6-month direct transfer accepted; landlord IBAN verified.",
            "view_count": 284,
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["ups_solar", "sweet_water", "parking", "terrace"],
            "street_address": "House 18-B (Upper Portion), Street 24, Sector F-10/3",
            "owner_key": "landlord",
            "is_showcase": True,
        }

    # Special pinned Cantonment listing for pending applicant & CNIC verification drawer
    if city_name == "Rawalpindi" and area_name == "Rawalpindi Cantt":
        return {
            "title": PENDING_APP_PROPERTY_TITLE,
            "description": (
                "Spacious 1 Kanal ground/lower portion in Rawalpindi Cantt governed under the "
                "Cantonments Rent Restriction Act, 1963. Features a private lawn, separate utility meters, "
                "servant quarter, and 2-car covered parking."
            ),
            "property_type": "lower_portion",
            "status": "active",
            "area_size": 1,
            "area_unit": "kanal",
            "rent_amount": 145000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 3500,
            "bedrooms": 3,
            "bathrooms": 4,
            "is_furnished": False,
            "furnishing_status": "unfurnished",
            "govt_hiring_mode": "accepted",
            "govt_hiring_bps_min": 16,
            "govt_hiring_bps_max": 20,
            "govt_hiring_notes": "Accepts Federal/Provincial Govt Hiring (AGPR direct bank credit) as well as private families.",
            "view_count": 218,
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["ups_solar", "sweet_water", "parking", "servant_quarter", "lawn"],
            "street_address": "Bungalow 12-A (Lower Portion), Tulsa Road, Rawalpindi Cantt",
            "owner_key": "landlord",
            "is_pending_app_target": True,
        }

    # Special pinned Gulberg Lahore listing for Demo Dual-Role's Month-11 Punjab tenancy
    if city_name == "Lahore" and area_name == "Gulberg":
        return {
            "title": DUAL_LEASE_PROPERTY_TITLE,
            "description": (
                "Modern 10 Marla upper portion in Gulberg III near Liberty Market, governed under the "
                "Punjab Rented Premises Act, 2009 (PRPA 2009). Separate LESCO and SNGPL meters, "
                "solar hybrid inverter, covered parking, and verified police registration."
            ),
            "property_type": "upper_portion",
            "status": "occupied",
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 110000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 2000,
            "bedrooms": 3,
            "bathrooms": 3,
            "is_furnished": False,
            "furnishing_status": "semi_furnished",
            "govt_hiring_mode": "not_eligible",
            "govt_hiring_bps_min": None,
            "govt_hiring_bps_max": None,
            "govt_hiring_notes": None,
            "view_count": 265,
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["ups_solar", "parking", "terrace", "cctv"],
            "street_address": "House 14-C (Upper Portion), Block K, Gulberg III, Lahore",
            "owner_key": "dual",
            "is_dual_lease_target": True,
        }

    # City-calibrated Pakistani property templates
    templates = [
        ("upper_portion", 10, "marla", 3, 3, False, "family_only", "separate", "separate", ["ups_solar", "parking", "terrace"]),
        ("full_house", 10, "marla", 4, 4, False, "family_only", "separate", "separate", ["ups_solar", "sweet_water", "parking", "lawn"]),
        ("apartment", 1450, "sq_ft", 2, 2, True, "any", "separate", "separate", ["elevator", "backup_generator", "parking", "security_24_7"]),
        ("lower_portion", 1, "kanal", 3, 4, False, "family_only", "separate", "separate", ["sweet_water", "parking", "servant_quarter", "lawn"]),
        ("annex", 5, "marla", 1, 1, True, "bachelors_only", "separate", "lpg_cylinder", ["ups_solar", "parking", "wifi_fiber"]),
        ("hostel_room", 320, "sq_ft", 1, 1, True, "female_only", "shared", "shared", ["ups_solar", "security_24_7", "wifi_fiber"]),
        ("commercial", 1100, "sq_ft", 1, 1, False, "any", "separate", "none", ["backup_generator", "parking", "cctv"]),
    ]
    tpl = templates[idx % len(templates)]
    ptype, size, unit, beds, baths, furnished, occ, elec, gas, amenities = tpl

    # Karachi uses Square Yards for houses/portions authentically
    if city_name == "Karachi" and unit in ("marla", "kanal"):
        if unit == "kanal":
            size, unit = 500, "sq_yards"
        else:
            size, unit = 240, "sq_yards"

    # Realistic city & type PKR monthly rent tiers
    base_by_type = {
        "full_house": 165000,
        "lower_portion": 125000,
        "upper_portion": 98000,
        "apartment": 88000,
        "annex": 52000,
        "hostel_room": 28000,
        "commercial": 140000,
    }[ptype]
    city_factor = {
        "Islamabad": 1.25,
        "Karachi": 1.15,
        "Lahore": 1.10,
        "Rawalpindi": 0.92,
        "Peshawar": 0.85,
        "Quetta": 0.80,
    }.get(city_name, 1.0)
    cantt_bonus = 1.12 if jurisdiction == "cantonment" else 1.0
    rent = int(round((base_by_type * city_factor * cantt_bonus) / 5000.0) * 5000)

    unit_label = {
        "marla": f"{int(size)} Marla",
        "kanal": f"{int(size)} Kanal",
        "sq_yards": f"{int(size)} Sq.Yd",
        "sq_ft": f"{int(size)} Sq.Ft",
    }[unit]
    type_label = {
        "upper_portion": "Upper Portion",
        "lower_portion": "Lower Portion",
        "full_house": "Independent House",
        "apartment": "Modern Apartment",
        "annex": "Independent Studio Annex",
        "hostel_room": "Executive Hostel Suite",
        "commercial": "Commercial Office Floor",
    }[ptype]
    adj = ["Well-Maintained", "Newly Renovated", "Corner", "Park-Facing", "Bright"][idx % 5]
    law_note = (
        "Cantonments Rent Restriction Act, 1963"
        if jurisdiction == "cantonment"
        else f"{jurisdiction.upper()} rental compliance regime"
    )

    furnishing_status = (
        "furnished"
        if furnished
        else ("semi_furnished" if idx % 3 == 0 and ptype != "commercial" else "unfurnished")
    )

    # Seed realistic Govt Hiring eligibility across residential houses/portions/flats
    if ptype in ("upper_portion", "lower_portion", "full_house", "apartment") and idx % 4 == 1:
        govt_hiring_mode = "only" if idx % 8 == 1 else "accepted"
        govt_hiring_bps_min = 14 if rent <= 100000 else 17
        govt_hiring_bps_max = 19 if rent <= 100000 else 21
        govt_hiring_notes = (
            "Federal/Provincial Govt Hiring (AGPR / Finance Dept direct bank payout). "
            "Ideal for civil servants, university faculty, and govt school teachers."
        )
    else:
        govt_hiring_mode = "not_eligible"
        govt_hiring_bps_min = None
        govt_hiring_bps_max = None
        govt_hiring_notes = None

    # Realistic city-weighted view counts so Society Popularity & Most Viewed feel alive
    base_views = {
        "Islamabad": 145,
        "Lahore": 130,
        "Karachi": 125,
        "Rawalpindi": 95,
        "Peshawar": 70,
        "Quetta": 55,
    }.get(city_name, 80)
    view_count = base_views + ((idx * 37) % 140)

    return {
        "title": f"{unit_label} {adj} {type_label} — {area_name}, {city_name}",
        "description": (
            f"{adj} {unit_label} {type_label.lower()} located in {area_name}, {city_name}. "
            f"Equipped with {elec} electricity and {gas.replace('_', ' ')} gas connections, "
            f"clear 11-month Kiraya Nama terms, and automated {law_note} documentation."
        ),
        "property_type": ptype,
        "status": "active",
        "area_size": size,
        "area_unit": unit,
        "rent_amount": rent,
        "security_deposit_months": 2,
        "advance_rent_months": 1,
        "society_maintenance_fee": 3000 if ptype in ("apartment", "commercial") else 1500,
        "bedrooms": beds,
        "bathrooms": baths,
        "is_furnished": furnishing_status == "furnished",
        "furnishing_status": furnishing_status,
        "govt_hiring_mode": govt_hiring_mode,
        "govt_hiring_bps_min": govt_hiring_bps_min,
        "govt_hiring_bps_max": govt_hiring_bps_max,
        "govt_hiring_notes": govt_hiring_notes,
        "view_count": view_count,
        "occupancy_preference": occ,
        "electricity_meter": elec,
        "gas_meter": gas,
        "amenities": amenities,
        "street_address": f"House/Unit {(idx * 7) % 88 + 5}, Street {(idx % 19) + 1}",
        "owner_key": owner_key,
    }


def seed_50_listings(
    sb: Client,
    users: dict[str, dict[str, Any]],
    photo_bank: dict[str, list[dict[str, str]]],
) -> tuple[dict[str, dict[str, Any]], int]:
    """Seed exactly 50 listings covering all 45 seeded areas + 5 high-traffic extras."""
    cities = sb.table("cities").select("*").order("id").execute().data or []
    areas = sb.table("areas").select("*").order("id").execute().data or []
    city_by_id = {c["id"]: c for c in cities}
    city_by_name = {c["name"]: c for c in cities}
    area_by_key = {(city_by_id[a["city_id"]]["name"], a["name"]): a for a in areas}

    assert len(cities) == 6, f"Expected 6 seeded cities, found {len(cities)}"
    assert len(areas) == 45, f"Expected 45 seeded areas, found {len(areas)}"

    specs_to_insert: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []

    # 1 listing per every single one of the 45 seeded areas
    for idx, area in enumerate(areas):
        city = city_by_id[area["city_id"]]
        owner_key = "landlord" if idx % 5 in (0, 1, 2) else "dual"
        spec = _build_area_listing_spec(idx, city["name"], area, owner_key)
        specs_to_insert.append((city, area, spec))

    # + 5 extra high-traffic sector listings -> 50 total
    for extra_idx, extra in enumerate(EXTRA_HIGH_TRAFFIC_SPECS):
        city = city_by_name[extra["city"]]
        area = area_by_key[(extra["city"], extra["area"])]
        spec = {
            **extra,
            "status": "active",
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "society_maintenance_fee": 4000,
            "street_address": f"Plot {21 + extra_idx * 4}, Main Boulevard",
            "description": (
                f"Prime {extra['title']} with verified documentation, reliable utilities, "
                f"and instant Rentillect 11-month Kiraya Nama & compliance support."
            ),
            "jitter_extra": True,
            "is_flagged_cantt_target": extra["title"] == FLAGGED_CANTT_PROPERTY_TITLE,
            "is_dual_app_target": extra["city"] == "Islamabad" and extra["area"] == "E-11",
        }
        specs_to_insert.append((city, area, spec))

    assert len(specs_to_insert) == 50, f"Expected 50 specs, got {len(specs_to_insert)}"

    pinned: dict[str, dict[str, Any]] = {}
    today = date.today()

    for idx, (city, area, spec) in enumerate(specs_to_insert):
        owner = users[spec["owner_key"]]
        # Deterministic slight coordinate offset so MapLibre pins never overlap identically
        lat_offset = (((idx * 17) % 11) - 5) * 0.0014
        lng_offset = (((idx * 23) % 11) - 5) * 0.0016
        if spec.get("jitter_extra"):
            lat_offset += 0.0045
            lng_offset -= 0.0038

        furnishing_status = spec.get("furnishing_status") or (
            "furnished" if spec.get("is_furnished") else "unfurnished"
        )
        prop_payload = {
            "owner_id": owner["id"],
            "title": spec["title"],
            "description": spec["description"],
            "property_type": spec["property_type"],
            "status": spec["status"],
            "city_id": city["id"],
            "area_id": area["id"],
            "jurisdiction": area["jurisdiction"],
            "street_address": spec["street_address"],
            "latitude": round(float(area["center_lat"]) + lat_offset, 6),
            "longitude": round(float(area["center_lng"]) + lng_offset, 6),
            "area_size": spec["area_size"],
            "area_unit": spec["area_unit"],
            "rent_amount": spec["rent_amount"],
            "security_deposit_months": spec["security_deposit_months"],
            "advance_rent_months": spec["advance_rent_months"],
            "society_maintenance_fee": spec["society_maintenance_fee"],
            "bedrooms": spec["bedrooms"],
            "bathrooms": spec["bathrooms"],
            "is_furnished": furnishing_status == "furnished",
            "furnishing_status": furnishing_status,
            "govt_hiring_mode": spec.get("govt_hiring_mode", "not_eligible"),
            "govt_hiring_bps_min": spec.get("govt_hiring_bps_min"),
            "govt_hiring_bps_max": spec.get("govt_hiring_bps_max"),
            "govt_hiring_notes": spec.get("govt_hiring_notes"),
            "view_count": int(spec.get("view_count", 95)),
            "occupancy_preference": spec["occupancy_preference"],
            "electricity_meter": spec["electricity_meter"],
            "gas_meter": spec["gas_meter"],
            "amenities": spec["amenities"],
            "available_from": (today + timedelta(days=(idx % 20))).isoformat(),
        }

        inserted = sb.table("properties").insert(prop_payload).execute().data[0]
        inserted["city_name"] = city["name"]
        inserted["area_name"] = area["name"]

        # Attach 2 curated Cloudinary images for this property type
        photos = photo_bank.get(spec["property_type"]) or next(iter(photo_bank.values()))
        # Rotate cover image across listings of same type for visual variety
        rot = idx % len(photos)
        ordered_photos = photos[rot:] + photos[:rot]
        img_rows = [
            {
                "property_id": inserted["id"],
                "cloudinary_url": photo["url"],
                "cloudinary_public_id": photo["public_id"],
                "is_cover": pos == 0,
                "display_order": pos,
            }
            for pos, photo in enumerate(ordered_photos[:2])
        ]
        sb.table("property_images").insert(img_rows).execute()

        if spec.get("is_showcase"):
            pinned["showcase"] = inserted
        if spec.get("is_pending_app_target"):
            pinned["cantt_app"] = inserted
        if spec.get("is_dual_lease_target"):
            pinned["dual_lahore"] = inserted
        if spec.get("is_flagged_cantt_target"):
            pinned["flagged_cantt"] = inserted
        if spec.get("is_dual_app_target"):
            pinned["dual_e11"] = inserted
        if (
            "female_only_demo" not in pinned
            and spec.get("owner_key") == "landlord"
            and spec.get("occupancy_preference") == "female_only"
            and spec.get("status") == "active"
        ):
            pinned["female_only_demo"] = inserted

    required_keys = {"showcase", "cantt_app", "dual_lahore", "flagged_cantt", "dual_e11"}
    missing = required_keys - set(pinned.keys())
    assert not missing, f"Missing pinned listings: {missing}"
    print("  [listings] Seeded 50 realistic Pakistani listings across all 45 areas & 6 jurisdictions.")
    return pinned, 50


def seed_pending_applicant_on_cantt(
    sb: Client,
    users: dict[str, dict[str, Any]],
    cantt_prop: dict[str, Any],
) -> None:
    """Seed 1 pending/shortlisted applicant (Demo Dual-Role) with verified CNIC docs on Demo Landlord's Cantt listing."""
    applicant = users["dual"]
    guarantors = [
        {
            "name": "Brig. (R) Nadeem Ashraf",
            "cnic": "37405-1192834-7",
            "phone": "+923005221199",
            "relation": "Maternal Uncle",
        },
        {
            "name": "Dr. Salman Raza",
            "cnic": "35202-8841209-3",
            "phone": "+923214455667",
            "relation": "Senior Colleague",
        },
    ]
    verified_cnic_stub = [
        {"document_type": "cnic_front", "status": "verified", "is_cnic_expired": False},
        {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
    ]
    cantt_score, cantt_breakdown = calculate_advisory_fit_score(
        rent_amount=float(cantt_prop["rent_amount"]),
        monthly_income=480000,
        occupancy_preference=str(cantt_prop.get("occupancy_preference") or "family_only"),
        occupancy_type="family",
        income_source="salaried",
        employer_or_institution="Systems Limited Pakistan",
        guarantors=guarantors,
        verifications=verified_cnic_stub,
        applicant_gender="male",
    )
    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": cantt_prop["id"],
                "applicant_id": applicant["id"],
                "status": "shortlisted",
                "occupancy_type": "family",
                "applicant_gender": "male",
                "household_size": 4,
                "income_source": "salaried",
                "occupation": "Principal Software Architect",
                "employer_or_institution": "Systems Limited Pakistan",
                "monthly_income": 480000,
                "move_in_date": (date.today() + timedelta(days=12)).isoformat(),
                "intended_months": 11,
                "guarantors": guarantors,
                "additional_notes": "Relocating to Rawalpindi Cantt with spouse and two school-going children.",
                "match_score": cantt_score,
                "score_breakdown": cantt_breakdown.model_dump(),
            }
        )
        .execute()
        .data[0]
    )

    # Generate realistic synthetic Smart ID (DEMO SPECIMEN) front/back images in private `verification-docs` bucket
    for doc_type, png_bytes in [
        (
            "cnic_front",
            render_smart_id_front_png(
                full_name=applicant["full_name"],
                father_name=applicant["father_or_husband_name"],
                cnic=applicant["cnic"],
                dob="14-08-1991",
                expiry="14-08-2031",
                gender="M",
            ),
        ),
        (
            "cnic_back",
            render_smart_id_back_png(
                cnic=applicant["cnic"],
                permanent_address=applicant["permanent_address"],
                district="Lahore",
                tehsil="Gulberg",
            ),
        ),
    ]:
        storage_path = f"{applicant['id']}/{app_row['id']}/{doc_type}.png"
        _upload_storage_bytes(sb, "verification-docs", storage_path, png_bytes, "image/png")
        sb.table("tenant_verifications").insert(
            {
                "application_id": app_row["id"],
                "tenant_id": applicant["id"],
                "document_type": doc_type,
                "storage_path": storage_path,
                "quality_passed": True,
                "blur_score": 412.6,
                "glare_score": 0.012,
                "quality_issues": [],
                "ocr_engine": "gemini_vision",
                "extracted_data": {
                    "full_name": applicant["full_name"],
                    "father_or_husband_name": applicant["father_or_husband_name"],
                    "cnic_number": applicant["cnic"],
                    "date_of_birth": "1991-08-14",
                    "date_of_expiry": "2031-08-14",
                    "permanent_address": applicant["permanent_address"],
                    "confidence": 0.97,
                },
                "is_cnic_expired": False,
                "extraction_confidence": 0.97,
                "cross_ref_scores": {
                    "name_ratio": 100.0,
                    "cnic_exact": 100.0,
                    "father_name_ratio": 100.0,
                    "overall": 100.0,
                },
                "status": "verified",
            }
        ).execute()

    print("  [screening] Seeded shortlisted applicant (Hamza Qureshi, verified CNIC) on Rawalpindi Cantt listing.")

    # Competing Applicant #2 on Rawalpindi Cantt: Saad Mahmood (tighter rent-to-income + blurry flagged CNIC front)
    # Demonstrates Advisory Fit Score ranking, Verification Drawer quality warnings, and Zero-Gatekeeping.
    comp_applicant = users["bg_saad"]
    comp_guarantors = [
        {
            "name": "Asif Mahmood Butt",
            "cnic": "37405-9182736-5",
            "phone": "+923005441188",
            "relation": "Elder Brother",
        }
    ]
    comp_verif_stub = [
        {"document_type": "cnic_front", "status": "flagged", "is_cnic_expired": False},
        {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
    ]
    comp_score, comp_breakdown = calculate_advisory_fit_score(
        rent_amount=float(cantt_prop["rent_amount"]),
        monthly_income=240000,
        occupancy_preference=str(cantt_prop.get("occupancy_preference") or "family_only"),
        occupancy_type="family",
        income_source="freelancer",
        employer_or_institution="Self-Employed UI/UX Consultant (Upwork)",
        guarantors=comp_guarantors,
        verifications=comp_verif_stub,
        applicant_gender="male",
    )
    comp_app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": cantt_prop["id"],
                "applicant_id": comp_applicant["id"],
                "status": "submitted",
                "occupancy_type": "family",
                "applicant_gender": "male",
                "household_size": 3,
                "income_source": "freelancer",
                "occupation": "Independent Product Designer",
                "employer_or_institution": "Self-Employed UI/UX Consultant (Upwork)",
                "monthly_income": 240000,
                "move_in_date": (date.today() + timedelta(days=18)).isoformat(),
                "intended_months": 11,
                "guarantors": comp_guarantors,
                "additional_notes": (
                    "Seeking a quiet ground portion near Peshawar Road. Can share 6-month Payoneer "
                    "bank statement and re-upload a clearer CNIC front scan if needed."
                ),
                "match_score": comp_score,
                "score_breakdown": comp_breakdown.model_dump(),
            }
        )
        .execute()
        .data[0]
    )

    # Flagged blurry/glared Smart ID front + crisp Verified Smart ID back
    front_png = render_smart_id_front_png(
        full_name=comp_applicant["full_name"],
        father_name=comp_applicant["father_or_husband_name"],
        cnic=comp_applicant["cnic"],
        dob="05-11-1994",
        expiry="05-11-2034",
        gender="M",
        blurry=True,
    )
    front_path = f"{comp_applicant['id']}/{comp_app_row['id']}/cnic_front.png"
    _upload_storage_bytes(sb, "verification-docs", front_path, front_png, "image/png")
    sb.table("tenant_verifications").insert(
        {
            "application_id": comp_app_row["id"],
            "tenant_id": comp_applicant["id"],
            "document_type": "cnic_front",
            "storage_path": front_path,
            "quality_passed": False,
            "blur_score": 48.2,
            "glare_score": 0.142,
            "quality_issues": ["blurry_image", "glare_detected"],
            "ocr_engine": "gemini_vision",
            "extracted_data": {
                "full_name": "Saad Mahmod Butt",
                "father_or_husband_name": comp_applicant["father_or_husband_name"],
                "cnic_number": comp_applicant["cnic"],
                "date_of_birth": "1994-11-05",
                "date_of_expiry": "2034-11-05",
                "confidence": 0.74,
            },
            "is_cnic_expired": False,
            "extraction_confidence": 0.74,
            "cross_ref_scores": {
                "name_ratio": 91.4,
                "cnic_exact": 100.0,
                "father_name_ratio": 96.0,
                "overall": 94.2,
            },
            "status": "flagged",
            "review_notes": "Image failed OpenCV sharpness gate (blur_score=48.2). Request clearer scan or verify manually.",
        }
    ).execute()

    back_png = render_smart_id_back_png(
        cnic=comp_applicant["cnic"],
        permanent_address=comp_applicant["permanent_address"],
        district="Rawalpindi",
        tehsil="Rawalpindi",
    )
    back_path = f"{comp_applicant['id']}/{comp_app_row['id']}/cnic_back.png"
    _upload_storage_bytes(sb, "verification-docs", back_path, back_png, "image/png")
    sb.table("tenant_verifications").insert(
        {
            "application_id": comp_app_row["id"],
            "tenant_id": comp_applicant["id"],
            "document_type": "cnic_back",
            "storage_path": back_path,
            "quality_passed": True,
            "blur_score": 395.1,
            "glare_score": 0.015,
            "quality_issues": [],
            "ocr_engine": "gemini_vision",
            "extracted_data": {
                "cnic_number": comp_applicant["cnic"],
                "permanent_address": comp_applicant["permanent_address"],
                "confidence": 0.96,
            },
            "is_cnic_expired": False,
            "extraction_confidence": 0.96,
            "cross_ref_scores": {
                "name_ratio": 100.0,
                "cnic_exact": 100.0,
                "father_name_ratio": 100.0,
                "overall": 100.0,
            },
            "status": "verified",
        }
    ).execute()

    print("  [screening] Seeded competing applicant (Saad Mahmood, flagged CNIC front) on Rawalpindi Cantt listing.")


def seed_dual_incoming_applicant(
    sb: Client,
    users: dict[str, dict[str, Any]],
    dual_e11_prop: dict[str, Any],
) -> None:
    """Seed 1 incoming verified applicant (Dr. Sadia Nawaz) on Demo Dual-Role's E-11 Islamabad apartment."""
    applicant = users["bg_sadia"]
    guarantors = [
        {
            "name": "Prof. Dr. Tahir Mahmood",
            "cnic": "61101-5521098-1",
            "phone": "+923005118877",
            "relation": "Department Head (PIMS)",
        },
        {
            "name": "Farhan Nawaz Chaudhry",
            "cnic": "61101-8890211-5",
            "phone": "+923215009911",
            "relation": "Brother",
        },
    ]
    verif_stub = [
        {"document_type": "cnic_front", "status": "verified", "is_cnic_expired": False},
        {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
    ]
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=float(dual_e11_prop["rent_amount"]),
        monthly_income=360000,
        occupancy_preference=str(dual_e11_prop.get("occupancy_preference") or "any"),
        occupancy_type="individual",
        income_source="salaried",
        employer_or_institution="Pakistan Institute of Medical Sciences (PIMS)",
        guarantors=guarantors,
        verifications=verif_stub,
        applicant_gender="female",
        is_govt_hiring=True,
        govt_entitlement_ceiling=85000,
        govt_bps_grade=18,
        govt_hiring_mode=str(dual_e11_prop.get("govt_hiring_mode") or "accepted"),
        govt_hiring_bps_min=dual_e11_prop.get("govt_hiring_bps_min"),
        govt_hiring_bps_max=dual_e11_prop.get("govt_hiring_bps_max"),
    )
    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": dual_e11_prop["id"],
                "applicant_id": applicant["id"],
                "status": "submitted",
                "occupancy_type": "individual",
                "applicant_gender": "female",
                "is_govt_hiring": True,
                "govt_bps_grade": 18,
                "govt_department": "Pakistan Institute of Medical Sciences (PIMS) — Ministry of NHSR&C",
                "govt_entitlement_ceiling": 85000,
                "household_size": 1,
                "income_source": "salaried",
                "occupation": "Consultant Cardiologist (BPS-18)",
                "employer_or_institution": "Pakistan Institute of Medical Sciences (PIMS)",
                "monthly_income": 360000,
                "move_in_date": (date.today() + timedelta(days=10)).isoformat(),
                "intended_months": 11,
                "guarantors": guarantors,
                "additional_notes": (
                    "Federal Govt Hiring (BPS-18) — AGPR direct bank credit covers PKR 85,000 ceiling; "
                    "looking for a semi-furnished 2-bed flat in E-11 with elevator and backup generator."
                ),
                "match_score": score,
                "score_breakdown": breakdown.model_dump(),
            }
        )
        .execute()
        .data[0]
    )

    for doc_type, png_bytes in [
        (
            "cnic_front",
            render_smart_id_front_png(
                full_name=applicant["full_name"],
                father_name=applicant["father_or_husband_name"],
                cnic=applicant["cnic"],
                dob="19-06-1989",
                expiry="19-06-2029",
                gender="F",
            ),
        ),
        (
            "cnic_back",
            render_smart_id_back_png(
                cnic=applicant["cnic"],
                permanent_address=applicant["permanent_address"],
                district="Islamabad",
                tehsil="Islamabad",
            ),
        ),
    ]:
        storage_path = f"{applicant['id']}/{app_row['id']}/{doc_type}.png"
        _upload_storage_bytes(sb, "verification-docs", storage_path, png_bytes, "image/png")
        sb.table("tenant_verifications").insert(
            {
                "application_id": app_row["id"],
                "tenant_id": applicant["id"],
                "document_type": doc_type,
                "storage_path": storage_path,
                "quality_passed": True,
                "blur_score": 421.3,
                "glare_score": 0.009,
                "quality_issues": [],
                "ocr_engine": "gemini_vision",
                "extracted_data": {
                    "full_name": applicant["full_name"],
                    "father_or_husband_name": applicant["father_or_husband_name"],
                    "cnic_number": applicant["cnic"],
                    "date_of_birth": "1989-06-19",
                    "date_of_expiry": "2029-06-19",
                    "permanent_address": applicant["permanent_address"],
                    "confidence": 0.98,
                },
                "is_cnic_expired": False,
                "extraction_confidence": 0.98,
                "cross_ref_scores": {
                    "name_ratio": 100.0,
                    "cnic_exact": 100.0,
                    "father_name_ratio": 100.0,
                    "overall": 100.0,
                },
                "status": "verified",
            }
        ).execute()

    print("  [screening] Seeded incoming verified applicant (Dr. Sadia Nawaz) on Dual-Role's E-11 listing.")


def _seed_cached_ai_artifacts(
    sb: Client,
    *,
    lease_id: str,
    jurisdiction: str,
    audit: LeaseComplianceAudit,
    summary: ThreePillarSummary,
    qa_threads: list[tuple[str, list[dict[str, Any]]]],
    model_used: str = "gemini-2.5-flash",
) -> None:
    """Persist Pydantic-validated pre-cached Smart Lease AI audit, summary, and bilingual Q&A."""
    sb.table("lease_ai_analyses").upsert(
        [
            {
                "lease_id": lease_id,
                "analysis_type": "compliance_audit",
                "jurisdiction_applied": jurisdiction,
                "health_score": audit.health_score,
                "result_json": audit.model_dump(),
                "model_used": model_used,
            },
            {
                "lease_id": lease_id,
                "analysis_type": "three_pillar_summary",
                "jurisdiction_applied": jurisdiction,
                "health_score": None,
                "result_json": summary.model_dump(),
                "model_used": model_used,
            },
        ],
        on_conflict="lease_id,analysis_type",
    ).execute()

    now_utc = datetime.now(timezone.utc)
    qa_rows: list[dict[str, Any]] = []
    for user_id, turns in qa_threads:
        for idx, turn in enumerate(turns):
            citations_dump = [
                QACitation.model_validate(c).model_dump()
                for c in turn.get("citations", [])
            ]
            qa_rows.append(
                {
                    "lease_id": lease_id,
                    "user_id": user_id,
                    "role": turn["role"],
                    "content": turn["content"],
                    "citations": citations_dump,
                    "created_at": (now_utc - timedelta(hours=12 - idx)).isoformat(),
                }
            )
    if qa_rows:
        sb.table("lease_qa_messages").insert(qa_rows).execute()


def seed_showcase_tenancy(
    sb: Client,
    users: dict[str, dict[str, Any]],
    showcase_prop: dict[str, Any],
) -> None:
    """Seed the rich pre-populated Showcase Active Tenancy between Demo Landlord and Demo Tenant."""
    landlord = users["landlord"]
    tenant = users["tenant"]
    now_utc = datetime.now(timezone.utc)
    today = date.today()
    start_date = (today - relativedelta(months=2)).replace(day=1)
    end_date = start_date + relativedelta(months=11) - timedelta(days=1)

    guarantors = [
        {
            "name": "Kamran Siddiqui",
            "cnic": "37405-6612390-1",
            "phone": "+923005889900",
            "relation": "Brother",
        },
        {
            "name": "Usman Rashid",
            "cnic": "61101-3390124-9",
            "phone": "+923335123498",
            "relation": "Workplace Manager",
        },
    ]

    # 1. Accepted Application + Verified CNIC Front & Back Documents
    verified_cnic_stub = [
        {"document_type": "cnic_front", "status": "verified", "is_cnic_expired": False},
        {"document_type": "cnic_back", "status": "verified", "is_cnic_expired": False},
    ]
    showcase_score, showcase_breakdown = calculate_advisory_fit_score(
        rent_amount=float(showcase_prop["rent_amount"]),
        monthly_income=420000,
        occupancy_preference=str(showcase_prop.get("occupancy_preference") or "family_only"),
        occupancy_type="family",
        income_source="salaried",
        employer_or_institution="Jazz Digital Pakistan",
        guarantors=guarantors,
        verifications=verified_cnic_stub,
    )
    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": showcase_prop["id"],
                "applicant_id": tenant["id"],
                "status": "accepted",
                "occupancy_type": "family",
                "household_size": 3,
                "income_source": "salaried",
                "occupation": "Senior Product Manager",
                "employer_or_institution": "Jazz Digital Pakistan",
                "monthly_income": 420000,
                "move_in_date": start_date.isoformat(),
                "intended_months": 11,
                "guarantors": guarantors,
                "match_score": showcase_score,
                "score_breakdown": showcase_breakdown.model_dump(),
            }
        )
        .execute()
        .data[0]
    )

    for doc_type, png_bytes in [
        (
            "cnic_front",
            render_smart_id_front_png(
                full_name=tenant["full_name"],
                father_name=tenant["father_or_husband_name"],
                cnic=tenant["cnic"],
                dob="22-03-1993",
                expiry="22-03-2033",
                gender="F",
            ),
        ),
        (
            "cnic_back",
            render_smart_id_back_png(
                cnic=tenant["cnic"],
                permanent_address=tenant["permanent_address"],
                district="Rawalpindi",
                tehsil="Rawalpindi",
            ),
        ),
    ]:
        storage_path = f"{tenant['id']}/{app_row['id']}/{doc_type}.png"
        _upload_storage_bytes(sb, "verification-docs", storage_path, png_bytes, "image/png")
        sb.table("tenant_verifications").insert(
            {
                "application_id": app_row["id"],
                "tenant_id": tenant["id"],
                "document_type": doc_type,
                "storage_path": storage_path,
                "quality_passed": True,
                "blur_score": 418.4,
                "glare_score": 0.011,
                "quality_issues": [],
                "ocr_engine": "gemini_vision",
                "extracted_data": {
                    "full_name": tenant["full_name"],
                    "father_or_husband_name": tenant["father_or_husband_name"],
                    "cnic_number": tenant["cnic"],
                    "date_of_birth": "1993-03-22",
                    "date_of_expiry": "2033-03-22",
                    "permanent_address": tenant["permanent_address"],
                    "confidence": 0.98,
                },
                "is_cnic_expired": False,
                "extraction_confidence": 0.98,
                "cross_ref_scores": {
                    "name_ratio": 100.0,
                    "cnic_exact": 100.0,
                    "father_name_ratio": 100.0,
                    "overall": 100.0,
                },
                "status": "verified",
            }
        ).execute()

    # 2. Active 11-Month Lease
    monthly_rent = float(showcase_prop["rent_amount"])
    security_deposit = monthly_rent * 2
    advance_rent = monthly_rent

    lease_row = (
        sb.table("leases")
        .insert(
            {
                "property_id": showcase_prop["id"],
                "application_id": app_row["id"],
                "landlord_id": landlord["id"],
                "tenant_id": tenant["id"],
                "jurisdiction": "islamabad",
                "status": "active",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "monthly_rent": monthly_rent,
                "security_deposit": security_deposit,
                "advance_rent": advance_rent,
                "annual_increment_pct": 10.0,
                "payment_due_day": 5,
                "notice_period_days": 30,
                "signed_at": (now_utc - timedelta(days=60)).isoformat(),
            }
        )
        .execute()
        .data[0]
    )
    lease_id = lease_row["id"]

    # 3. Real ReportLab 11-Month Kiraya Nama PDF -> Private `leases` & `vault` Buckets
    pdf_bytes = generate_lease_draft_pdf(
        lease_id=lease_id,
        jurisdiction="islamabad",
        duration_months=11,
        start_date=start_date,
        end_date=end_date,
        monthly_rent=monthly_rent,
        security_deposit=security_deposit,
        advance_rent=advance_rent,
        annual_increment_pct=10.0,
        payment_due_day=5,
        notice_period_days=30,
        landlord=landlord,
        tenant=tenant,
        prop=showcase_prop,
        guarantors=guarantors,
    )
    draft_path = f"{lease_id}/kiraya_nama_draft.pdf"
    signed_path = f"{lease_id}/signed_estamp_lease.pdf"
    vault_signed_path = f"{lease_id}/signed_estamp_lease.pdf"
    _upload_storage_bytes(sb, "leases", draft_path, pdf_bytes, "application/pdf")
    _upload_storage_bytes(sb, "leases", signed_path, pdf_bytes, "application/pdf")
    _upload_storage_bytes(sb, "vault", vault_signed_path, pdf_bytes, "application/pdf")

    sb.table("leases").update(
        {"draft_pdf_path": draft_path, "signed_pdf_path": signed_path}
    ).eq("id", lease_id).execute()

    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord["id"],
            "category": "signed_estamp_lease",
            "title": "Signed 11-Month Kiraya Nama (Sector F-10/3, Islamabad)",
            "storage_path": vault_signed_path,
            "metadata": {"source": "showcase_seed", "jurisdiction": "islamabad"},
        }
    ).execute()

    # 4. Pre-Index Lease Clauses via Real PII Scrubber + Modal `/embed`
    print("  [ai] Indexing showcase lease clauses via PII Scrubber + live Modal /embed...")
    ingest_res = ingest_lease_pdf(
        lease_id=lease_id,
        pdf_bytes=pdf_bytes,
        role_names={
            "LANDLORD": landlord["full_name"],
            "TENANT": tenant["full_name"],
        },
        known_names=[
            landlord["father_or_husband_name"],
            tenant["father_or_husband_name"],
            guarantors[0]["name"],
            guarantors[1]["name"],
        ],
    )
    print(
        f"  [ai] Indexed {ingest_res.clauses_stored} clauses "
        f"({ingest_res.total_pii_redactions} PII redactions) into `lease_clauses`."
    )

    # 4b. Pre-Cache Smart Lease AI Audit (92/100), 3-Pillar Summary & Bilingual Q&A
    showcase_audit = LeaseComplianceAudit(
        health_score=92,
        overall_status="compliant",
        executive_summary=(
            "This 11-month Islamabad (ICT) Kiraya Nama aligns strongly with the Islamabad Rent Restriction "
            "Ordinance, 2001 (as amended 2021). Rent escalation (10%), 30-day mutual notice, security deposit "
            "escrow terms, and landlord structural repair duties are compliant; only ICT Police registration "
            "remains pending on the statutory checklist."
        ),
        findings=[
            AuditFinding(
                clause_ref="Clause 4",
                clause_excerpt="Tenancy term is fixed at 11 months with monthly rent of PKR 115,000 payable by Day 5 via bank transfer.",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 5 & Section 10",
                status="compliant",
                explanation="An 11-month written agreement with explicit bank-transfer rent terms avoids compulsory Sub-Registrar deed registration under the Registration Act, 1908 while preserving Rent Controller enforceability.",
                recommendation="Retain monthly Rent Receipt PDFs in the Lease Vault for each verified Raast/IBFT transfer.",
            ),
            AuditFinding(
                clause_ref="Clause 4",
                clause_excerpt="Annual rent increment upon mutual renewal is capped at 10% per annum.",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 10(2) (2021 Amendment)",
                status="compliant",
                explanation="The 10% annual escalation cap aligns with ICT statutory norms for residential premises and prevents arbitrary mid-tenancy rent hikes.",
                recommendation="Issue the formal Renewal Offer at least 30 days prior to expiry if extending for another 11 months.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Structural repairs including roof waterproofing and main plumbing lines remain Landlord responsibility; minor upkeep is Tenant duty.",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 12",
                status="compliant",
                explanation="Properly separates landlord structural obligations (such as ceiling seepage) from minor day-to-day tenant wear, matching Section 12 repair duties.",
                recommendation="Approve structural seepage tickets without deducting from the tenant's security deposit.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Either party may terminate with 30 days written notice; security deposit of PKR 230,000 is refundable after utility clearance.",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 17",
                status="compliant",
                explanation="Provides lawful written notice and transparent move-out settlement against documented meter readings without punitive forfeiture.",
                recommendation="Record move-out IESCO/SNGPL meter readings before releasing the net security deposit refund.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Parties shall file the executed Kiraya Nama with the ICT Rent Controller within 30 days and complete ICT Police verification.",
                statute_name="Islamabad Rent Restriction Ordinance, 2001",
                section_number="Section 5(3) & ICT Police Directive",
                status="warning",
                explanation="The clause is legally accurate, however the ICT Police / Khidmat Markaz F-6 tenant verification receipt is still pending upload in the Compliance Checklist.",
                recommendation="Upload the ICT Police verification slip in the Compliance Checklist tab to reach 5/5 statutory completion.",
            ),
        ],
    )
    showcase_summary = ThreePillarSummary(
        financials=[
            "Monthly rent: PKR 115,000 due on Day 5 of each month via IBFT/Raast to the Landlord's verified Meezan Bank IBAN.",
            "Security deposit: PKR 230,000 (2 months' rent), refundable at move-out after settling verified utility dues and tenant-caused damage.",
            "Annual increment: Capped at 10% upon mutual renewal; no mid-term rent increase permitted.",
            "Utilities: Separate IESCO electricity and SNGPL gas meters billed directly to the Tenant from confirmed move-in readings.",
        ],
        tenure_and_exit=[
            "Fixed 11-month residential term (avoids mandatory Sub-Registrar registration while remaining enforceable before the ICT Rent Controller).",
            "30-day written notice required from either party for early termination or non-renewal.",
            "Eviction requires lawful grounds and Rent Controller order under IRRO 2001; summary lockouts are prohibited.",
        ],
        restrictions_and_repairs=[
            "Residential family occupancy only; subletting or commercial use without written Landlord consent is prohibited.",
            "Landlord handles structural repairs (roof waterproofing, ceiling seepage, main utility lines).",
            "Tenant handles minor interior upkeep (e.g., cabinet hinges, bulbs, routine AC servicing).",
        ],
        jurisdiction_note=(
            "Governed by the Islamabad Rent Restriction Ordinance, 2001 (as amended 2021) with 30-day "
            "ICT Rent Controller filing and ICT Police Khidmat Markaz registration."
        ),
    )
    _seed_cached_ai_artifacts(
        sb,
        lease_id=lease_id,
        jurisdiction="islamabad",
        audit=showcase_audit,
        summary=showcase_summary,
        qa_threads=[
            (
                tenant["id"],
                [
                    {
                        "role": "user",
                        "content": "Agar master bedroom ki chhat se barish ka pani tapak raha ho to repair ka kharcha kis ka hoga? Kya landlord security deposit se kaat sakta hai?",
                    },
                    {
                        "role": "assistant",
                        "content": (
                            "**Chhat ki waterproofing aur structural seepage ki repair Landlord ki zimmedari hai** — is ka kharcha aap ke PKR 230,000 security deposit se nahi kata ja sakta.\n\n"
                            "- **Aap ke Kiraya Nama ke mutabiq (Clause 4):** Structural repairs (roof waterproofing, ceiling seepage, main plumbing) Landlord ke zimme hain, jabke chhoti rozmarra ki marammat (jaise cabinet lock) Tenant ki zimmedari hai.\n"
                            "- **Qanooni tahaffuz (IRRO 2001, Section 12):** Agar Landlord zaroori structural repair na karwaye to Tenant Rent Controller se ruju kar sakta hai. Maintenance tab mein aap ka seepage ticket already **Landlord liability** mark ho chuka hai."
                        ),
                        "citations": [
                            {"source_type": "lease_clause", "clause_index": 5, "excerpt": "Structural repairs including roof waterproofing remain Landlord responsibility."},
                            {"source_type": "statute", "statute_name": "Islamabad Rent Restriction Ordinance, 2001", "section_number": "Section 12"},
                        ],
                    },
                    {
                        "role": "user",
                        "content": "What notice period and annual rent increase apply if I want to renew after 11 months?",
                    },
                    {
                        "role": "assistant",
                        "content": (
                            "Under your signed Sector F-10/3 Kiraya Nama:\n\n"
                            "- **Notice period:** Either party must give **30 days' written notice** prior to vacating or non-renewal (**Clause 5**).\n"
                            "- **Annual increment:** Renewal rent increase is capped at **10% per annum** (**Clause 4**), bringing the renewed monthly rent from PKR 115,000 to PKR 126,500 if mutually extended under **IRRO 2001 Section 10(2)**."
                        ),
                        "citations": [
                            {"source_type": "lease_clause", "clause_index": 4, "excerpt": "Annual rent increment capped at 10%."},
                            {"source_type": "lease_clause", "clause_index": 5, "excerpt": "30 days written notice period."},
                            {"source_type": "statute", "statute_name": "Islamabad Rent Restriction Ordinance, 2001", "section_number": "Section 10(2)"},
                        ],
                    },
                ],
            ),
            (
                landlord["id"],
                [
                    {
                        "role": "user",
                        "content": "Which statutory steps must I finish so this F-10/3 lease stays fully enforceable before the ICT Rent Controller?",
                    },
                    {
                        "role": "assistant",
                        "content": (
                            "Your Sector F-10/3 lease is already **4/5 complete** under **IRRO 2001**:\n\n"
                            "- **Completed:** E-Stamp paper execution, 2 witness signatures, ICT Rent Controller filing (**Section 5(3)**), and confirmed move-in IESCO/SNGPL meter readings.\n"
                            "- **Remaining step:** Upload the **ICT Police / Khidmat Markaz F-6 tenant registration receipt** in the Compliance Checklist tab (**Clause 5**) to complete 5/5 statutory compliance."
                        ),
                        "citations": [
                            {"source_type": "lease_clause", "clause_index": 5, "excerpt": "ICT Rent Controller & ICT Police tenant registration."},
                            {"source_type": "statute", "statute_name": "Islamabad Rent Restriction Ordinance, 2001", "section_number": "Section 5(3)"},
                        ],
                    },
                ],
            ),
        ],
    )
    print("  [ai] Pre-cached Smart Lease AI audit (92/100), 3-pillar summary & bilingual Q&A on F-10/3 lease.")

    # 5. Islamabad Jurisdiction Compliance Checklist (4/5 completed — move-in meters confirmed)
    checklist_rows = seed_compliance_checklist(
        sb,
        lease_id=lease_id,
        jurisdiction="islamabad",
        duration_months=11,
    )
    for step in checklist_rows:
        if step["step_key"] in (
            "stamp_paper",
            "witness_signatures",
            "ict_rent_controller",
            "move_in_meters",
        ):
            sb.table("compliance_checklists").update(
                {
                    "is_completed": True,
                    "completed_by": landlord["id"],
                    "completed_at": (now_utc - timedelta(days=52)).isoformat(),
                }
            ).eq("id", step["id"]).execute()

    # 6. 11 Monthly Rent Payments (2 Paid + Official Receipts, 1 Pending Verification, 8 Unpaid)
    payment_rows_inserted: list[dict[str, Any]] = []
    for m_idx in range(11):
        period_dt = start_date + relativedelta(months=m_idx)
        due_dt = period_dt.replace(day=5)
        period_label = period_dt.strftime("%B %Y")

        row_data: dict[str, Any] = {
            "lease_id": lease_id,
            "period_month": period_dt.month,
            "period_year": period_dt.year,
            "due_date": due_dt.isoformat(),
            "amount": monthly_rent,
            "status": "unpaid",
        }

        if m_idx in (0, 1):
            tx_ref = f"IBFT-MZN-2026{period_dt.month:02d}04{m_idx + 11}"
            submitted_iso = (datetime(due_dt.year, due_dt.month, 4, 10, 15, tzinfo=timezone.utc)).isoformat()
            verified_iso = (datetime(due_dt.year, due_dt.month, 4, 14, 30, tzinfo=timezone.utc)).isoformat()
            receipt_no = f"RCPT-{lease_id[:6].upper()}-{period_dt.year}{period_dt.month:02d}"
            receipt_pdf = generate_rent_receipt_pdf(
                receipt_number=receipt_no,
                lease_id=lease_id,
                jurisdiction="islamabad",
                period_label=period_label,
                due_date=due_dt,
                amount=monthly_rent,
                payment_method="ibft",
                transaction_ref=tx_ref,
                submitted_at=submitted_iso,
                verified_at=verified_iso,
                landlord=landlord,
                tenant=tenant,
                prop=showcase_prop,
                notes="Verified via Meezan Bank IBFT statement.",
            )
            rcpt_path = f"{lease_id}/receipts/{receipt_no}.pdf"
            _upload_storage_bytes(sb, "vault", rcpt_path, receipt_pdf, "application/pdf")
            rcpt_doc = (
                sb.table("vault_documents")
                .insert(
                    {
                        "lease_id": lease_id,
                        "uploaded_by": landlord["id"],
                        "category": "rent_receipt",
                        "title": f"Official Rent Receipt — {period_label}",
                        "storage_path": rcpt_path,
                        "metadata": {"receipt_number": receipt_no, "transaction_ref": tx_ref},
                    }
                )
                .execute()
                .data[0]
            )
            row_data.update(
                {
                    "status": "paid",
                    "payment_method": "ibft",
                    "transaction_ref": tx_ref,
                    "receipt_document_id": rcpt_doc["id"],
                    "submitted_at": submitted_iso,
                    "verified_by": landlord["id"],
                    "verified_at": verified_iso,
                    "notes": "Verified on time via IBFT.",
                }
            )
        elif m_idx == 2:
            # Pending verification so Demo Landlord can verify live in 1 click!
            tx_ref = f"RAAST-SCB-{period_dt.year}{period_dt.month:02d}0388"
            slip_png = render_raast_slip_png(
                tx_ref=tx_ref,
                from_label=f"{tenant['full_name']} (SCB Pakistan)",
                to_name=landlord["full_name"],
                to_iban=landlord["iban"],
                amount_pkr=monthly_rent,
                purpose=f"Monthly Rent — {period_label} (Sector F-10/3)",
            )
            slip_path = f"{lease_id}/slips/raast_{period_dt.year}_{period_dt.month:02d}.png"
            _upload_storage_bytes(sb, "vault", slip_path, slip_png, "image/png")
            row_data.update(
                {
                    "status": "pending_verification",
                    "payment_method": "raast",
                    "transaction_ref": tx_ref,
                    "proof_slip_path": slip_path,
                    "submitted_at": (now_utc - timedelta(hours=6)).isoformat(),
                    "notes": "Transferred via Raast ID. Please verify and issue statutory receipt.",
                }
            )

        inserted_pay = sb.table("rent_payments").insert(row_data).execute().data[0]
        payment_rows_inserted.append(inserted_pay)

    # 7. Confirmed Move-In Utility Handover (IESCO & SNGPL)
    sb.table("utility_handovers").insert(
        {
            "lease_id": lease_id,
            "handover_type": "move_in",
            "electricity_meter_reading": 14820.5,
            "gas_meter_reading": 4215.0,
            "pending_utility_dues": 0,
            "property_condition_notes": (
                "Freshly painted rooms, all 3 inverter ACs cooling properly, separate IESCO and SNGPL "
                "meters verified zero arrears at key handover."
            ),
            "recorded_by": landlord["id"],
            "confirmed_by": tenant["id"],
            "confirmed_at": (now_utc - timedelta(days=58)).isoformat(),
        }
    ).execute()

    # 8. Maintenance Tickets (matched to real seeded Islamabad vendors)
    isb_city_id = showcase_prop["city_id"]
    seepage_vendors = (
        sb.table("vendors")
        .select("*")
        .eq("city_id", isb_city_id)
        .eq("specialty", "structural_seepage")
        .limit(1)
        .execute()
        .data
        or []
    )
    carpentry_vendors = (
        sb.table("vendors")
        .select("*")
        .eq("city_id", isb_city_id)
        .eq("specialty", "carpentry")
        .limit(1)
        .execute()
        .data
        or []
    )
    seepage_vendor_id = seepage_vendors[0]["id"] if seepage_vendors else None
    carpentry_vendor_id = carpentry_vendors[0]["id"] if carpentry_vendors else None

    ticket_awaiting = (
        sb.table("maintenance_tickets")
        .insert(
            {
                "lease_id": lease_id,
                "property_id": showcase_prop["id"],
                "reported_by": tenant["id"],
                "description": (
                    "Master bedroom ceiling se barish ka pani tapak raha hai near the north wall corner. "
                    "Needs waterproofing inspection before plaster damage spreads."
                ),
                "category": "structural_seepage",
                "urgency": "high",
                "responsibility": "landlord",
                "responsibility_reasoning": (
                    "Under the Islamabad Rent Restriction Ordinance, 2001 (structural repair duties) and "
                    "the lease maintenance clause, roof waterproofing and structural ceiling seepage are "
                    "the Landlord's statutory responsibility."
                ),
                "estimated_cost_min": 6500,
                "estimated_cost_max": 14000,
                "recommended_vendor_id": seepage_vendor_id,
                "approval_draft": (
                    "Dear Chaudhry Tariq Mehmood, your tenant Amina Siddiqui reported ceiling water seepage "
                    "in Sector F-10/3. Estimated cost is PKR 6,500–14,000 (Landlord liability). Approve the "
                    "matched Islamabad seepage specialist to dispatch."
                ),
                "status": "awaiting_approval",
                "deduct_from_security": False,
            }
        )
        .execute()
        .data[0]
    )

    ticket_completed = (
        sb.table("maintenance_tickets")
        .insert(
            {
                "lease_id": lease_id,
                "property_id": showcase_prop["id"],
                "reported_by": tenant["id"],
                "description": "Replaced broken kitchen drawer lock and pantry cabinet hinge (minor tenant wear).",
                "category": "carpentry",
                "urgency": "low",
                "responsibility": "tenant",
                "responsibility_reasoning": (
                    "Minor interior hardware/cabinet lock replacement falls under tenant day-to-day upkeep "
                    "and is recoverable against security deposit if settled by the landlord."
                ),
                "estimated_cost_min": 2500,
                "estimated_cost_max": 4500,
                "recommended_vendor_id": carpentry_vendor_id,
                "assigned_vendor_id": carpentry_vendor_id,
                "status": "completed",
                "approved_by": landlord["id"],
                "approved_at": (now_utc - timedelta(days=18)).isoformat(),
                "actual_cost": 3500,
                "deduct_from_security": True,
            }
        )
        .execute()
        .data[0]
    )

    # 9. Realtime Chat Room & Rich Correspondence Timeline
    room_row = (
        sb.table("chat_rooms")
        .insert(
            {
                "property_id": showcase_prop["id"],
                "lease_id": lease_id,
                "landlord_id": landlord["id"],
                "tenant_id": tenant["id"],
                "last_message_at": (now_utc - timedelta(hours=2)).isoformat(),
            }
        )
        .execute()
        .data[0]
    )
    room_id = room_row["id"]

    chat_seed_messages = [
        {
            "room_id": room_id,
            "sender_id": landlord["id"],
            "message_type": "text",
            "content": (
                "Assalam-o-Alaikum Amina, welcome to Sector F-10/3! I have uploaded the signed 11-month "
                "Kiraya Nama and recorded our move-in IESCO (14,820) and SNGPL (4,215) meter readings."
            ),
            "is_read": True,
            "created_at": (now_utc - timedelta(days=58)).isoformat(),
        },
        {
            "room_id": room_id,
            "sender_id": tenant["id"],
            "message_type": "text",
            "content": (
                "Walaikum Assalam Tariq sahab, thank you! I confirmed the move-in meter readings and "
                "downloaded the statutory rent receipts for the first two months."
            ),
            "is_read": True,
            "created_at": (now_utc - timedelta(days=26)).isoformat(),
        },
        {
            "room_id": room_id,
            "sender_id": tenant["id"],
            "message_type": "payment_card",
            "content": f"Submitted Raast rent payment proof of PKR {int(monthly_rent):,} for verification.",
            "action_payload": {
                "payment_id": payment_rows_inserted[2]["id"],
                "lease_id": lease_id,
                "amount": monthly_rent,
                "status": "pending_verification",
                "transaction_ref": payment_rows_inserted[2]["transaction_ref"],
            },
            "is_read": False,
            "created_at": (now_utc - timedelta(hours=6)).isoformat(),
        },
        {
            "room_id": room_id,
            "sender_id": tenant["id"],
            "message_type": "maintenance_card",
            "content": "Reported high-urgency ceiling seepage in master bedroom — awaiting Landlord approval.",
            "action_payload": {
                "ticket_id": ticket_awaiting["id"],
                "lease_id": lease_id,
                "category": "structural_seepage",
                "urgency": "high",
                "responsibility": "landlord",
                "status": "awaiting_approval",
            },
            "is_read": False,
            "created_at": (now_utc - timedelta(hours=3)).isoformat(),
        },
        {
            "room_id": room_id,
            "sender_id": tenant["id"],
            "message_type": "text",
            "content": (
                "Also wanted to confirm our security deposit terms before summer—we agreed on normal "
                "wear and tear exclusion in the Kiraya Nama."
            ),
            "is_read": False,
            "created_at": (now_utc - timedelta(hours=2)).isoformat(),
        },
    ]
    inserted_msgs = sb.table("chat_messages").insert(chat_seed_messages).execute().data or []

    # 10. Sample Escalated Dispute + Real Compiled Evidence PDF for `/admin/disputes`
    compliance_snapshot = (
        sb.table("compliance_checklists").select("*").eq("lease_id", lease_id).execute().data or []
    )
    evidence_pdf = generate_dispute_evidence_pdf(
        room_id=room_id,
        lease=lease_row,
        jurisdiction="islamabad",
        landlord=landlord,
        tenant=tenant,
        prop=showcase_prop,
        compliance_steps=compliance_snapshot,
        rent_payments=payment_rows_inserted,
        maintenance_tickets=[ticket_awaiting, ticket_completed],
        chat_messages=inserted_msgs,
        compiled_at=now_utc.isoformat(),
    )
    evidence_path = f"{lease_id}/evidence/dispute_evidence_dossier_demo.pdf"
    _upload_storage_bytes(sb, "vault", evidence_path, evidence_pdf, "application/pdf")

    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": tenant["id"],
            "category": "other",
            "title": "Complete Rental & Payment Proof (PDF)",
            "storage_path": evidence_path,
            "metadata": {"room_id": room_id, "source": "dispute_escalation"},
        }
    ).execute()

    sb.table("disputes").insert(
        {
            "lease_id": lease_id,
            "property_id": showcase_prop["id"],
            "raised_by": tenant["id"],
            "against_user_id": landlord["id"],
            "category": "maintenance_liability",
            "description": (
                "Requesting platform mediation to confirm that master bedroom ceiling waterproofing "
                "(estimated PKR 6,500–14,000) will not be deducted from the PKR 230,000 security deposit, "
                "and to verify the PKR 3,500 minor carpentry invoice."
            ),
            "evidence_pdf_path": evidence_path,
            "status": "open",
        }
    ).execute()

    print(
        f"  [showcase] Active lease ({lease_id[:8].upper()}), 11 rent rows, 2 tickets, "
        "chat room, pre-cached AI, and open Admin dispute seeded cleanly."
    )


def _generate_flagged_cantt_draft_pdf(
    *,
    lease_id: str,
    landlord: dict[str, Any],
    tenant: dict[str, Any],
    prop: dict[str, Any],
    start_date: date,
    end_date: date,
) -> bytes:
    """Build a realistic Cantonment draft Kiraya Nama PDF with 3 classic unlawful Pakistani clauses."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm)
    base = getSampleStyleSheet()
    heading_style = ParagraphStyle("H", parent=base["Heading1"], fontSize=14, spaceAfter=8)
    body_style = ParagraphStyle("B", parent=base["Normal"], fontSize=10, leading=14, spaceAfter=7)

    clauses = [
        f"1. PARTIES AND PREMISES: This Draft Tenancy Agreement (Ref {lease_id[:8].upper()}) is entered between Landlord {landlord['full_name']} (CNIC {landlord['cnic']}, IBAN {landlord['iban']}, Phone {landlord['phone']}) and Tenant {tenant['full_name']} (CNIC {tenant['cnic']}, Phone {tenant['phone']}) for {prop['title']} located in DHA Phase 5, Lahore Cantonment Board.",
        f"2. RENT AND ANNUAL ESCALATION: Monthly rent shall be PKR 165,000 payable on the 5th of each month for 11 months ({start_date.isoformat()} to {end_date.isoformat()}). Upon renewal, the Landlord reserves the unilateral right to increase the monthly rent by 25% per annum without Rent Controller determination.",
        "3. SECURITY DEPOSIT: Tenant has deposited PKR 330,000 (two months rent) as refundable security deposit held by the Landlord.",
        "4. MAINTENANCE AND REPAIRS: Minor interior maintenance and routine appliance servicing shall be handled by the Tenant, while major structural repairs remain with the Landlord.",
        "5. UTILITY DISCONNECTION PENALTY: If monthly rent remains unpaid for more than 5 days past the due date, the Landlord shall have the immediate right to disconnect electricity (LESCO) and gas (SNGPL) meters and restrict water supply to the upper portion without prior court order.",
        "6. SUMMARY EVICTION AND DEPOSIT FORFEITURE: In the event of any delay in rent or minor disagreement, the Landlord may evict the Tenant within 7 days by changing the locks, and the entire PKR 330,000 security deposit shall stand automatically forfeited as liquidated damages.",
        "7. GOVERNING LAW: This premises falls within Lahore Cantonment Board limits and is subject to the Cantonments Rent Restriction Act, 1963.",
    ]

    story = [
        Paragraph("DRAFT KIRAYA NAMA — DHA PHASE 5, LAHORE CANTONMENT (PRE-AUDIT REVIEW)", heading_style),
        Spacer(1, 4),
    ]
    for c in clauses:
        story.append(Paragraph(c, body_style))

    doc.build(story)
    return buf.getvalue()


def seed_flagged_cantt_draft_lease(
    sb: Client,
    users: dict[str, dict[str, Any]],
    cantt_dha_prop: dict[str, Any],
    admin_id: str,
) -> None:
    """Seed a Draft Cantonment Lease with 3 unlawful clauses + pre-cached 52/100 High-Risk AI Audit & Resolved Dispute."""
    landlord = users["landlord"]
    tenant = users["bg_zainab"]
    now_utc = datetime.now(timezone.utc)
    today = date.today()
    start_date = today + timedelta(days=7)
    end_date = start_date + relativedelta(months=11) - timedelta(days=1)

    guarantors = [
        {
            "name": "Tariq Farooq Malik",
            "cnic": "35202-4410928-1",
            "phone": "+923004123987",
            "relation": "Brother",
        },
        {
            "name": "Ayesha Kamran",
            "cnic": "35202-7765120-6",
            "phone": "+923214876543",
            "relation": "Colleague",
        },
    ]

    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": cantt_dha_prop["id"],
                "applicant_id": tenant["id"],
                "status": "accepted",
                "occupancy_type": "family",
                "household_size": 3,
                "income_source": "salaried",
                "occupation": "Regional Marketing Director",
                "employer_or_institution": "Packages Group Lahore",
                "monthly_income": 540000,
                "move_in_date": start_date.isoformat(),
                "intended_months": 11,
                "guarantors": guarantors,
                "match_score": 94,
                "score_breakdown": {"affordability": 35, "occupancy_fit": 20, "refs_proof": 20, "verification": 19},
            }
        )
        .execute()
        .data[0]
    )

    monthly_rent = float(cantt_dha_prop["rent_amount"])
    lease_row = (
        sb.table("leases")
        .insert(
            {
                "property_id": cantt_dha_prop["id"],
                "application_id": app_row["id"],
                "landlord_id": landlord["id"],
                "tenant_id": tenant["id"],
                "jurisdiction": "cantonment",
                "status": "draft",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "monthly_rent": monthly_rent,
                "security_deposit": monthly_rent * 2,
                "advance_rent": monthly_rent,
                "annual_increment_pct": 25.0,
                "payment_due_day": 5,
                "notice_period_days": 7,
            }
        )
        .execute()
        .data[0]
    )
    lease_id = lease_row["id"]

    pdf_bytes = _generate_flagged_cantt_draft_pdf(
        lease_id=lease_id,
        landlord=landlord,
        tenant=tenant,
        prop=cantt_dha_prop,
        start_date=start_date,
        end_date=end_date,
    )
    draft_path = f"{lease_id}/kiraya_nama_draft.pdf"
    _upload_storage_bytes(sb, "leases", draft_path, pdf_bytes, "application/pdf")
    _upload_storage_bytes(sb, "vault", draft_path, pdf_bytes, "application/pdf")
    sb.table("leases").update({"draft_pdf_path": draft_path}).eq("id", lease_id).execute()

    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord["id"],
            "category": "kiraya_nama_draft",
            "title": "Draft Kiraya Nama (Pre-Audit Review — DHA Phase 5 Cantt)",
            "storage_path": draft_path,
            "metadata": {"source": "flagged_cantt_seed", "jurisdiction": "cantonment"},
        }
    ).execute()

    seed_compliance_checklist(sb, lease_id=lease_id, jurisdiction="cantonment", duration_months=11)

    print("  [ai] Indexing flagged Cantonment draft lease via PII Scrubber + live Modal /embed...")
    ingest_res = ingest_lease_pdf(
        lease_id=lease_id,
        pdf_bytes=pdf_bytes,
        role_names={"LANDLORD": landlord["full_name"], "TENANT": tenant["full_name"]},
        known_names=[guarantors[0]["name"], guarantors[1]["name"]],
    )
    print(f"  [ai] Indexed {ingest_res.clauses_stored} Cantt clauses ({ingest_res.total_pii_redactions} PII redactions).")

    flagged_audit = LeaseComplianceAudit(
        health_score=52,
        overall_status="high_risk",
        executive_summary=(
            "HIGH RISK: This DHA Phase 5 Lahore Cantonment draft contains 3 clauses that directly violate "
            "the Cantonments Rent Restriction Act, 1963 and the Illegal Dispossession Act, 2005 — including "
            "unlawful utility meter disconnection, 7-day lockout eviction with automatic deposit forfeiture, "
            "and a unilateral 25% annual rent hike. Revise before E-Stamp execution."
        ),
        findings=[
            AuditFinding(
                clause_ref="Clause 6",
                clause_excerpt="Landlord shall have the immediate right to disconnect electricity (LESCO) and gas (SNGPL) meters if rent is 5 days late.",
                statute_name="Cantonments Rent Restriction Act, 1963",
                section_number="Section 18 (Amenities & Utilities)",
                status="violation",
                explanation="Unilaterally cutting essential amenities (electricity, gas, or water) to coerce rent payment is strictly illegal under Section 18 of the Cantonments Rent Restriction Act, 1963 and attracts penal restoration orders from the Rent Controller.",
                recommendation="Delete the utility disconnection clause entirely. Late rent must be recovered through formal written notice and Cantonment Rent Controller proceedings.",
            ),
            AuditFinding(
                clause_ref="Clause 7",
                clause_excerpt="Landlord may evict the Tenant within 7 days by changing the locks and automatically forfeit the PKR 330,000 security deposit.",
                statute_name="Cantonments Rent Restriction Act, 1963 & Illegal Dispossession Act, 2005",
                section_number="Section 17 (CRRA 1963) & Section 3 (IDA 2005)",
                status="violation",
                explanation="Self-help lockout eviction without an ejectment order from the Cantonment Rent Controller is void and punishable as illegal dispossession. Blanket forfeiture of security deposit without itemized damages also violates Section 74 of the Contract Act, 1872.",
                recommendation="Replace with a mutual 30-day written notice clause and itemized move-out settlement against documented utility bills and repair receipts.",
            ),
            AuditFinding(
                clause_ref="Clause 3",
                clause_excerpt="Landlord reserves the unilateral right to increase monthly rent by 25% per annum without Rent Controller determination.",
                statute_name="Cantonments Rent Restriction Act, 1963",
                section_number="Section 7 & Section 9 (Fair Rent)",
                status="violation",
                explanation="In Cantonment areas, rent escalation above fair-rent limits (customarily 10% annually or 25% every 3 years under statutory standards) cannot be imposed unilaterally without mutual consent or Rent Controller fixation.",
                recommendation="Cap the annual renewal increment at 10% per annum to avoid fair-rent disputes before the Lahore Cantonment Rent Controller.",
            ),
            AuditFinding(
                clause_ref="Clause 8",
                clause_excerpt="Premises falls within Lahore Cantonment Board limits under the Cantonments Rent Restriction Act, 1963.",
                statute_name="Cantonments Rent Restriction Act, 1963",
                section_number="Section 1 & Section 6",
                status="compliant",
                explanation="Correctly identifies that DHA Phase 5 Lahore falls under federal Cantonment Board jurisdiction rather than Punjab PRPA 2009.",
                recommendation="Ensure the final signed copy is stamped and filed with the Lahore Cantonment Board Rent Controller.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Minor interior maintenance by Tenant; major structural repairs remain with Landlord.",
                statute_name="Cantonments Rent Restriction Act, 1963",
                section_number="Section 19 (Landlord Repairs)",
                status="compliant",
                explanation="Fairly distinguishes structural repairs from day-to-day tenant upkeep in accordance with Section 19.",
                recommendation="Keep this clause intact and log move-in appliance/paint condition in the Utility Handover tab.",
            ),
        ],
    )
    flagged_summary = ThreePillarSummary(
        financials=[
            "Monthly rent: PKR 165,000 due Day 5; flagged 25% unilateral annual increment violates Cantonment fair-rent norms.",
            "Security deposit: PKR 330,000 (2 months), currently paired with an unenforceable automatic forfeiture clause (Clause 6).",
            "Advance rent: 1 month (PKR 165,000) payable at execution.",
        ],
        tenure_and_exit=[
            "11-month draft term under Lahore Cantonment Board jurisdiction (not yet signed).",
            "Flagged 7-day lockout eviction clause (Clause 6) is illegal under CRRA 1963 Sec. 17 and IDA 2005.",
            "Must be revised to a lawful 30-day written notice and Rent Controller ejectment process before signing.",
        ],
        restrictions_and_repairs=[
            "Flagged utility cutoff clause (Clause 5) allowing LESCO/SNGPL disconnection after 5 days late rent is illegal under CRRA 1963 Sec. 18.",
            "Structural repairs remain Landlord duty while minor upkeep is Tenant duty (Clause 4 — compliant).",
        ],
        jurisdiction_note=(
            "Governed strictly by the federal Cantonments Rent Restriction Act, 1963 (Lahore Cantonment Board) — "
            "provincial Punjab PRPA 2009 does NOT apply inside Cantonment limits."
        ),
    )
    _seed_cached_ai_artifacts(
        sb,
        lease_id=lease_id,
        jurisdiction="cantonment",
        audit=flagged_audit,
        summary=flagged_summary,
        qa_threads=[
            (
                landlord["id"],
                [
                    {
                        "role": "user",
                        "content": "Kya main Clause 5 ke mutabiq 5 din rent late hone par bijli ya gas ka meter katwa sakta hoon?",
                    },
                    {
                        "role": "assistant",
                        "content": (
                            "**Nahi — bilkul nahi.** Clause 5 mein bijli (LESCO), gas (SNGPL), ya pani ka connection kaatne ki shart **qanooni tor par ghair-qanooni (void)** hai.\n\n"
                            "- **Cantonments Rent Restriction Act, 1963 (Section 18):** Koi bhi landlord essential amenities (bijli, gas, pani) band nahi kar sakta. Tenant Rent Controller se foran restoration aur jurmane ka order le sakta hai.\n"
                            "- **Sahi hal:** E-Stamp par sign karne se pehle Clause 5 aur Clause 6 (7-day lockout) ko hata kar standard 30-day written notice shamil karein."
                        ),
                        "citations": [
                            {"source_type": "lease_clause", "clause_index": 6, "excerpt": "Landlord shall have the immediate right to disconnect electricity and gas meters."},
                            {"source_type": "statute", "statute_name": "Cantonments Rent Restriction Act, 1963", "section_number": "Section 18"},
                        ],
                    },
                ],
            )
        ],
    )

    # Resolved Admin Dispute #3 (demonstrates completed mediation docket in /admin/disputes)
    sb.table("disputes").insert(
        {
            "lease_id": lease_id,
            "property_id": cantt_dha_prop["id"],
            "raised_by": tenant["id"],
            "against_user_id": landlord["id"],
            "category": "illegal_eviction_or_utility_cut",
            "description": (
                "Pre-signing mediation request regarding Clause 5 (utility disconnection) and Clause 6 "
                "(7-day lockout & deposit forfeiture) in the DHA Phase 5 Cantonment draft agreement."
            ),
            "status": "resolved",
            "assigned_admin_id": admin_id,
            "resolution_notes": (
                "Mediation completed under Cantonments Rent Restriction Act, 1963 (Sections 17 & 18). "
                "Landlord agreed to remove the utility cutoff and 7-day lockout clauses and regenerate a "
                "compliant 11-month Kiraya Nama with 10% annual increment and 30-day mutual notice."
            ),
            "resolved_at": (now_utc - timedelta(days=3)).isoformat(),
        }
    ).execute()

    print(
        f"  [cantt-flagged] Draft Cantt lease ({lease_id[:8].upper()}) with 52/100 High-Risk AI audit "
        "& resolved Admin dispute seeded cleanly."
    )


def seed_dual_role_lahore_tenancy(
    sb: Client,
    users: dict[str, dict[str, Any]],
    dual_lahore_prop: dict[str, Any],
    admin_id: str,
) -> None:
    """Seed Demo Dual-Role's Month-11 expiring Punjab/Lahore lease (ready for Settlement & Renewal)."""
    landlord = users["dual"]
    tenant = users["bg_bilal"]
    now_utc = datetime.now(timezone.utc)
    today = date.today()
    # Ends in 12 days so Settlement & Renewal flows are immediately showcase-ready!
    end_date = today + timedelta(days=12)
    start_date = (end_date - relativedelta(months=11) + timedelta(days=1)).replace(day=1)
    end_date = start_date + relativedelta(months=11) - timedelta(days=1)

    guarantors = [
        {
            "name": "Imran Mahmood Khan",
            "cnic": "35201-6621094-3",
            "phone": "+923004882211",
            "relation": "Brother",
        },
        {
            "name": "Faisal Qadir",
            "cnic": "35202-3310984-7",
            "phone": "+923214998877",
            "relation": "Business Partner",
        },
    ]

    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": dual_lahore_prop["id"],
                "applicant_id": tenant["id"],
                "status": "accepted",
                "occupancy_type": "family",
                "household_size": 4,
                "income_source": "business",
                "occupation": "Managing Partner (Textile Exports)",
                "employer_or_institution": "Ravi Knitwear Exports",
                "monthly_income": 460000,
                "move_in_date": start_date.isoformat(),
                "intended_months": 11,
                "guarantors": guarantors,
                "match_score": 93,
                "score_breakdown": {"affordability": 35, "occupancy_fit": 20, "refs_proof": 20, "verification": 18},
            }
        )
        .execute()
        .data[0]
    )

    monthly_rent = float(dual_lahore_prop["rent_amount"])
    security_deposit = monthly_rent * 2
    lease_row = (
        sb.table("leases")
        .insert(
            {
                "property_id": dual_lahore_prop["id"],
                "application_id": app_row["id"],
                "landlord_id": landlord["id"],
                "tenant_id": tenant["id"],
                "jurisdiction": "punjab",
                "status": "active",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "monthly_rent": monthly_rent,
                "security_deposit": security_deposit,
                "advance_rent": monthly_rent,
                "annual_increment_pct": 10.0,
                "payment_due_day": 5,
                "notice_period_days": 30,
                "signed_at": (now_utc - timedelta(days=315)).isoformat(),
            }
        )
        .execute()
        .data[0]
    )
    lease_id = lease_row["id"]

    pdf_bytes = generate_lease_draft_pdf(
        lease_id=lease_id,
        jurisdiction="punjab",
        duration_months=11,
        start_date=start_date,
        end_date=end_date,
        monthly_rent=monthly_rent,
        security_deposit=security_deposit,
        advance_rent=monthly_rent,
        annual_increment_pct=10.0,
        payment_due_day=5,
        notice_period_days=30,
        landlord=landlord,
        tenant=tenant,
        prop=dual_lahore_prop,
        guarantors=guarantors,
    )
    draft_path = f"{lease_id}/kiraya_nama_draft.pdf"
    signed_path = f"{lease_id}/signed_estamp_lease.pdf"
    _upload_storage_bytes(sb, "leases", draft_path, pdf_bytes, "application/pdf")
    _upload_storage_bytes(sb, "leases", signed_path, pdf_bytes, "application/pdf")
    _upload_storage_bytes(sb, "vault", signed_path, pdf_bytes, "application/pdf")
    sb.table("leases").update({"draft_pdf_path": draft_path, "signed_pdf_path": signed_path}).eq("id", lease_id).execute()

    sb.table("vault_documents").insert(
        {
            "lease_id": lease_id,
            "uploaded_by": landlord["id"],
            "category": "signed_estamp_lease",
            "title": "Signed 11-Month Punjab Kiraya Nama (Gulberg III, Lahore)",
            "storage_path": signed_path,
            "metadata": {"source": "dual_lahore_seed", "jurisdiction": "punjab"},
        }
    ).execute()

    print("  [ai] Indexing Dual-Role Lahore (PRPA 2009) lease via PII Scrubber + live Modal /embed...")
    ingest_res = ingest_lease_pdf(
        lease_id=lease_id,
        pdf_bytes=pdf_bytes,
        role_names={"LANDLORD": landlord["full_name"], "TENANT": tenant["full_name"]},
        known_names=[guarantors[0]["name"], guarantors[1]["name"]],
    )
    print(f"  [ai] Indexed {ingest_res.clauses_stored} Punjab clauses ({ingest_res.total_pii_redactions} PII redactions).")

    # Pre-cached Punjab PRPA 2009 AI Audit (88/100) + Summary + Q&A
    punjab_audit = LeaseComplianceAudit(
        health_score=88,
        overall_status="compliant",
        executive_summary=(
            "This Gulberg III, Lahore 11-month Kiraya Nama complies with the Punjab Rented Premises Act, "
            "2009 (PRPA 2009) and PITRA 2015. E-Stamp Challan 32-A, Rent Registrar filing, and Punjab Police "
            "registration are verified. Because the lease expires within 2 weeks, finalize the Security Deposit "
            "Settlement statement or issue a 10% Renewal Offer."
        ),
        findings=[
            AuditFinding(
                clause_ref="Clause 4",
                clause_excerpt="11-month residential tenancy in Gulberg III, Lahore at PKR 110,000/month payable via HBL bank transfer.",
                statute_name="Punjab Rented Premises Act, 2009",
                section_number="Section 5 & Section 6",
                status="compliant",
                explanation="Meets PRPA 2009 Section 6 mandatory particulars including bank account payment channel and clear 11-month tenure.",
                recommendation="Archive Month-11 receipt upon verifying the final pending payment slip.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Security deposit of PKR 220,000 refundable upon move-out meter clearance and itemized repair settlement.",
                statute_name="Punjab Rented Premises Act, 2009",
                section_number="Section 13 & Contract Act 1872 Sec. 74",
                status="compliant",
                explanation="Supports transparent itemized deduction (PKR 4,200 LESCO arrears + PKR 5,500 verified AC repair) with net PKR 210,300 refund.",
                recommendation="Generate the signed Security Settlement Statement PDF in Rent & Handover before releasing funds.",
            ),
            AuditFinding(
                clause_ref="Clause 5",
                clause_excerpt="Registered with Lahore Rent Registrar and Punjab Police App under PITRA 2015 within 15 days.",
                statute_name="Punjab Rented Premises Act, 2009 & PITRA 2015",
                section_number="Section 9 (PRPA 2009)",
                status="compliant",
                explanation="Avoids the statutory 10% Landlord / 5% Tenant tribunal fine for unregistered Punjab tenancy agreements.",
                recommendation="If renewed for another 11 months, file the renewal addendum with the Rent Registrar within 15 days.",
            ),
        ],
    )
    punjab_summary = ThreePillarSummary(
        financials=[
            "Monthly rent: PKR 110,000 due Day 5 via HBL IBFT/Raast (10 of 11 months already paid; Month 11 pending verification).",
            "Security deposit: PKR 220,000 held; draft settlement calculates PKR 210,300 net refundable after PKR 9,700 verified deductions.",
            "Annual renewal increment: 10% (PKR 121,000/month if extended for a new 11-month term).",
        ],
        tenure_and_exit=[
            "Month 11 of 11 — expiring shortly, ready for either Security Deposit Settlement or 1-Click Lease Renewal.",
            "Move-in and move-out LESCO/SNGPL meter readings are recorded for auditable handover.",
            "30-day written notice required for early termination under PRPA 2009.",
        ],
        restrictions_and_repairs=[
            "Family residential use only; no unauthorized subletting under PRPA 2009 Section 15.",
            "Completed tenant-liable HVAC AC coil cleaning (PKR 5,500) is automatically linked to the security settlement calculator.",
        ],
        jurisdiction_note=(
            "Governed by the Punjab Rented Premises Act, 2009 (PRPA 2009) and Punjab Information of "
            "Temporary Residents Act, 2015 (15-day Rent Registrar & Punjab Police App filing)."
        ),
    )
    _seed_cached_ai_artifacts(
        sb,
        lease_id=lease_id,
        jurisdiction="punjab",
        audit=punjab_audit,
        summary=punjab_summary,
        qa_threads=[
            (
                landlord["id"],
                [
                    {
                        "role": "user",
                        "content": "Can I deduct the PKR 4,200 pending LESCO bill and PKR 5,500 AC repair from Bilal's PKR 220,000 security deposit?",
                    },
                    {
                        "role": "assistant",
                        "content": (
                            "**Yes.** Under **Clause 6** of your Gulberg III Kiraya Nama and **PRPA 2009**, documented unpaid utility bills and tenant-liable maintenance costs may be deducted from the security deposit:\n\n"
                            "- **Held deposit:** PKR 220,000\n"
                            "- **Verified LESCO move-out arrears:** -PKR 4,200\n"
                            "- **Completed tenant-liable AC servicing:** -PKR 5,500\n"
                            "- **Net refundable to Tenant:** **PKR 210,300** (ready to propose in the **Rent & Handover → Settlement** panel)."
                        ),
                        "citations": [
                            {"source_type": "lease_clause", "clause_index": 5, "excerpt": "Security deposit refundable after utility clearance and verified tenant-liable repairs."},
                            {"source_type": "statute", "statute_name": "Punjab Rented Premises Act, 2009", "section_number": "Section 13"},
                        ],
                    },
                ],
            )
        ],
    )

    # Punjab Compliance Checklist (4/5 completed)
    checklist_rows = seed_compliance_checklist(sb, lease_id=lease_id, jurisdiction="punjab", duration_months=11)
    for idx_step, step in enumerate(checklist_rows):
        if idx_step < max(1, len(checklist_rows) - 1):
            sb.table("compliance_checklists").update(
                {
                    "is_completed": True,
                    "completed_by": landlord["id"],
                    "completed_at": (now_utc - timedelta(days=305)).isoformat(),
                }
            ).eq("id", step["id"]).execute()

    # 11 Monthly Rent Payments: 10 paid + Month 11 pending_verification (1-click verify in Dual-Role!)
    payment_rows: list[dict[str, Any]] = []
    for m_idx in range(11):
        period_dt = start_date + relativedelta(months=m_idx)
        due_dt = period_dt.replace(day=5)
        period_label = period_dt.strftime("%B %Y")
        row_data: dict[str, Any] = {
            "lease_id": lease_id,
            "period_month": period_dt.month,
            "period_year": period_dt.year,
            "due_date": due_dt.isoformat(),
            "amount": monthly_rent,
            "status": "paid",
        }
        if m_idx < 10:
            tx_ref = f"IBFT-HBL-{period_dt.year}{period_dt.month:02d}04{m_idx + 10}"
            sub_iso = datetime(due_dt.year, due_dt.month, 4, 11, 0, tzinfo=timezone.utc).isoformat()
            ver_iso = datetime(due_dt.year, due_dt.month, 4, 15, 0, tzinfo=timezone.utc).isoformat()
            receipt_doc_id = None
            if m_idx == 9:
                rcpt_no = f"RCPT-{lease_id[:6].upper()}-{period_dt.year}{period_dt.month:02d}"
                rcpt_pdf = generate_rent_receipt_pdf(
                    receipt_number=rcpt_no,
                    lease_id=lease_id,
                    jurisdiction="punjab",
                    period_label=period_label,
                    due_date=due_dt,
                    amount=monthly_rent,
                    payment_method="ibft",
                    transaction_ref=tx_ref,
                    submitted_at=sub_iso,
                    verified_at=ver_iso,
                    landlord=landlord,
                    tenant=tenant,
                    prop=dual_lahore_prop,
                    notes="Verified via HBL Digital IBFT.",
                )
                rcpt_path = f"{lease_id}/receipts/{rcpt_no}.pdf"
                _upload_storage_bytes(sb, "vault", rcpt_path, rcpt_pdf, "application/pdf")
                rcpt_doc = (
                    sb.table("vault_documents")
                    .insert(
                        {
                            "lease_id": lease_id,
                            "uploaded_by": landlord["id"],
                            "category": "rent_receipt",
                            "title": f"Official Rent Receipt — {period_label}",
                            "storage_path": rcpt_path,
                            "metadata": {"receipt_number": rcpt_no, "transaction_ref": tx_ref},
                        }
                    )
                    .execute()
                    .data[0]
                )
                receipt_doc_id = rcpt_doc["id"]
            row_data.update(
                {
                    "payment_method": "ibft",
                    "transaction_ref": tx_ref,
                    "receipt_document_id": receipt_doc_id,
                    "submitted_at": sub_iso,
                    "verified_by": landlord["id"],
                    "verified_at": ver_iso,
                    "notes": "Verified on time via HBL IBFT.",
                }
            )
        else:
            tx_ref = f"RAAST-UBL-{period_dt.year}{period_dt.month:02d}0519"
            slip_png = render_raast_slip_png(
                tx_ref=tx_ref,
                from_label=f"{tenant['full_name']} (UBL Lahore)",
                to_name=landlord["full_name"],
                to_iban=landlord["iban"],
                amount_pkr=monthly_rent,
                purpose=f"Final Month (11/11) Rent — {period_label}",
            )
            slip_path = f"{lease_id}/slips/raast_{period_dt.year}_{period_dt.month:02d}.png"
            _upload_storage_bytes(sb, "vault", slip_path, slip_png, "image/png")
            row_data.update(
                {
                    "status": "pending_verification",
                    "payment_method": "raast",
                    "transaction_ref": tx_ref,
                    "proof_slip_path": slip_path,
                    "submitted_at": (now_utc - timedelta(hours=4)).isoformat(),
                    "notes": "Final month rent sent via Raast. Ready for move-out settlement or renewal.",
                }
            )
        payment_rows.append(sb.table("rent_payments").insert(row_data).execute().data[0])

    # Move-in AND Move-out Utility Handovers (LESCO & SNGPL)
    sb.table("utility_handovers").insert(
        [
            {
                "lease_id": lease_id,
                "handover_type": "move_in",
                "electricity_meter_reading": 22410.0,
                "gas_meter_reading": 6120.5,
                "pending_utility_dues": 0,
                "property_condition_notes": "Freshly painted Gulberg III upper portion; zero LESCO/SNGPL arrears at move-in.",
                "recorded_by": landlord["id"],
                "confirmed_by": tenant["id"],
                "confirmed_at": (now_utc - timedelta(days=310)).isoformat(),
            },
            {
                "lease_id": lease_id,
                "handover_type": "move_out",
                "electricity_meter_reading": 28195.0,
                "gas_meter_reading": 7042.0,
                "pending_utility_dues": 4200,
                "property_condition_notes": "Pre-vacate inspection completed; PKR 4,200 final pro-rata LESCO bill pending settlement.",
                "recorded_by": landlord["id"],
                "confirmed_by": tenant["id"],
                "confirmed_at": (now_utc - timedelta(days=1)).isoformat(),
            },
        ]
    ).execute()

    # Completed tenant-liable AC servicing ticket synced into Security Settlement
    lhr_city_id = dual_lahore_prop["city_id"]
    hvac_vendors = (
        sb.table("vendors").select("*").eq("city_id", lhr_city_id).eq("specialty", "hvac_ac").limit(1).execute().data or []
    )
    hvac_vendor_id = hvac_vendors[0]["id"] if hvac_vendors else None
    sb.table("maintenance_tickets").insert(
        {
            "lease_id": lease_id,
            "property_id": dual_lahore_prop["id"],
            "reported_by": tenant["id"],
            "description": "Routine gas top-up and indoor filter servicing for 2 split inverter ACs prior to handover.",
            "category": "hvac_ac",
            "urgency": "low",
            "responsibility": "tenant",
            "responsibility_reasoning": "Routine seasonal AC servicing and filter cleaning fall under tenant upkeep per PRPA 2009 and Clause 4.",
            "estimated_cost_min": 4500,
            "estimated_cost_max": 6500,
            "recommended_vendor_id": hvac_vendor_id,
            "assigned_vendor_id": hvac_vendor_id,
            "status": "completed",
            "approved_by": landlord["id"],
            "approved_at": (now_utc - timedelta(days=6)).isoformat(),
            "actual_cost": 5500,
            "deduct_from_security": True,
        }
    ).execute()

    # Draft Security Deposit Settlement ready to propose/settle
    sb.table("security_settlements").insert(
        {
            "lease_id": lease_id,
            "held_deposit": security_deposit,
            "unpaid_rent_deduction": 0,
            "utility_dues_deduction": 4200,
            "maintenance_deduction": 5500,
            "other_deductions": [],
            "net_refundable": security_deposit - 4200 - 5500,
            "status": "draft",
        }
    ).execute()

    # Active Chat Room for Dual-Role Landlord view
    room_row = (
        sb.table("chat_rooms")
        .insert(
            {
                "property_id": dual_lahore_prop["id"],
                "lease_id": lease_id,
                "landlord_id": landlord["id"],
                "tenant_id": tenant["id"],
                "last_message_at": (now_utc - timedelta(hours=3)).isoformat(),
            }
        )
        .execute()
        .data[0]
    )
    sb.table("chat_messages").insert(
        [
            {
                "room_id": room_row["id"],
                "sender_id": tenant["id"],
                "message_type": "payment_card",
                "content": f"Uploaded Month 11 Raast slip for PKR {int(monthly_rent):,} (Gulberg III).",
                "action_payload": {
                    "payment_id": payment_rows[-1]["id"],
                    "lease_id": lease_id,
                    "amount": monthly_rent,
                    "status": "pending_verification",
                    "transaction_ref": payment_rows[-1]["transaction_ref"],
                },
                "is_read": False,
                "created_at": (now_utc - timedelta(hours=4)).isoformat(),
            },
            {
                "room_id": room_row["id"],
                "sender_id": tenant["id"],
                "message_type": "text",
                "content": (
                    "Assalam-o-Alaikum Hamza bhai, I confirmed the move-out LESCO/SNGPL meter readings. "
                    "Could we either finalize the PKR 210,300 security refund or discuss a 10% renewal?"
                ),
                "is_read": False,
                "created_at": (now_utc - timedelta(hours=3)).isoformat(),
            },
        ]
    ).execute()

    # Admin Dispute #2 (`under_mediation`) so /admin/disputes shows Open + Under Mediation + Resolved!
    sb.table("disputes").insert(
        {
            "lease_id": lease_id,
            "property_id": dual_lahore_prop["id"],
            "raised_by": tenant["id"],
            "against_user_id": landlord["id"],
            "category": "security_deposit",
            "description": (
                "Requesting quick review of the PKR 4,200 pro-rata LESCO electricity deduction and "
                "PKR 5,500 AC servicing deduction prior to final PKR 210,300 security deposit settlement."
            ),
            "status": "under_mediation",
            "assigned_admin_id": admin_id,
            "resolution_notes": "Reviewing move-out LESCO meter snapshot and HVAC vendor invoice; both parties notified.",
        }
    ).execute()

    print(
        f"  [dual-lahore] Active Month-11 Punjab lease ({lease_id[:8].upper()}), move-out handover, "
        "settlement draft, pre-cached PRPA AI, chat & under_mediation dispute seeded cleanly."
    )


def seed_mismatch_applicant_on_female_only(
    sb: Client,
    users: dict[str, dict[str, Any]],
    female_only_prop: dict[str, Any] | None,
) -> None:
    """Seed a Bachelor Male applicant on a Female-Only listing to showcase Option A hard-mismatch screening."""
    if not female_only_prop:
        return
    applicant = users["bg_saad"]
    guarantors = [
        {
            "name": "Asif Mahmood Butt",
            "cnic": "37405-9182736-5",
            "phone": "+923005441188",
            "relation": "Elder Brother",
        },
        {
            "name": "Kamran Yousaf",
            "cnic": "37405-6654321-9",
            "phone": "+923215887766",
            "relation": "Colleague",
        },
    ]
    score, breakdown = calculate_advisory_fit_score(
        rent_amount=float(female_only_prop["rent_amount"]),
        monthly_income=180000,
        occupancy_preference=str(female_only_prop.get("occupancy_preference") or "female_only"),
        occupancy_type="bachelors",
        income_source="salaried",
        employer_or_institution="Nayatel Private Limited",
        guarantors=guarantors,
        verifications=[],
        applicant_gender="male",
    )
    sb.table("applications").insert(
        {
            "property_id": female_only_prop["id"],
            "applicant_id": applicant["id"],
            "status": "submitted",
            "occupancy_type": "bachelors",
            "applicant_gender": "male",
            "household_size": 1,
            "income_source": "salaried",
            "occupation": "Network Operations Engineer",
            "employer_or_institution": "Nayatel Private Limited",
            "monthly_income": 180000,
            "move_in_date": (date.today() + timedelta(days=7)).isoformat(),
            "intended_months": 11,
            "guarantors": guarantors,
            "additional_notes": "Applying as a single working bachelor; hoping the landlord can consider a quiet executive tenant.",
            "match_score": score,
            "score_breakdown": breakdown.model_dump(),
        }
    ).execute()
    print(
        f"  [screening] Seeded Option A hard-mismatch applicant (Bachelor Male on Female-Only listing, score={score}/100)."
    )


def seed_demo_property_reviews(
    sb: Client,
    users: dict[str, dict[str, Any]],
    pinned: dict[str, dict[str, Any]],
) -> None:
    """Seed realistic public property reviews (verified & post-visit accuracy feedback)."""
    today = date.today()
    review_specs: list[dict[str, Any]] = [
        {
            "property_id": pinned["cantt_app"]["id"],
            "reviewer_id": users["dual"]["id"],
            "rating": 5,
            "title": "Accurate listing, separate meters verified in person",
            "comment": (
                "Visited the lower portion on Tulsa Road with my family. Separate IESCO and SNGPL "
                "meters, lawn, and car porch matched the listing photos accurately."
            ),
            "condition_match": True,
            "visited_at": (today - timedelta(days=5)).isoformat(),
            "is_verified": True,
            "verification_basis": "application",
        },
        {
            "property_id": pinned["cantt_app"]["id"],
            "reviewer_id": users["bg_saad"]["id"],
            "rating": 3,
            "title": "Spacious rooms, but kitchen cabinets are older than photos",
            "comment": (
                "Good location in Rawalpindi Cantt and landlord was responsive on WhatsApp, "
                "however the kitchen woodwork and washroom tiles looked older in person than in the listing photos."
            ),
            "condition_match": False,
            "visited_at": (today - timedelta(days=3)).isoformat(),
            "is_verified": True,
            "verification_basis": "application",
        },
        {
            "property_id": pinned["dual_e11"]["id"],
            "reviewer_id": users["bg_sadia"]["id"],
            "rating": 5,
            "title": "Great semi-furnished flat & accepts Federal Govt Hiring",
            "comment": (
                "Inspected the apartment in E-11/3. Semi-furnished with ACs and wardrobes, backup "
                "generator works smoothly, and the landlord welcomed PIMS/AGPR Govt Hiring paperwork."
            ),
            "condition_match": True,
            "visited_at": (today - timedelta(days=4)).isoformat(),
            "is_verified": True,
            "verification_basis": "application",
        },
        {
            "property_id": pinned["dual_e11"]["id"],
            "reviewer_id": users["tenant"]["id"],
            "rating": 4,
            "title": "Clean building with Margalla view, slight evening parking rush",
            "comment": (
                "Visited this E-11/3 flat last week. Everything matched the description and elevator "
                "maintenance is good; visitor parking gets busy after 8 PM."
            ),
            "condition_match": True,
            "visited_at": (today - timedelta(days=6)).isoformat(),
            "is_verified": False,
            "verification_basis": None,
        },
        {
            "property_id": pinned["showcase"]["id"],
            "reviewer_id": users["tenant"]["id"],
            "rating": 5,
            "title": "Well-maintained F-10/3 upper portion with transparent landlord",
            "comment": (
                "Living here under an ICT IRRO 2001 lease. Separate meters, clean water supply, "
                "and prompt maintenance approvals through Rentillect."
            ),
            "condition_match": True,
            "visited_at": (today - timedelta(days=65)).isoformat(),
            "is_verified": True,
            "verification_basis": "lease",
        },
    ]

    if pinned.get("female_only_demo"):
        review_specs.append(
            {
                "property_id": pinned["female_only_demo"]["id"],
                "reviewer_id": users["bg_zainab"]["id"],
                "rating": 2,
                "title": "Room is older than advertised; paint needs refreshing",
                "comment": (
                    "Visited after contacting the landlord. Security is decent for female tenants, "
                    "but the room furniture and bathroom fittings were much older than the listing photos suggested."
                ),
                "condition_match": False,
                "visited_at": (today - timedelta(days=2)).isoformat(),
                "is_verified": False,
                "verification_basis": None,
            }
        )

    sb.table("property_reviews").upsert(
        review_specs,
        on_conflict="property_id,reviewer_id",
    ).execute()
    print(f"  [reviews] Seeded {len(review_specs)} public property reviews (verified & post-visit feedback).")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Idempotently seed Rentillect demo accounts, multi-jurisdiction tenancies, and 50 Pakistani listings."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe existing demo-owned records before re-seeding cleanly.",
    )
    args = parser.parse_args()

    load_env()
    sb = get_client()

    print("=== Rentillect Seed 003: Demo Personas, Multi-Jurisdiction Tenancies & 50 Listings ===")
    admin_id = ensure_admin_account(sb)
    print(f"  [admin] Verified platform admin ({admin_id})")

    users = ensure_demo_users(sb)
    all_seed_ids = [u["id"] for u in users.values()]

    existing_demo_props = (
        sb.table("properties").select("id", count="exact").in_("owner_id", all_seed_ids).execute().count or 0
    )
    existing_demo_leases = (
        sb.table("leases").select("id", count="exact").in_("landlord_id", all_seed_ids).execute().count or 0
    )

    if args.reset:
        reset_demo_records(sb, all_seed_ids)
    elif existing_demo_props >= 50 and existing_demo_leases >= 3:
        print(
            f"  [idempotent] Already seeded ({existing_demo_props} demo listings, "
            f"{existing_demo_leases} multi-jurisdiction leases). Pass --reset to cleanly wipe and re-seed."
        )
        return
    elif existing_demo_props > 0 or existing_demo_leases > 0:
        print("  [sync] Earlier or partial demo seed detected; cleaning before full idempotent re-seed...")
        reset_demo_records(sb, all_seed_ids)

    photo_bank = ensure_cloudinary_photo_bank()
    pinned, total_seeded = seed_50_listings(sb, users, photo_bank)
    seed_pending_applicant_on_cantt(sb, users, pinned["cantt_app"])
    seed_mismatch_applicant_on_female_only(sb, users, pinned.get("female_only_demo"))
    seed_dual_incoming_applicant(sb, users, pinned["dual_e11"])
    seed_showcase_tenancy(sb, users, pinned["showcase"])
    seed_flagged_cantt_draft_lease(sb, users, pinned["flagged_cantt"], admin_id)
    seed_dual_role_lahore_tenancy(sb, users, pinned["dual_lahore"], admin_id)
    seed_demo_property_reviews(sb, users, pinned)

    # Final verification summary
    final_areas = sb.table("properties").select("area_id").in_("owner_id", all_seed_ids).execute().data or []
    distinct_areas = len({r["area_id"] for r in final_areas})
    print(
        f"\nDONE! Seeded {total_seeded} listings covering {distinct_areas}/45 seeded areas, "
        "3 public demo personas + 4 background counterparties + Admin, 3 multi-jurisdiction leases "
        "(Islamabad ICT, Flagged Lahore Cantt, Month-11 Punjab Lahore) with pre-cached Smart Lease AI, "
        "competing applicants, and 3 Admin mediation disputes."
    )


if __name__ == "__main__":
    main()
