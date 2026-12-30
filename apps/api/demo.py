"""Demo-only sandbox controls for KiranaPulse Mesh.

Mounted in main.py ONLY when DEMO_MODE=true. Returns 404 defensively when off.
"""

from __future__ import annotations

import os
from pathlib import Path
import threading
import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from checkout import connect, current_user
from relay import advance_expired_offers

router = APIRouter(prefix="/demo", tags=["demo"])

_reset_lock = threading.Lock()
_last_reset_at: float = 0.0
RESET_COOLDOWN_SECONDS = 10.0


def _require_demo_mode() -> None:
    if os.getenv("DEMO_MODE", "").strip().lower() != "true":
        raise HTTPException(404, "Demo mode is disabled")


def _require_staff(db, user_id: UUID) -> None:
    is_merchant = db.execute(
        "SELECT 1 FROM merchant_memberships WHERE user_id = %s LIMIT 1",
        (user_id,),
    ).fetchone()
    is_admin = db.execute(
        "SELECT 1 FROM platform_admins WHERE user_id = %s",
        (user_id,),
    ).fetchone()
    if not is_merchant and not is_admin:
        raise HTTPException(403, "Seller, partner, or admin access required")


@router.post("/relay/{offer_id}/expire-now")
def expire_offer_now(offer_id: UUID, user_id: Annotated[UUID, Depends(current_user)]):
    _require_demo_mode()
    with connect() as db:
        _require_staff(db, user_id)
        updated = db.execute(
            """
            UPDATE relay_attempts
            SET expires_at = clock_timestamp() - interval '1 second'
            WHERE id = %s AND status = 'offered'
            RETURNING id
            """,
            (offer_id,),
        ).fetchone()
        if not updated:
            raise HTTPException(404, "Active offer not found")
    advance_expired_offers()
    return {
        "ok": True,
        "offer_id": str(offer_id),
        "status": "expiring_for_failover",
    }


@router.post("/reset")
def reset_sandbox():
    global _last_reset_at
    _require_demo_mode()
    now = time.monotonic()
    with _reset_lock:
        if now - _last_reset_at < RESET_COOLDOWN_SECONDS:
            wait = round(RESET_COOLDOWN_SECONDS - (now - _last_reset_at), 1)
            raise HTTPException(429, f"Sandbox reset recently. Please wait {wait}s.")
        _last_reset_at = now

    seed_path = Path(__file__).resolve().parents[1] / "database" / "seed.sql"
    if not seed_path.exists():
        # Container layout copies database/ next to the Python files in /app.
        seed_path = Path(__file__).resolve().parent / "database" / "seed.sql"
    seed_sql = seed_path.read_text(encoding="utf-8")

    with connect() as db:
        db.execute("DELETE FROM supplier_payables")
        db.execute("DELETE FROM relay_attempts")
        db.execute("DELETE FROM test_payments")
        db.execute("DELETE FROM order_lines")
        db.execute("DELETE FROM orders")
        db.execute("DELETE FROM admin_export_log")
        db.execute(seed_sql)
        stores = db.execute("SELECT count(*) AS n FROM stores").fetchone()["n"]
        skus = db.execute("SELECT count(*) AS n FROM products").fetchone()["n"]
    return {
        "ok": True,
        "restored_stores": stores,
        "restored_skus": skus,
    }
