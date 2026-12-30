"""Seed local demo email/password accounts for KiranaPulse (no AWS Cognito).

Idempotent: safe to run multiple times inside the API container or locally
with DATABASE_URL set.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from local_auth import hash_password  # noqa: E402

DEMO_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "Password123!")

DEMO_ACCOUNTS = [
    ("customer@kirana.local", "customer", None),
    ("seller@kirana.local", "seller", "senthil-stores"),
    ("partner@kirana.local", "partner", "murugan-provision"),
    ("admin@kirana.local", "admin", None),
]


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    password = os.getenv("DATABASE_PASSWORD")
    opts = {"password": password} if password is not None else {}
    pw_hash = hash_password(DEMO_PASSWORD)

    with psycopg.connect(database_url, row_factory=dict_row, **opts) as db:
        for email, role, store_slug in DEMO_ACCOUNTS:
            row = db.execute(
                "SELECT id FROM local_users WHERE email = %s", (email,)
            ).fetchone()
            if row:
                user_id = row["id"]
            else:
                user_id = str(uuid4())
                db.execute(
                    "INSERT INTO local_users (id, email, password_hash) VALUES (%s, %s, %s)",
                    (user_id, email, pw_hash),
                )
            if role in ("seller", "partner") and store_slug:
                db.execute(
                    """
                    INSERT INTO merchant_memberships (user_id, store_id, portal_role)
                    SELECT %s::uuid, id, %s FROM stores WHERE slug = %s
                    ON CONFLICT (user_id, store_id) DO NOTHING
                    """,
                    (user_id, role, store_slug),
                )
            elif role == "admin":
                db.execute(
                    """
                    INSERT INTO platform_admins (user_id) VALUES (%s::uuid)
                    ON CONFLICT (user_id) DO NOTHING
                    """,
                    (user_id,),
                )
    print("Seeded local demo users: customer/seller/partner/admin@kirana.local")


if __name__ == "__main__":
    main()
