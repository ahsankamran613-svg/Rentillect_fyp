"""
Rentillect — Seed 000: Initial Platform Admin Account (Module 1 / Governance)

Idempotently creates the initial Lean Admin user in Supabase Auth, inserts
their `profiles` row, and grants `role = 'admin'` in `user_roles`.
Reads credentials from `backend/.env` or environment variables:
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, ADMIN_EMAIL, ADMIN_PASSWORD.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from supabase import Client, create_client


def load_env() -> None:
    """Load backend/.env if present so the script can be run from repo root."""
    env_path = Path(__file__).resolve().parents[2] / "backend" / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def seed_admin() -> None:
    """Create or update the initial Rentillect admin account in Supabase."""
    load_env()

    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    admin_email = os.getenv("ADMIN_EMAIL", "admin@rentillect.pk")
    admin_password = os.getenv("ADMIN_PASSWORD", "RentillectAdmin#2026")
    admin_name = os.getenv("ADMIN_FULL_NAME", "Rentillect Platform Admin")

    if not supabase_url or not service_key:
        print(
            "ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in backend/.env",
            file=sys.stderr,
        )
        sys.exit(1)

    client: Client = create_client(supabase_url, service_key)

    # Check if admin auth user already exists before creating
    existing_users = client.auth.admin.list_users()
    admin_user = next((u for u in existing_users if u.email == admin_email), None)

    if admin_user is None:
        created = client.auth.admin.create_user(
            {
                "email": admin_email,
                "password": admin_password,
                "email_confirm": True,
                "user_metadata": {"full_name": admin_name},
            }
        )
        admin_id = created.user.id
        print(f"Created Supabase Auth admin user: {admin_email} ({admin_id})")
    else:
        admin_id = admin_user.id
        print(f"Admin Auth user already exists: {admin_email} ({admin_id})")

    # Upsert profile row
    client.table("profiles").upsert(
        {
            "id": admin_id,
            "full_name": admin_name,
            "phone": "+923000000001",
            "account_status": "active",
        }
    ).execute()

    # Upsert admin role
    client.table("user_roles").upsert(
        {"user_id": admin_id, "role": "admin"},
        on_conflict="user_id,role",
    ).execute()

    print(f"Admin profile & role ('admin') verified for {admin_email}.")


if __name__ == "__main__":
    seed_admin()
