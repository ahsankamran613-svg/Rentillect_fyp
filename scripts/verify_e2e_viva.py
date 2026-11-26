"""
Rentillect — 12-Step E2E Viva Acceptance Test Verifier (Phase 8D)

Exercises the live end-to-end Pakistani rental lifecycle against either:
  - In-process FastAPI ASGI app (`--mode local`, default)
  - Any live HTTPS deployment (`--api-url https://<backend>.vercel.app/api/v1`)

Validates all 4 accounts (Landlord, Tenant, Dual-Role, Admin), 50 seeded
listings across 6 jurisdictions, self-dealing guard, Cantonment auto-tagging,
CNIC verification drawer, Showcase 11-month lease & compliance checklist,
Smart Lease AI (Summary, Semantic Search, Roman Urdu Q&A, Lease vs. Law Audit),
Rent Ledger & Receipts, Maintenance Triage, Chat FTS, and Admin Disputes Console.

Usage:
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe scripts\\verify_e2e_viva.py
  D:\\Rentillect_fyp\\backend\\.venv\\Scripts\\python.exe scripts\\verify_e2e_viva.py --api-url https://rentillect-api.vercel.app/api/v1
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from supabase import create_client

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))


def load_env() -> None:
    env_path = ROOT_DIR / "backend" / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def sign_in_supabase(email: str, password: str) -> str:
    """Authenticate against Supabase Auth and return a real user JWT access token."""
    url = os.environ["SUPABASE_URL"].strip()
    # Prefer anon key from frontend/.env.local if available, else service key works for sign_in_with_password
    fe_env = ROOT_DIR / "frontend" / ".env.local"
    anon_key = ""
    if fe_env.exists():
        for line in fe_env.read_text(encoding="utf-8").splitlines():
            if line.startswith("NEXT_PUBLIC_SUPABASE_ANON_KEY="):
                anon_key = line.split("=", 1)[1].strip()
                break
    key = anon_key or os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip()
    sb = create_client(url, key)
    res = sb.auth.sign_in_with_password({"email": email, "password": password})
    assert res.session and res.session.access_token, f"Failed to sign in {email}"
    return res.session.access_token


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def run_suite(client: httpx.Client, api_prefix: str) -> None:
    def url(path: str) -> str:
        return f"{api_prefix.rstrip('/')}/{path.lstrip('/')}"

    print("\n[1/12] Health check & 50-listing multi-jurisdiction discovery ...")
    r = client.get(url("/health"))
    assert r.status_code == 200, f"Health failed: {r.status_code} {r.text}"
    h = r.json()
    assert h["status"] == "ok" and h["db"] == "connected" and h["cities_count"] == 6, h
    props_r = client.get(url("/properties"), params={"page": 1, "page_size": 50})
    assert props_r.status_code == 200, props_r.text
    props_data = props_r.json()
    assert props_data["total"] >= 49, f"Expected >=49 active listings, got {props_data['total']}"
    cantt_r = client.get(url("/properties"), params={"jurisdiction": "cantonment", "page_size": 20})
    assert cantt_r.status_code == 200 and cantt_r.json()["total"] >= 10
    print(f"  OK -> Health ok (6 cities), {props_data['total']} active listings, {cantt_r.json()['total']} cantonment listings.")

    print("\n[2/12] Authenticating all 4 personas & testing Admin RBAC guard ...")
    tok_landlord = sign_in_supabase("landlord@demo.rentillect.pk", "DemoLandlord#2026")
    tok_tenant = sign_in_supabase("tenant@demo.rentillect.pk", "DemoTenant#2026")
    tok_dual = sign_in_supabase("dual@demo.rentillect.pk", "DemoDual#2026")
    tok_admin = sign_in_supabase(
        os.getenv("ADMIN_EMAIL", "admin@rentillect.pk"),
        os.getenv("ADMIN_PASSWORD", "RentillectAdmin#2026"),
    )

    me_l = client.get(url("/profiles/me"), headers=auth_headers(tok_landlord)).json()
    me_t = client.get(url("/profiles/me"), headers=auth_headers(tok_tenant)).json()
    me_d = client.get(url("/profiles/me"), headers=auth_headers(tok_dual)).json()
    me_a = client.get(url("/profiles/me"), headers=auth_headers(tok_admin)).json()

    assert me_l["roles"] == ["landlord"], me_l["roles"]
    assert me_t["roles"] == ["tenant"], me_t["roles"]
    assert set(me_d["roles"]) == {"landlord", "tenant"}, me_d["roles"]
    assert "admin" in me_a["roles"], me_a["roles"]

    # Non-admin attempting admin self-grant or admin console must get 403
    assert client.post(url("/profiles/me/roles"), headers=auth_headers(tok_tenant), json={"role": "admin"}).status_code == 403
    assert client.get(url("/admin/disputes"), headers=auth_headers(tok_tenant)).status_code == 403
    assert client.get(url("/admin/disputes"), headers=auth_headers(tok_landlord)).status_code == 403
    print("  OK -> All 4 accounts authenticated; Admin RBAC strictly enforced (403 for non-admins).")

    print("\n[3/12] Testing Dual-Role self-dealing rejection ...")
    dual_props = client.get(url("/properties/mine"), headers=auth_headers(tok_dual)).json()
    active_dual_prop = next(p for p in dual_props if p["status"] == "active")
    self_deal = client.post(
        url("/applications"),
        headers=auth_headers(tok_dual),
        json={
            "property_id": active_dual_prop["id"],
            "occupancy_type": "family",
            "household_size": 2,
            "income_source": "salaried",
            "occupation": "Engineer",
            "employer_or_institution": "Test Co",
            "monthly_income": 300000,
            "move_in_date": "2026-12-15",
            "intended_months": 11,
            "guarantors": [
                {"name": "Ref One", "cnic": "61101-1234567-1", "phone": "+923001112233", "relation": "Brother"},
                {"name": "Ref Two", "cnic": "61101-7654321-2", "phone": "+923004445566", "relation": "Friend"},
            ],
        },
    )
    assert self_deal.status_code == 400, f"Expected 400 self-dealing block, got {self_deal.status_code} {self_deal.text}"
    print("  OK -> Dual-role self-dealing rejected with HTTP 400.")

    print("\n[4/12] Testing Rawalpindi Cantt auto-jurisdiction tagging (create + cleanup) ...")
    cities = client.get(url("/locations/cities")).json()
    rwp = next(c for c in cities if c["name"] == "Rawalpindi")
    rwp_areas = client.get(url(f"/locations/cities/{rwp['id']}/areas")).json()
    cantt_area = next(a for a in rwp_areas if a["name"] == "Rawalpindi Cantt")
    created_prop = client.post(
        url("/properties"),
        headers=auth_headers(tok_dual),
        json={
            "title": "E2E Smoke Cantt Upper Portion (Auto-Cleaned)",
            "description": "Temporary verification listing for Cantonment auto-tagging.",
            "property_type": "upper_portion",
            "status": "draft",
            "city_id": rwp["id"],
            "area_id": cantt_area["id"],
            "street_address": "House 99, Cantt Verification Lane",
            "latitude": cantt_area["center_lat"],
            "longitude": cantt_area["center_lng"],
            "area_size": 10,
            "area_unit": "marla",
            "rent_amount": 95000,
            "security_deposit_months": 2,
            "advance_rent_months": 1,
            "bedrooms": 3,
            "bathrooms": 3,
            "occupancy_preference": "family_only",
            "electricity_meter": "separate",
            "gas_meter": "separate",
            "amenities": ["parking"],
        },
    )
    assert created_prop.status_code in (200, 201), created_prop.text
    cp = created_prop.json()
    assert cp["jurisdiction"] == "cantonment", f"Expected cantonment, got {cp['jurisdiction']}"
    # Clean up temporary property
    del_r = client.delete(url(f"/properties/{cp['id']}"), headers=auth_headers(tok_dual))
    assert del_r.status_code in (200, 204), del_r.text
    print("  OK -> Rawalpindi Cantt auto-tagged `cantonment` server-side and cleaned up.")

    print("\n[5/12] Inspecting Landlord screening queue & verified CNIC drawer ...")
    l_apps = client.get(url("/landlord/applications"), headers=auth_headers(tok_landlord)).json()
    shortlisted = next((a for a in l_apps if a["status"] == "shortlisted"), None)
    assert shortlisted is not None, f"Expected seeded shortlisted applicant, got {[a['status'] for a in l_apps]}"
    verifs = client.get(
        url(f"/applications/{shortlisted['id']}/verifications"),
        headers=auth_headers(tok_landlord),
    ).json()
    assert len(verifs) >= 2 and all(v["status"] == "verified" and v["signed_url"] for v in verifs)
    print(f"  OK -> Shortlisted applicant score={shortlisted['match_score']}, {len(verifs)} verified CNIC docs with signed URLs.")

    print("\n[6/12] Inspecting Showcase Active Lease, Islamabad Checklist & Vault ...")
    t_leases = client.get(url("/leases"), headers=auth_headers(tok_tenant)).json()
    active_lease = next((l for l in t_leases if l["status"] == "active"), None)
    assert active_lease is not None, "Expected active showcase lease for Demo Tenant"
    lease_id = active_lease["id"]
    lease_detail = client.get(url(f"/leases/{lease_id}"), headers=auth_headers(tok_tenant)).json()
    assert lease_detail["jurisdiction"] == "islamabad"
    assert lease_detail["signed_pdf_url"]
    assert lease_detail["compliance_total"] == 5 and lease_detail["compliance_completed"] >= 3
    print(
        f"  OK -> Active lease {lease_id[:8].upper()} ({lease_detail['jurisdiction']}), "
        f"compliance {lease_detail['compliance_completed']}/{lease_detail['compliance_total']}."
    )

    print("\n[7/12] Testing Smart Lease AI — 3-Pillar Summary & Semantic Clause Search ...")
    summary_r = client.get(url(f"/leases/{lease_id}/ai/summary"), headers=auth_headers(tok_tenant))
    assert summary_r.status_code == 200, f"Summary failed: {summary_r.status_code} {summary_r.text}"
    summary_env = summary_r.json()
    summary = summary_env["summary"]
    assert summary.get("financials") and summary.get("tenure_and_exit")

    search_r = client.post(
        url(f"/leases/{lease_id}/ai/search-clauses"),
        headers=auth_headers(tok_tenant),
        json={"query": "security deposit refund and monthly rent", "top_k": 3},
    )
    assert search_r.status_code == 200, search_r.text
    hits = search_r.json().get("matches", [])
    assert len(hits) >= 1, search_r.json()
    print(f"  OK -> 3-Pillar Summary loaded ({summary_env['model_used']}); Semantic Search returned {len(hits)} clause matches.")

    print("\n[8/12] Testing Smart Lease AI — Roman Urdu Q&A & Lease vs. Law Audit ...")
    qa_r = client.post(
        url(f"/leases/{lease_id}/ai/qa"),
        headers=auth_headers(tok_tenant),
        json={"question": "Is kiraya nama mein monthly rent aur notice period kitna hai?"},
    )
    assert qa_r.status_code == 200, f"Q&A failed: {qa_r.status_code} {qa_r.text}"
    qa_data = qa_r.json()
    assert len(qa_data.get("answer", "")) > 20, qa_data

    audit_r = client.post(url(f"/leases/{lease_id}/ai/audit"), headers=auth_headers(tok_tenant))
    assert audit_r.status_code == 200, f"Audit failed: {audit_r.status_code} {audit_r.text}"
    audit_env = audit_r.json()
    audit_data = audit_env["audit"]
    assert 0 <= audit_data["health_score"] <= 100 and len(audit_data.get("findings", [])) >= 1
    print(
        f"  OK -> Roman Urdu Q&A answered ({len(qa_data.get('citations', []))} citations); "
        f"Audit score={audit_data['health_score']}/100 ({len(audit_data['findings'])} findings)."
    )

    print("\n[9/12] Verifying Rent Ledger, Receipts & Move-In Utility Handover ...")
    pay_r = client.get(url(f"/leases/{lease_id}/payments"), headers=auth_headers(tok_tenant))
    assert pay_r.status_code == 200, pay_r.text
    payments = pay_r.json()["payments"]
    assert len(payments) == 11, f"Expected 11 monthly rent rows, got {len(payments)}"
    paid = [p for p in payments if p["status"] == "paid"]
    pending = [p for p in payments if p["status"] == "pending_verification"]
    assert len(paid) >= 2 and all(p.get("receipt_pdf_url") for p in paid)
    assert len(pending) >= 1 and pending[0].get("proof_slip_url")

    handovers = client.get(url(f"/leases/{lease_id}/handovers"), headers=auth_headers(tok_tenant)).json()
    assert handovers.get("move_in") and handovers["move_in"].get("confirmed_at")
    print(f"  OK -> 11 rent rows ({len(paid)} paid w/ receipt PDFs, {len(pending)} pending verification), move-in handover confirmed.")

    print("\n[10/12] Verifying Maintenance Tickets & Sector Vendor Matching ...")
    tickets = client.get(url(f"/leases/{lease_id}/tickets"), headers=auth_headers(tok_landlord)).json()
    assert any(t["status"] == "awaiting_approval" and t["responsibility"] == "landlord" for t in tickets)
    assert any(t["status"] == "completed" and t["deduct_from_security"] is True for t in tickets)
    print(f"  OK -> {len(tickets)} maintenance tickets verified (seepage awaiting approval + tenant carpentry deduction).")

    print("\n[11/12] Verifying Realtime Chat Rooms & PostgreSQL Full-Text Search ...")
    rooms = client.get(url("/chat/rooms"), headers=auth_headers(tok_tenant)).json()
    assert len(rooms) >= 1
    room_id = rooms[0]["id"]
    msgs = client.get(url(f"/chat/rooms/{room_id}/messages"), headers=auth_headers(tok_tenant)).json()
    msg_list = msgs["messages"]
    assert len(msg_list) >= 4
    fts = client.get(url(f"/chat/rooms/{room_id}/search"), headers=auth_headers(tok_tenant), params={"q": "security"}).json()
    fts_list = fts["matches"]
    assert len(fts_list) >= 1
    print(f"  OK -> Chat room {room_id[:8].upper()} has {len(msg_list)} messages; FTS 'security' returned {len(fts_list)} hit(s).")

    print("\n[12/12] Verifying Admin Mediation Console & Evidence PDF ...")
    disputes_r = client.get(url("/admin/disputes"), headers=auth_headers(tok_admin))
    assert disputes_r.status_code == 200, disputes_r.text
    disputes = disputes_r.json()
    assert len(disputes) >= 1 and disputes[0].get("evidence_pdf_url")
    users_r = client.get(url("/admin/users"), headers=auth_headers(tok_admin))
    vendors_r = client.get(url("/admin/vendors"), headers=auth_headers(tok_admin))
    assert users_r.status_code == 200 and len(users_r.json()) >= 4
    assert vendors_r.status_code == 200 and len(vendors_r.json()) >= 36
    print(
        f"  OK -> Admin sees {len(disputes)} dispute(s) with Evidence PDF signed URL, "
        f"{len(users_r.json())} users, and {len(vendors_r.json())} vendors."
    )

    print("\nALL 12 VIVA E2E ACCEPTANCE CHECKS PASSED!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Rentillect 12-Step E2E Viva Acceptance Suite.")
    parser.add_argument(
        "--api-url",
        default="",
        help="Base API URL (e.g. https://rentillect-api.vercel.app/api/v1). If omitted, runs against local FastAPI ASGI app.",
    )
    args = parser.parse_args()
    load_env()

    if args.api_url:
        print(f"Running 12-Step E2E Suite against LIVE API: {args.api_url}")
        with httpx.Client(timeout=120.0) as client:
            run_suite(client, args.api_url)
    else:
        print("Running 12-Step E2E Suite against LOCAL FastAPI ASGI app ...")
        from fastapi.testclient import TestClient  # noqa: E402
        from app.main import app  # noqa: E402

        with TestClient(app) as client:
            run_suite(client, "/api/v1")


if __name__ == "__main__":
    main()
