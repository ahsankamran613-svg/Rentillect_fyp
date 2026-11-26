"""
Rentillect — Seed 003: Demo Personas, Showcase Active Tenancy & 50 Listings (Phase 8C)

Idempotently seeds the complete viva/demo environment in Supabase + Cloudinary + Modal:
  1. 4 Accounts (3 public demo personas + preserved Admin via 000_seed_admin.py):
       - landlord@demo.rentillect.pk  (pure Landlord — 30 listings + showcase lease + pending applicant)
       - tenant@demo.rentillect.pk    (pure Tenant — linked to active showcase lease)
       - dual@demo.rentillect.pk      (Landlord + Tenant — 20 listings + pending application on Cantt listing)
       - admin@rentillect.pk          (Admin only — verified/preserved, never exposed on public /login)
  2. 50 Realistic Pakistani Listings covering ALL 45 seeded areas across all 6 cities
     and all 6 legal jurisdictions (`islamabad`, `punjab`, `sindh`, `kpk`, `balochistan`, `cantonment`),
     backed by a curated ~18-image Cloudinary photo bank under `rentillect-demo/`.
  3. 1 Pre-Populated Showcase Active Tenancy (Demo Landlord <-> Demo Tenant, Sector F-10/3 Islamabad):
       - Real ReportLab 11-month Kiraya Nama PDF stored in `leases` & `vault`
       - Real Modal `/embed` + PII-scrubbed `lease_clauses` (Smart Lease AI ready on 1st click)
       - Jurisdiction Compliance Checklist (Islamabad ICT, 3/5 complete)
       - 11 monthly `rent_payments` (2 paid with real Rent Receipt PDFs, 1 pending verification with slip, 8 upcoming)
       - Confirmed `move_in` `utility_handovers`
       - 2 `maintenance_tickets` (1 awaiting landlord approval with matched F-10 vendor; 1 completed tenant-liable repair)
       - Realtime `chat_rooms` & `chat_messages` (text + payment_card + maintenance_card)
       - 1 Sample Escalated `disputes` case with compiled ReportLab Evidence PDF for `/admin/disputes`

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
        "is_furnished": True,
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
    """Idempotently create/update the 3 demo personas and return keyed records."""
    existing_users = sb.auth.admin.list_users()
    by_email = {u.email: u for u in existing_users if u.email}

    users_out: dict[str, dict[str, Any]] = {}
    for spec in DEMO_USERS:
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
            print(f"  [auth] Created demo user {email} ({uid})")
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


def _make_sample_document_png(title: str, lines: list[str]) -> bytes:
    """Render a crisp, high-sharpness PNG document image (passes OpenCV blur/glare gates)."""
    img = np.full((640, 1000, 3), 246, dtype=np.uint8)
    # Chinar Forest header bar
    cv2.rectangle(img, (0, 0), (1000, 96), (46, 61, 15), -1)  # BGR for #0F3D2E
    cv2.rectangle(img, (24, 24), (976, 616), (170, 188, 178), 2)
    cv2.putText(img, title, (44, 62), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)

    y = 160
    for line in lines:
        cv2.putText(img, line, (48, y), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (27, 32, 19), 2, cv2.LINE_AA)
        y += 54

    # Add crisp grid/seal geometry to ensure high Laplacian sharpness
    cv2.rectangle(img, (760, 470), (940, 580), (46, 61, 15), 2)
    cv2.putText(img, "VERIFIED", (785, 535), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (46, 61, 15), 2, cv2.LINE_AA)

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
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["ups_solar", "sweet_water", "parking", "servant_quarter", "lawn"],
            "street_address": "Bungalow 12-A (Lower Portion), Tulsa Road, Rawalpindi Cantt",
            "owner_key": "landlord",
            "is_pending_app_target": True,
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
        "is_furnished": furnished,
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
) -> tuple[dict[str, Any], dict[str, Any], int]:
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
        }
        specs_to_insert.append((city, area, spec))

    assert len(specs_to_insert) == 50, f"Expected 50 specs, got {len(specs_to_insert)}"

    showcase_prop: dict[str, Any] | None = None
    pending_target_prop: dict[str, Any] | None = None
    today = date.today()

    for idx, (city, area, spec) in enumerate(specs_to_insert):
        owner = users[spec["owner_key"]]
        # Deterministic slight coordinate offset so MapLibre pins never overlap identically
        lat_offset = (((idx * 17) % 11) - 5) * 0.0014
        lng_offset = (((idx * 23) % 11) - 5) * 0.0016
        if spec.get("jitter_extra"):
            lat_offset += 0.0045
            lng_offset -= 0.0038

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
            "is_furnished": spec["is_furnished"],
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
            showcase_prop = inserted
        if spec.get("is_pending_app_target"):
            pending_target_prop = inserted

    assert showcase_prop is not None and pending_target_prop is not None
    print("  [listings] Seeded 50 realistic Pakistani listings across all 45 areas & 6 jurisdictions.")
    return showcase_prop, pending_target_prop, 50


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
    )
    app_row = (
        sb.table("applications")
        .insert(
            {
                "property_id": cantt_prop["id"],
                "applicant_id": applicant["id"],
                "status": "shortlisted",
                "occupancy_type": "family",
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

    # Generate crisp sample CNIC front/back images in private `verification-docs` bucket
    for doc_type, headline, lines in [
        (
            "cnic_front",
            "NADRA PAKISTAN — SMART NATIONAL IDENTITY CARD (DEMO)",
            [
                f"Name: {applicant['full_name']}",
                f"Father Name: {applicant['father_or_husband_name']}",
                f"Identity Number: {applicant['cnic']}",
                "Date of Birth: 14-08-1991   |   Date of Expiry: 14-08-2031",
                "Gender: M   |   Country of Stay: Pakistan",
            ],
        ),
        (
            "cnic_back",
            "NADRA PAKISTAN — PERMANENT ADDRESS RECORD (DEMO)",
            [
                f"Identity Number: {applicant['cnic']}",
                f"Permanent Address: {applicant['permanent_address']}",
                "District: Lahore   |   Tehsil: Gulberg",
                "Issuing Authority: NADRA Registrar General",
            ],
        ),
    ]:
        png_bytes = _make_sample_document_png(headline, lines)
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

    print("  [screening] Seeded pending shortlisted applicant with verified CNIC docs on Rawalpindi Cantt listing.")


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

    for doc_type, headline, lines in [
        (
            "cnic_front",
            "NADRA PAKISTAN — SMART NATIONAL IDENTITY CARD (DEMO)",
            [
                f"Name: {tenant['full_name']}",
                f"Father Name: {tenant['father_or_husband_name']}",
                f"Identity Number: {tenant['cnic']}",
                "Date of Birth: 22-03-1993   |   Date of Expiry: 22-03-2033",
                "Gender: F   |   Country of Stay: Pakistan",
            ],
        ),
        (
            "cnic_back",
            "NADRA PAKISTAN — PERMANENT ADDRESS RECORD (DEMO)",
            [
                f"Identity Number: {tenant['cnic']}",
                f"Permanent Address: {tenant['permanent_address']}",
                "District: Rawalpindi   |   Tehsil: Rawalpindi",
                "Issuing Authority: NADRA Registrar General",
            ],
        ),
    ]:
        png_bytes = _make_sample_document_png(headline, lines)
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
            "landlord": landlord["full_name"],
            "tenant": tenant["full_name"],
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
            slip_png = _make_sample_document_png(
                "RAAST INSTANT PAYMENT RECEIPT (DEMO)",
                [
                    f"Transaction Ref: {tx_ref}",
                    f"From: {tenant['full_name']} (SCB Pakistan)",
                    f"To: {landlord['full_name']} ({landlord['iban']})",
                    f"Amount: PKR {int(monthly_rent):,}",
                    f"Purpose: Monthly Rent — {period_label} (Sector F-10/3)",
                ],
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
        "chat room, and escalated Admin dispute seeded cleanly."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Idempotently seed Rentillect demo accounts, showcase tenancy, and 50 Pakistani listings."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe existing demo-owned records before re-seeding cleanly.",
    )
    args = parser.parse_args()

    load_env()
    sb = get_client()

    print("=== Rentillect Seed 003: Demo Personas, Showcase Tenancy & 50 Listings ===")
    admin_id = ensure_admin_account(sb)
    print(f"  [admin] Verified platform admin ({admin_id})")

    users = ensure_demo_users(sb)
    demo_ids = [u["id"] for u in users.values()]

    existing_demo_props = (
        sb.table("properties").select("id", count="exact").in_("owner_id", demo_ids).execute().count or 0
    )
    existing_demo_leases = (
        sb.table("leases").select("id", count="exact").in_("landlord_id", demo_ids).execute().count or 0
    )

    if args.reset:
        reset_demo_records(sb, demo_ids)
    elif existing_demo_props >= 50 and existing_demo_leases >= 1:
        print(
            f"  [idempotent] Already seeded ({existing_demo_props} demo listings, "
            f"{existing_demo_leases} showcase lease). Pass --reset to cleanly wipe and re-seed."
        )
        return
    elif existing_demo_props > 0 or existing_demo_leases > 0:
        print("  [sync] Partial demo seed detected; cleaning before full idempotent re-seed...")
        reset_demo_records(sb, demo_ids)

    photo_bank = ensure_cloudinary_photo_bank()
    showcase_prop, cantt_prop, total_seeded = seed_50_listings(sb, users, photo_bank)
    seed_pending_applicant_on_cantt(sb, users, cantt_prop)
    seed_showcase_tenancy(sb, users, showcase_prop)

    # Final verification summary
    final_areas = sb.table("properties").select("area_id").in_("owner_id", demo_ids).execute().data or []
    distinct_areas = len({r["area_id"] for r in final_areas})
    print(
        f"\nDONE! Seeded {total_seeded} listings covering {distinct_areas}/45 seeded areas, "
        "3 public demo personas + Admin, showcase active tenancy with Modal-indexed clauses, "
        "and 1 Admin mediation dispute."
    )


if __name__ == "__main__":
    main()
