import csv
from io import StringIO
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from checkout import connect, current_user

router = APIRouter(prefix="/admin")
Dataset = Literal["customers", "selling-stores", "partners", "orders"]

EXPORTS = {
    "orders": (
        ("order_id", "customer_id", "store", "status", "fulfillment",
         "total_paise", "test_paid", "created_at"),
        """
        SELECT o.id AS order_id, o.customer_id, s.name AS store, o.status, o.fulfillment,
               o.total_paise, p.captured_at IS NOT NULL AS test_paid, o.created_at
        FROM orders o JOIN stores s ON s.id = o.store_id
        LEFT JOIN test_payments p ON p.order_id = o.id
        ORDER BY o.created_at DESC, o.id DESC
        """,
    ),
    "customers": (
        ("customer_id", "orders", "completed_orders"),
        """
        SELECT customer_id, count(*) AS orders,
               count(*) FILTER (WHERE status = 'completed') AS completed_orders
        FROM orders GROUP BY customer_id ORDER BY customer_id
        """,
    ),
    "selling-stores": (
        ("slug", "name", "orders", "completed_orders"),
        """
        SELECT s.slug, s.name, count(o.id) AS orders,
               count(o.id) FILTER (WHERE o.status = 'completed') AS completed_orders
        FROM stores s JOIN orders o ON o.store_id = s.id GROUP BY s.id ORDER BY s.slug
        """,
    ),
    "partners": (
        ("slug", "name", "offers", "accepted_offers"),
        """
        SELECT s.slug, s.name, count(r.id) AS offers,
               count(r.id) FILTER (WHERE r.status = 'accepted') AS accepted_offers
        FROM stores s JOIN relay_attempts r ON r.partner_id = s.id GROUP BY s.id ORDER BY s.slug
        """,
    ),
}


def require_admin(db, user_id):
    if not db.execute("SELECT 1 FROM platform_admins WHERE user_id = %s", (user_id,)).fetchone():
        raise HTTPException(403, "Platform admin access required")


def spreadsheet_cell(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


@router.get("/summary")
def summary(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_admin(db, user_id)
        summary = db.execute(
            """
            SELECT count(DISTINCT customer_id) AS customers, count(*) AS orders,
                   count(*) FILTER (WHERE status = 'completed') AS completed_orders,
                   count(*) FILTER (WHERE status = 'cancelled') AS cancelled_orders,
                   (SELECT count(*) FROM stores) AS stores,
                   (SELECT count(*) FROM relay_attempts WHERE status = 'accepted') AS accepted_relays,
                   count(*) FILTER (WHERE status = 'sourcing') AS sourcing_orders,
                   count(*) FILTER (WHERE status IN ('confirmed', 'ready')) AS fulfillment_orders,
                   (SELECT count(*) FROM relay_attempts WHERE status = 'offered'
                    AND expires_at > clock_timestamp()) AS active_offers,
                   (SELECT COALESCE(sum(commission_paise), 0)::bigint FROM test_payments
                    WHERE captured_at IS NOT NULL) AS test_earnings_paise,
                   (SELECT COALESCE(sum(amount_paise), 0)::bigint FROM test_payments
                    WHERE captured_at IS NOT NULL) AS captured_sales_paise
            FROM orders
            """
        ).fetchone()
        summary["daily_orders"] = db.execute(
            """
            WITH days AS (
                SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date - n AS day
                FROM generate_series(0, 6) AS series(n)
            )
            SELECT d.day, count(o.id) AS placed,
                   count(o.id) FILTER (WHERE o.status = 'completed') AS completed
            FROM days d LEFT JOIN orders o
              ON o.created_at >= (d.day::timestamp AT TIME ZONE 'Asia/Kolkata')
             AND o.created_at < ((d.day + 1)::timestamp AT TIME ZONE 'Asia/Kolkata')
            GROUP BY d.day ORDER BY d.day
            """
        ).fetchall()
        summary["recent_customers"] = db.execute(
            """
            SELECT customer_id, count(*) AS orders,
                   count(*) FILTER (WHERE status = 'completed') AS completed_orders,
                   max(created_at) AS last_order_at
            FROM orders GROUP BY customer_id
            ORDER BY last_order_at DESC, customer_id LIMIT 10
            """
        ).fetchall()
        summary["recent_orders"] = db.execute(
            """
            SELECT left(o.id::text, 8) AS reference, s.name AS store, o.status, o.fulfillment,
                   o.total_paise, o.created_at, p.captured_at IS NOT NULL AS test_paid
            FROM orders o JOIN stores s ON s.id = o.store_id
            LEFT JOIN test_payments p ON p.order_id = o.id
            ORDER BY o.created_at DESC, o.id DESC LIMIT 10
            """
        ).fetchall()
        return summary


@router.get("/exports/{dataset}")
def export(dataset: Dataset, user_id: Annotated[UUID, Depends(current_user)]):
    columns, query = EXPORTS[dataset]
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(columns)
    with connect() as db:
        require_admin(db, user_id)
        rows = db.execute(query).fetchall()
        for row in rows:
            writer.writerow(spreadsheet_cell(row[column]) for column in columns)
        db.execute(
            "INSERT INTO admin_export_log (admin_id, dataset, row_count) VALUES (%s, %s, %s)",
            (user_id, dataset, len(rows)),
        )
    return Response(output.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="kiranapulse-{dataset}.csv"',
        "Cache-Control": "no-store",
    })


class MembershipGrant(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    store_slug: str = Field(min_length=1, max_length=100)
    portal_role: Literal["seller", "partner"]


class MembershipRevoke(BaseModel):
    user_id: UUID
    store_slug: str = Field(min_length=1, max_length=100)


@router.get("/memberships")
def list_memberships(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_admin(db, user_id)
        stores = db.execute("SELECT slug, name FROM stores ORDER BY name").fetchall()
        memberships = db.execute(
            """
            SELECT m.user_id, u.email, s.slug AS store_slug, s.name AS store_name, m.portal_role
            FROM merchant_memberships m
            JOIN stores s ON s.id = m.store_id
            LEFT JOIN local_users u ON u.id = m.user_id
            ORDER BY s.name, m.portal_role, u.email
            """
        ).fetchall()
        return {"stores": stores, "memberships": memberships}


@router.post("/memberships", status_code=201)
def grant_membership(body: MembershipGrant, user_id: Annotated[UUID, Depends(current_user)]):
    email = body.email.strip().lower()
    with connect() as db:
        require_admin(db, user_id)
        account = db.execute(
            "SELECT id, email FROM local_users WHERE email = %s",
            (email,),
        ).fetchone()
        if not account:
            raise HTTPException(404, "No registered account found for that email")
        store = db.execute(
            "SELECT id, slug, name FROM stores WHERE slug = %s",
            (body.store_slug,),
        ).fetchone()
        if not store:
            raise HTTPException(404, "Store not found")
        db.execute(
            """
            INSERT INTO merchant_memberships (user_id, store_id, portal_role)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, store_id) DO UPDATE SET portal_role = EXCLUDED.portal_role
            """,
            (account["id"], store["id"], body.portal_role),
        )
        return {
            "user_id": str(account["id"]),
            "email": account["email"],
            "store_slug": store["slug"],
            "store_name": store["name"],
            "portal_role": body.portal_role,
        }


@router.post("/memberships/revoke")
def revoke_membership(body: MembershipRevoke, user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        require_admin(db, user_id)
        store = db.execute("SELECT id FROM stores WHERE slug = %s", (body.store_slug,)).fetchone()
        if not store:
            raise HTTPException(404, "Store not found")
        deleted = db.execute(
            "DELETE FROM merchant_memberships WHERE user_id = %s AND store_id = %s",
            (body.user_id, store["id"]),
        )
        if not deleted.rowcount:
            raise HTTPException(404, "Membership not found")
        return {"revoked": True}
