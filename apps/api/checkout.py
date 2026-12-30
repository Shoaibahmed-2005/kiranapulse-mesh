import os
from typing import Annotated, Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from auth import current_user

router = APIRouter()


def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise HTTPException(503, "Order database is not configured")
    password = os.getenv("DATABASE_PASSWORD")
    options = {"password": password} if password is not None else {}
    try:
        return psycopg.connect(
            url,
            row_factory=dict_row,
            connect_timeout=5,
            prepare_threshold=None,
            **options,
        )
    except psycopg.OperationalError as exc:
        raise HTTPException(503, "Order database is unavailable") from exc


class BasketLine(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0, le=50, strict=True)


class Checkout(BaseModel):
    store_slug: str = Field(min_length=1, max_length=100)
    request_id: UUID
    fulfillment: Literal["pickup", "delivery"]
    items: list[BasketLine] = Field(min_length=1, max_length=50)


def require_customer(db, user_id):
    team_account = db.execute(
        """
        SELECT 1 FROM merchant_memberships WHERE user_id = %s
        UNION ALL SELECT 1 FROM platform_admins WHERE user_id = %s
        LIMIT 1
        """, (user_id, user_id),
    ).fetchone()
    if team_account:
        raise HTTPException(403, "Use a customer account for shopping and order history")


@router.get("/session/portals")
def session_portals(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        rows = db.execute(
            """
            SELECT DISTINCT portal_role AS role FROM merchant_memberships WHERE user_id = %s
            UNION SELECT 'admin' AS role FROM platform_admins WHERE user_id = %s
            """, (user_id, user_id),
        ).fetchall()
    roles = {row["role"] for row in rows}
    allowed = [f"/{role}" for role in ("admin", "seller", "partner") if role in roles]
    return {"portals": allowed or ["/orders"]}


def read_order(db, order_id: UUID):
    order = db.execute(
        """
        SELECT o.id, s.slug AS store_slug, o.fulfillment, o.status,
               o.total_paise, o.created_at,
               CASE WHEN t.captured_at IS NOT NULL THEN 'test_paid'
                    WHEN t.order_id IS NOT NULL THEN 'test_pending'
                    ELSE 'unpaid' END AS payment_status
        FROM orders o JOIN stores s ON s.id = o.store_id
        LEFT JOIN test_payments t ON t.order_id = o.id WHERE o.id = %s
        """,
        (order_id,),
    ).fetchone()
    order["items"] = db.execute(
        """
        SELECT p.sku, p.name, l.quantity, l.price_paise,
               l.reserved_store_id IS NOT NULL AS reserved
        FROM order_lines l JOIN products p ON p.id = l.product_id
        WHERE l.order_id = %s ORDER BY p.sku
        """,
        (order_id,),
    ).fetchall()
    return order


@router.post("/orders", status_code=201)
def checkout(payload: Checkout, user_id: Annotated[UUID, Depends(current_user)]):
    quantities = {line.sku: line.quantity for line in payload.items}
    if len(quantities) != len(payload.items):
        raise HTTPException(422, "Each SKU must appear once")

    with connect() as db:
        require_customer(db, user_id)
        # Serialize duplicate requests before touching inventory.
        db.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (f"{user_id}/{payload.request_id}",),
        )
        existing = db.execute(
            "SELECT id FROM orders WHERE customer_id = %s AND request_id = %s",
            (user_id, payload.request_id),
        ).fetchone()
        if existing:
            order = read_order(db, existing["id"])
            if (
                order["store_slug"] != payload.store_slug
                or order["fulfillment"] != payload.fulfillment
                or {row["sku"]: row["quantity"] for row in order["items"]} != quantities
            ):
                raise HTTPException(409, "Request ID is already used for another basket")
            return order

        store = db.execute("SELECT id FROM stores WHERE slug = %s", (payload.store_slug,)).fetchone()
        if not store:
            raise HTTPException(404, "Store not found")
        products = db.execute(
            """
            SELECT p.id, p.sku, i.price_paise, i.on_hand - i.reserved AS available
            FROM products p JOIN inventory i ON i.product_id = p.id
            WHERE i.store_id = %s AND p.sku = ANY(%s)
            ORDER BY p.id FOR UPDATE OF i
            """,
            (store["id"], list(quantities)),
        ).fetchall()
        if len(products) != len(quantities):
            raise HTTPException(422, "Every item must belong to the selected store catalogue")

        order_id = uuid4()
        total = sum(row["price_paise"] * quantities[row["sku"]] for row in products)
        status = "sourcing" if any(row["available"] < quantities[row["sku"]] for row in products) else "confirmed"
        db.execute(
            """
            INSERT INTO orders (id, customer_id, store_id, request_id, fulfillment, status, total_paise)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (order_id, user_id, store["id"], payload.request_id, payload.fulfillment, status, total),
        )
        for row in products:
            quantity = quantities[row["sku"]]
            reserved_store = store["id"] if row["available"] >= quantity else None
            if reserved_store is not None:
                db.execute(
                    "UPDATE inventory SET reserved = reserved + %s WHERE store_id = %s AND product_id = %s",
                    (quantity, reserved_store, row["id"]),
                )
            db.execute(
                """
                INSERT INTO order_lines (order_id, product_id, quantity, price_paise, reserved_store_id)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (order_id, row["id"], quantity, row["price_paise"], reserved_store),
            )
        return read_order(db, order_id)


@router.get("/orders/{order_id}")
def get_order(order_id: UUID, user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_customer(db, user_id)
        visible = db.execute(
            "SELECT 1 FROM orders WHERE id = %s AND customer_id = %s",
            (order_id, user_id),
        ).fetchone()
        if not visible:
            raise HTTPException(404, "Order not found")
        return read_order(db, order_id)


@router.get("/orders")
def list_orders(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_customer(db, user_id)
        visible = db.execute(
            "SELECT id FROM orders WHERE customer_id = %s ORDER BY created_at DESC LIMIT 100",
            (user_id,),
        ).fetchall()
        return [read_order(db, row["id"]) for row in visible]


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID, user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_customer(db, user_id)
        order = db.execute(
            "SELECT status FROM orders WHERE id = %s AND customer_id = %s FOR UPDATE",
            (order_id, user_id),
        ).fetchone()
        if not order:
            raise HTTPException(404, "Order not found")
        if order["status"] == "cancelled":
            return read_order(db, order_id)
        if order["status"] not in {"confirmed", "sourcing"}:
            raise HTTPException(409, "This order can no longer be cancelled")
        if db.execute("SELECT 1 FROM test_payments WHERE order_id = %s", (order_id,)).fetchone():
            raise HTTPException(409, "A test payment attempt exists. Contact the shop to resolve it.")
        db.execute(
            """
            UPDATE inventory i SET reserved = i.reserved - l.quantity
            FROM order_lines l
            WHERE l.order_id = %s AND i.store_id = l.reserved_store_id AND i.product_id = l.product_id
            """,
            (order_id,),
        )
        db.execute("UPDATE order_lines SET reserved_store_id = NULL WHERE order_id = %s", (order_id,))
        db.execute(
            "UPDATE relay_attempts SET status = 'cancelled' WHERE order_id = %s AND status IN ('offered', 'accepted')",
            (order_id,),
        )
        db.execute("UPDATE orders SET status = 'cancelled' WHERE id = %s", (order_id,))
        return read_order(db, order_id)
