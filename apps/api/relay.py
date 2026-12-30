import os
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from checkout import connect, current_user, read_order
from distance import distance_meters
from packet_verification import (
    OrderedProduct,
    PacketEvidence,
    VerificationStatus,
    verify_packet,
)

router = APIRouter()


def require_merchant(db, user_id, role):
    if not db.execute(
        "SELECT 1 FROM merchant_memberships WHERE user_id = %s AND portal_role IN (%s, 'both')",
        (user_id, role),
    ).fetchone():
        raise HTTPException(403, f"Sign in with an account assigned to the {role} portal")


@router.get("/merchant/settlement")
def settlement(user_id: Annotated[UUID, Depends(current_user)], role: Literal["seller", "partner"] = "seller"):
    with connect() as db:
        require_merchant(db, user_id, role)
        return db.execute(
            """
            WITH entries AS (
                SELECT created_at, seller_id AS store_id, supplier_id AS peer_id, -amount_paise AS net
                FROM supplier_payables
                UNION ALL
                SELECT created_at, supplier_id, seller_id, amount_paise FROM supplier_payables
            )
            SELECT date_trunc('week', e.created_at AT TIME ZONE 'Asia/Kolkata')::date AS week,
                   s.name AS store, p.name AS counterparty, sum(e.net)::bigint AS net_paise
            FROM entries e JOIN merchant_memberships m ON m.store_id = e.store_id
            JOIN stores s ON s.id = e.store_id JOIN stores p ON p.id = e.peer_id
            WHERE m.user_id = %s AND m.portal_role = %s GROUP BY 1, e.store_id, e.peer_id, s.name, p.name
            ORDER BY 1 DESC, s.name, p.name
            """, (user_id, role),
        ).fetchall()


def advance_expired_offers() -> int:
    """Process a bounded batch. Order locks coordinate workers and partner responses."""
    with connect() as db:
        orders = db.execute(
            """
            SELECT o.id FROM orders o
            WHERE o.status = 'sourcing' AND EXISTS (
                SELECT 1 FROM relay_attempts r
                WHERE r.order_id = o.id AND r.status = 'offered'
                  AND r.expires_at <= clock_timestamp()
            )
            ORDER BY o.created_at, o.id LIMIT 25 FOR UPDATE SKIP LOCKED
            """
        ).fetchall()
        for order in orders:
            expired = db.execute(
                """
                UPDATE relay_attempts SET status = 'expired'
                WHERE order_id = %s AND status = 'offered' AND expires_at <= clock_timestamp()
                RETURNING product_id
                """, (order["id"],),
            ).fetchall()
            for attempt in expired:
                offer_next(db, order["id"], attempt["product_id"])
        return len(orders)


def offer_next(db, order_id, product_id, target_partner_store_id: int | None = None, radius_m: int | None = None):
    pending = db.execute(
        """
        SELECT id FROM relay_attempts
        WHERE order_id = %s AND product_id = %s AND status = 'offered'
        """, (order_id, product_id),
    ).fetchone()
    if pending:
        return pending["id"]
    candidates = db.execute(
        """
        SELECT s.id, s.latitude, s.longitude, origin.latitude AS origin_lat,
               origin.longitude AS origin_lng, origin.relay_radius_m,
               EXISTS (
                   SELECT 1 FROM store_partner_preferences pref
                   WHERE pref.selling_store_id = o.store_id AND pref.partner_store_id = s.id
               ) AS is_preferred
        FROM order_lines l
        JOIN orders o ON o.id = l.order_id
        JOIN stores origin ON origin.id = o.store_id
        JOIN inventory i ON i.product_id = l.product_id
        JOIN stores s ON s.id = i.store_id
        WHERE l.order_id = %s AND l.product_id = %s AND l.reserved_store_id IS NULL
          AND o.status = 'sourcing' AND s.id <> o.store_id AND i.on_hand - i.reserved >= l.quantity
          AND NOT EXISTS (
              SELECT 1 FROM relay_attempts r
              WHERE r.order_id = l.order_id AND r.product_id = l.product_id AND r.partner_id = s.id
          )
        """, (order_id, product_id),
    ).fetchall()
    eligible = []
    for row in candidates:
        max_radius = max(500, min(3000, int(radius_m))) if radius_m is not None else int(row["relay_radius_m"])
        dist = distance_meters(
            float(row["origin_lat"]), float(row["origin_lng"]),
            float(row["latitude"]), float(row["longitude"]),
        )
        if dist > max_radius:
            continue
        is_target = target_partner_store_id is not None and int(row["id"]) == int(target_partner_store_id)
        tier = 0 if is_target else (1 if row["is_preferred"] else 2)
        mode = "map_targeted" if is_target else ("preferred" if row["is_preferred"] else "auto")
        eligible.append((tier, dist, int(row["id"]), mode))
    if not eligible:
        return None
    eligible.sort(key=lambda item: (item[0], item[1]))
    _, _, chosen_partner_id, selection_mode = eligible[0]
    attempt = uuid4()
    ttl_seconds = max(5, int(os.getenv("RELAY_OFFER_TTL_SECONDS", "30")))
    db.execute(
        """
        INSERT INTO relay_attempts (id, order_id, product_id, partner_id, status, expires_at, selection_mode)
        VALUES (%s, %s, %s, %s, 'offered', clock_timestamp() + make_interval(secs => %s), %s)
        """, (attempt, order_id, product_id, chosen_partner_id, ttl_seconds, selection_mode),
    )
    return attempt


class SourceRequest(BaseModel):
    target_partner_store_id: int | None = None
    radius_m: int | None = Field(default=None, ge=500, le=3000)


class PreferredToggle(BaseModel):
    preferred: bool


@router.get("/merchant/partners/nearby")
def nearby_partners(
    sku: str,
    user_id: Annotated[UUID, Depends(current_user)],
    required_qty: int = 1,
    radius_m: int = 1500,
):
    clamped_radius = max(500, min(3000, radius_m))
    with connect() as db:
        require_merchant(db, user_id, "seller")
        origin = db.execute(
            """
            SELECT s.id, s.slug, s.name, s.latitude, s.longitude, s.relay_radius_m
            FROM merchant_memberships m
            JOIN stores s ON s.id = m.store_id
            WHERE m.user_id = %s AND m.portal_role IN ('seller', 'both')
            ORDER BY m.store_id LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        if not origin:
            raise HTTPException(403, "Seller store not found")
        rows = db.execute(
            """
            SELECT s.id, s.slug, s.name, s.latitude, s.longitude, s.area_label,
                   COALESCE((i.on_hand - i.reserved) >= %s, false) AS has_stock,
                   EXISTS (
                       SELECT 1 FROM store_partner_preferences pref
                       WHERE pref.selling_store_id = %s AND pref.partner_store_id = s.id
                   ) AS preferred
            FROM stores s
            LEFT JOIN products p ON p.sku = %s
            LEFT JOIN inventory i ON i.store_id = s.id AND i.product_id = p.id
            WHERE s.id <> %s
            """,
            (max(1, required_qty), origin["id"], sku, origin["id"]),
        ).fetchall()
    partners = []
    for row in rows:
        dist = distance_meters(
            float(origin["latitude"]), float(origin["longitude"]),
            float(row["latitude"]), float(row["longitude"]),
        )
        if dist <= clamped_radius:
            partners.append({
                "id": int(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "distance_m": round(dist),
                "lat": float(row["latitude"]),
                "lng": float(row["longitude"]),
                "area_label": row["area_label"],
                "has_stock": bool(row["has_stock"]),
                "preferred": bool(row["preferred"]),
            })
    partners.sort(key=lambda p: (0 if p["preferred"] else 1, 0 if p["has_stock"] else 1, p["distance_m"]))
    return {
        "origin_store": {
            "id": int(origin["id"]),
            "slug": origin["slug"],
            "name": origin["name"],
            "lat": float(origin["latitude"]),
            "lng": float(origin["longitude"]),
            "relay_radius_m": int(origin["relay_radius_m"]),
        },
        "partners": partners,
    }


@router.post("/merchant/partners/{partner_store_id}/preferred")
def set_preferred_partner(
    partner_store_id: int,
    body: PreferredToggle,
    user_id: Annotated[UUID, Depends(current_user)],
):
    with connect() as db:
        require_merchant(db, user_id, "seller")
        origin = db.execute(
            """
            SELECT m.store_id FROM merchant_memberships m
            WHERE m.user_id = %s AND m.portal_role IN ('seller', 'both')
            ORDER BY m.store_id LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        if not origin:
            raise HTTPException(403, "Seller store not found")
        if int(origin["store_id"]) == partner_store_id:
            raise HTTPException(422, "Cannot mark your own store as a preferred partner")
        if not db.execute("SELECT 1 FROM stores WHERE id = %s", (partner_store_id,)).fetchone():
            raise HTTPException(404, "Partner store not found")
        if body.preferred:
            db.execute(
                """
                INSERT INTO store_partner_preferences (selling_store_id, partner_store_id)
                VALUES (%s, %s) ON CONFLICT DO NOTHING
                """,
                (origin["store_id"], partner_store_id),
            )
        else:
            db.execute(
                """
                DELETE FROM store_partner_preferences
                WHERE selling_store_id = %s AND partner_store_id = %s
                """,
                (origin["store_id"], partner_store_id),
            )
    return {"partner_store_id": partner_store_id, "preferred": body.preferred}


@router.get("/merchant/orders")
def merchant_orders(user_id: Annotated[UUID, Depends(current_user)]):
    advance_expired_offers()
    with connect() as db:
        require_merchant(db, user_id, "seller")
        visible = db.execute(
            """
            SELECT o.id FROM orders o JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role IN ('seller', 'both')
            WHERE m.user_id = %s ORDER BY o.created_at DESC LIMIT 100
            """, (user_id,),
        ).fetchall()
        return [read_order(db, row["id"]) for row in visible]


@router.post("/merchant/orders/{order_id}/source")
def source(
    order_id: UUID,
    user_id: Annotated[UUID, Depends(current_user)],
    body: SourceRequest | None = None,
):
    with connect() as db:
        require_merchant(db, user_id, "seller")
        order = db.execute(
            """
            SELECT o.status FROM orders o JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role IN ('seller', 'both')
            WHERE o.id = %s AND m.user_id = %s FOR UPDATE OF o
            """, (order_id, user_id),
        ).fetchone()
        if not order:
            raise HTTPException(404, "Order not found")
        if order["status"] != "sourcing":
            raise HTTPException(409, "Order is not awaiting partner stock")
        db.execute(
            """
            UPDATE relay_attempts SET status = 'expired'
            WHERE order_id = %s AND status = 'offered' AND expires_at <= clock_timestamp()
            """, (order_id,),
        )
        lines = db.execute(
            "SELECT product_id FROM order_lines WHERE order_id = %s AND reserved_store_id IS NULL",
            (order_id,),
        ).fetchall()
        target_id = body.target_partner_store_id if body else None
        radius_m = body.radius_m if body else None
        return {"attempts": [offer_next(db, order_id, line["product_id"], target_id, radius_m) for line in lines]}


@router.post("/merchant/orders/{order_id}/fulfillment/{action}")
def fulfill(
    order_id: UUID,
    action: Literal["ready", "complete"],
    user_id: Annotated[UUID, Depends(current_user)],
):
    with connect() as db:
        require_merchant(db, user_id, "seller")
        order = db.execute(
            """
            SELECT o.status, o.fulfillment FROM orders o
            JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role IN ('seller', 'both')
            WHERE o.id = %s AND m.user_id = %s FOR UPDATE OF o
            """, (order_id, user_id),
        ).fetchone()
        if not order:
            raise HTTPException(404, "Order not found")
        target = "ready" if action == "ready" else "completed"
        if order["status"] == target:
            return read_order(db, order_id)
        expected = "confirmed" if action == "ready" or order["fulfillment"] == "delivery" else "ready"
        if order["status"] != expected or (action == "ready" and order["fulfillment"] != "pickup"):
            raise HTTPException(409, "Order is not at the required fulfillment step")
        if not db.execute(
            "SELECT 1 FROM test_payments WHERE order_id = %s AND captured_at IS NOT NULL",
            (order_id,),
        ).fetchone():
            raise HTTPException(409, "Customer payment must be confirmed before fulfillment")
        if expected == "confirmed":
            lines = db.execute(
                """
                SELECT reserved_store_id, product_id, quantity FROM order_lines
                WHERE order_id = %s ORDER BY product_id, reserved_store_id
                """, (order_id,),
            ).fetchall()
            for line in lines:
                db.execute(
                    """
                    UPDATE inventory SET reserved = reserved - %s, on_hand = on_hand - %s
                    WHERE store_id = %s AND product_id = %s
                    """,
                    (line["quantity"], line["quantity"], line["reserved_store_id"], line["product_id"]),
                )
            db.execute(
                """
                INSERT INTO supplier_payables (attempt_id, seller_id, supplier_id, amount_paise)
                SELECT r.id, o.store_id, r.partner_id, l.quantity *
                       (r.unit_cost_paise + ((l.price_paise::bigint - r.unit_cost_paise) * 80 + 50) / 100)
                FROM relay_attempts r JOIN orders o ON o.id = r.order_id
                JOIN order_lines l ON l.order_id = r.order_id AND l.product_id = r.product_id
                WHERE r.order_id = %s AND r.status = 'accepted' AND r.unit_cost_paise IS NOT NULL
                ON CONFLICT (attempt_id) DO NOTHING
                """, (order_id,),
            )
        db.execute("UPDATE orders SET status = %s WHERE id = %s", (target, order_id))
        return read_order(db, order_id)


@router.get("/partner/offers")
def offers(user_id: Annotated[UUID, Depends(current_user)]):
    advance_expired_offers()
    with connect() as db:
        require_merchant(db, user_id, "partner")
        return db.execute(
            """
            SELECT r.id, p.sku, p.name, l.quantity, r.expires_at, s.name AS selling_store
            FROM relay_attempts r
            JOIN merchant_memberships m ON m.store_id = r.partner_id AND m.portal_role IN ('partner', 'both')
            JOIN order_lines l ON l.order_id = r.order_id AND l.product_id = r.product_id
            JOIN products p ON p.id = r.product_id
            JOIN orders o ON o.id = r.order_id
            JOIN stores s ON s.id = o.store_id
            WHERE m.user_id = %s AND r.status = 'offered' AND r.expires_at > clock_timestamp()
            ORDER BY r.expires_at
            """, (user_id,),
        ).fetchall()


class Decision(BaseModel):
    action: Literal["accept", "decline"]
    verified_sku: str | None = None
    unit_cost_paise: int | None = Field(default=None, gt=0, strict=True)
    barcode: str | None = None
    extracted_fields: dict | None = None


@router.post("/partner/offers/{attempt_id}/decision")
def decide(attempt_id: UUID, decision: Decision, user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_merchant(db, user_id, "partner")
        order = db.execute(
            """
            SELECT o.id, o.status FROM relay_attempts r JOIN orders o ON o.id = r.order_id
            JOIN merchant_memberships m ON m.store_id = r.partner_id AND m.portal_role IN ('partner', 'both')
            WHERE r.id = %s AND m.user_id = %s FOR UPDATE OF o
            """, (attempt_id, user_id),
        ).fetchone()
        if not order:
            raise HTTPException(404, "Offer not found")
        attempt = db.execute(
            """
            SELECT r.status, r.product_id, r.partner_id, p.sku, p.brand, p.variant, p.pack_grams,
                   l.quantity, l.price_paise,
                   r.expires_at <= clock_timestamp() AS expired
            FROM relay_attempts r JOIN products p ON p.id = r.product_id
            JOIN order_lines l ON l.order_id = r.order_id AND l.product_id = r.product_id
            WHERE r.id = %s
            """, (attempt_id,),
        ).fetchone()
        if attempt["status"] != "offered" or order["status"] != "sourcing":
            raise HTTPException(409, "Offer is no longer open")
        status = "expired" if attempt["expired"] else "declined"
        if decision.action == "accept" and not attempt["expired"]:
            if decision.barcode is not None or decision.extracted_fields is not None:
                if not attempt["brand"] or not attempt["variant"]:
                    raise HTTPException(
                        422,
                        "Product is missing brand/variant metadata required for packet verification",
                    )
                ordered = OrderedProduct(
                    sku=attempt["sku"],
                    brand=attempt["brand"],
                    variant=attempt["variant"],
                    pack_size=f"{attempt['pack_grams']} g",
                )
                verification = verify_packet(
                    ordered,
                    PacketEvidence(
                        barcode=decision.barcode,
                        extracted_fields=decision.extracted_fields,
                    ),
                )
                if verification.status != VerificationStatus.MATCHED:
                    reasons = ", ".join(r.value for r in verification.reasons)
                    raise HTTPException(
                        422,
                        f"Packet verification {verification.status.value}: {reasons}",
                    )
            elif decision.verified_sku != attempt["sku"]:
                raise HTTPException(422, "Confirmed packet must match the requested SKU")
            if decision.unit_cost_paise is None or decision.unit_cost_paise > attempt["price_paise"]:
                raise HTTPException(422, "Enter a unit cost no higher than the order price")
            quantity = attempt["quantity"]
            updated = db.execute(
                """
                UPDATE inventory SET reserved = reserved + %s
                WHERE store_id = %s AND product_id = %s AND on_hand - reserved >= %s
                """, (quantity, attempt["partner_id"], attempt["product_id"], quantity),
            )
            if updated.rowcount:
                status = "accepted"
                if os.getenv("DEMO_MODE", "").strip().lower() == "true":
                    db.execute(
                        """
                        UPDATE inventory SET on_hand = on_hand + 5
                        WHERE store_id = %s AND product_id = %s AND on_hand - reserved < 2
                        """,
                        (attempt["partner_id"], attempt["product_id"]),
                    )
                db.execute(
                    "UPDATE order_lines SET reserved_store_id = %s WHERE order_id = %s AND product_id = %s",
                    (attempt["partner_id"], order["id"], attempt["product_id"]),
                )
                db.execute(
                    """
                    UPDATE orders SET status = 'confirmed'
                    WHERE id = %s AND NOT EXISTS (
                        SELECT 1 FROM order_lines WHERE order_id = %s AND reserved_store_id IS NULL
                    )
                    """, (order["id"], order["id"]),
                )
        db.execute(
            "UPDATE relay_attempts SET status = %s, unit_cost_paise = %s WHERE id = %s",
            (status, decision.unit_cost_paise if status == "accepted" else None, attempt_id),
        )
        if status != "accepted":
            offer_next(db, order["id"], attempt["product_id"])
        return {"status": status}
