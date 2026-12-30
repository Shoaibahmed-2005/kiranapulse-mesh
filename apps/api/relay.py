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


def offer_next(db, order_id, product_id):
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
               origin.longitude AS origin_lng, origin.relay_radius_m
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
    ranked = sorted(
        (distance_meters(float(row["origin_lat"]), float(row["origin_lng"]),
                         float(row["latitude"]), float(row["longitude"])), row["id"], int(row["relay_radius_m"]))
        for row in candidates
    )
    if not ranked or ranked[0][0] > ranked[0][2]:
        return None
    attempt = uuid4()
    ttl_seconds = max(5, int(os.getenv("RELAY_OFFER_TTL_SECONDS", "30")))
    db.execute(
        """
        INSERT INTO relay_attempts (id, order_id, product_id, partner_id, status, expires_at)
        VALUES (%s, %s, %s, %s, 'offered', clock_timestamp() + make_interval(secs => %s))
        """, (attempt, order_id, product_id, ranked[0][1], ttl_seconds),
    )
    return attempt


@router.get("/merchant/orders")
def merchant_orders(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_merchant(db, user_id, "seller")
        visible = db.execute(
            """
            SELECT o.id FROM orders o JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role = 'seller'
            WHERE m.user_id = %s ORDER BY o.created_at DESC LIMIT 100
            """, (user_id,),
        ).fetchall()
        return [read_order(db, row["id"]) for row in visible]


@router.post("/merchant/orders/{order_id}/source")
def source(order_id: UUID, user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_merchant(db, user_id, "seller")
        order = db.execute(
            """
            SELECT o.status FROM orders o JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role = 'seller'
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
        return {"attempts": [offer_next(db, order_id, line["product_id"]) for line in lines]}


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
            JOIN merchant_memberships m ON m.store_id = o.store_id AND m.portal_role = 'seller'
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
    with connect() as db:
        require_merchant(db, user_id, "partner")
        return db.execute(
            """
            SELECT r.id, p.sku, p.name, l.quantity, r.expires_at, s.name AS selling_store
            FROM relay_attempts r
            JOIN merchant_memberships m ON m.store_id = r.partner_id AND m.portal_role = 'partner'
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
            JOIN merchant_memberships m ON m.store_id = r.partner_id AND m.portal_role = 'partner'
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
