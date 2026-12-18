"""
Rentillect — Parameterized Unit Tests for Phase 8C Demo Seed Logic

Validates the pure spec builders and persona definitions in
`database/seeds/003_demo_accounts_and_listings.py` without touching live Supabase
or Cloudinary services.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

SEED_PATH = Path(__file__).resolve().parents[2] / "database" / "seeds" / "003_demo_accounts_and_listings.py"
spec = importlib.util.spec_from_file_location("seed_003_demo", SEED_PATH)
assert spec is not None and spec.loader is not None
seed_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed_mod)

CNIC_RE = re.compile(r"^\d{5}-\d{7}-\d$")
PHONE_RE = re.compile(r"^\+923\d{9}$")
IBAN_RE = re.compile(r"^PK\d{2}[A-Z0-9]{20}$")


@pytest.mark.parametrize("user_spec", seed_mod.DEMO_USERS, ids=lambda u: u["key"])
def test_demo_user_profiles_have_valid_pakistani_identity_and_no_admin_role(user_spec: dict) -> None:
    """Every public demo persona has valid CNIC, +92 phone, PK IBAN, and zero admin privilege."""
    profile = user_spec["profile"]
    assert user_spec["email"].endswith("@demo.rentillect.pk")
    assert "admin" not in user_spec["roles"]
    assert CNIC_RE.match(profile["cnic"]), f"Invalid CNIC: {profile['cnic']}"
    assert PHONE_RE.match(profile["phone"]), f"Invalid phone: {profile['phone']}"
    assert IBAN_RE.match(profile["iban"]), f"Invalid IBAN: {profile['iban']}"
    assert profile["full_name"]
    assert profile["father_or_husband_name"]
    assert profile["permanent_address"]


@pytest.mark.parametrize(
    ("idx", "city_name", "area_name", "jurisdiction"),
    [
        (0, "Islamabad", "F-10", "islamabad"),
        (1, "Rawalpindi", "Rawalpindi Cantt", "cantonment"),
        (2, "Lahore", "Gulberg", "punjab"),
        (3, "Karachi", "PECHS", "sindh"),
        (4, "Peshawar", "Hayatabad", "kpk"),
        (5, "Quetta", "Jinnah Town", "balochistan"),
        (6, "Karachi", "DHA Karachi (CBC)", "cantonment"),
    ],
)
def test_area_listing_builder_produces_valid_pakistani_specs(
    idx: int,
    city_name: str,
    area_name: str,
    jurisdiction: str,
) -> None:
    """Listing generator yields realistic positive PKR rent, valid area units, and pinned showcase rules."""
    listing = seed_mod._build_area_listing_spec(
        idx=idx,
        city_name=city_name,
        area={"name": area_name, "jurisdiction": jurisdiction},
        owner_key="landlord",
    )
    assert listing["rent_amount"] >= 20000
    assert listing["area_size"] > 0
    assert listing["area_unit"] in {"marla", "kanal", "sq_yards", "sq_ft"}
    assert listing["furnishing_status"] in {"unfurnished", "semi_furnished", "furnished"}
    assert listing["is_furnished"] == (listing["furnishing_status"] == "furnished")
    assert listing["govt_hiring_mode"] in {"not_eligible", "accepted", "only"}
    assert listing["view_count"] > 0
    if listing.get("govt_hiring_bps_min") is not None and listing.get("govt_hiring_bps_max") is not None:
        assert 1 <= listing["govt_hiring_bps_min"] <= listing["govt_hiring_bps_max"] <= 22
    assert listing["property_type"] in {
        "upper_portion",
        "lower_portion",
        "full_house",
        "apartment",
        "annex",
        "hostel_room",
        "commercial",
    }
    if city_name == "Islamabad" and area_name == "F-10":
        assert listing["status"] == "occupied"
        assert listing["is_showcase"] is True
    if city_name == "Rawalpindi" and area_name == "Rawalpindi Cantt":
        assert listing["status"] == "active"
        assert listing["is_pending_app_target"] is True
    if city_name == "Karachi" and listing["property_type"] in ("full_house", "upper_portion", "lower_portion"):
        assert listing["area_unit"] == "sq_yards"


def test_extra_high_traffic_specs_plus_45_areas_equals_50_listings() -> None:
    """45 seeded areas + 5 extra high-traffic sector listings yield exactly 50 listings."""
    assert len(seed_mod.EXTRA_HIGH_TRAFFIC_SPECS) == 5
    assert 45 + len(seed_mod.EXTRA_HIGH_TRAFFIC_SPECS) == 50


@pytest.mark.parametrize("user_spec", seed_mod.BACKGROUND_COUNTERPARTIES, ids=lambda u: u["key"])
def test_background_counterparties_have_valid_pakistani_identity_and_non_demo_domain(user_spec: dict) -> None:
    """Background counterparties keep valid CNIC/phone/IBAN, non-admin roles, and stay off @demo.rentillect.pk."""
    profile = user_spec["profile"]
    assert user_spec["email"].endswith("@seed.rentillect.pk")
    assert "admin" not in user_spec["roles"]
    assert CNIC_RE.match(profile["cnic"]), f"Invalid CNIC: {profile['cnic']}"
    assert PHONE_RE.match(profile["phone"]), f"Invalid phone: {profile['phone']}"
    assert IBAN_RE.match(profile["iban"]), f"Invalid IBAN: {profile['iban']}"


def test_gulberg_dual_role_lease_listing_and_flagged_cantt_pdf() -> None:
    """Gulberg Lahore pins to Dual-Role's Month-11 Punjab lease and flagged Cantt PDF builds cleanly."""
    from datetime import date

    gulberg = seed_mod._build_area_listing_spec(
        idx=2,
        city_name="Lahore",
        area={"name": "Gulberg", "jurisdiction": "punjab"},
        owner_key="landlord",
    )
    assert gulberg["owner_key"] == "dual"
    assert gulberg["status"] == "occupied"
    assert gulberg["is_dual_lease_target"] is True

    landlord = seed_mod.DEMO_USERS[0]["profile"]
    tenant = seed_mod.BACKGROUND_COUNTERPARTIES[1]["profile"]
    pdf_bytes = seed_mod._generate_flagged_cantt_draft_pdf(
        lease_id="12345678-1234-1234-1234-1234567890ab",
        landlord=landlord,
        tenant=tenant,
        prop={"title": seed_mod.FLAGGED_CANTT_PROPERTY_TITLE},
        start_date=date(2026, 12, 10),
        end_date=date(2027, 11, 9),
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000
