"""Integration checks against the configured local PostgreSQL database."""

from concurrent.futures import ThreadPoolExecutor
import hmac
import os
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from checkout import connect, current_user
from main import app
from relay import advance_expired_offers


def main():
    store_slug = f"test-{uuid4()}"
    partner_slug = f"{store_slug}-partner"
    closer_slug = f"{store_slug}-closer"
    customer = uuid4()
    seller, partner, admin = uuid4(), uuid4(), uuid4()
    first_id, second_id = uuid4(), uuid4()
    with connect() as db:
        db.execute(
            "INSERT INTO stores (slug, name, latitude, longitude) VALUES (%s, '=Checkout test', 0, 0)",
            (store_slug,),
        )
        db.execute(
            "INSERT INTO stores (slug, name, latitude, longitude) VALUES (%s, 'Test partner', 0.001, 0)",
            (partner_slug,),
        )
        db.execute(
            "INSERT INTO stores (slug, name, latitude, longitude) VALUES (%s, 'Closer partner', 0.0005, 0)",
            (closer_slug,),
        )
        db.execute(
            """
            INSERT INTO merchant_memberships (user_id, store_id, portal_role)
            SELECT %s, id, 'seller' FROM stores WHERE slug = %s
            UNION ALL SELECT %s, id, 'partner' FROM stores WHERE slug = %s
            """,
            (seller, store_slug, partner, partner_slug),
        )
        db.execute(
            """
            INSERT INTO inventory (store_id, product_id, price_paise, on_hand)
            SELECT s.id, p.id, 6600, 1 FROM stores s CROSS JOIN products p
            WHERE s.slug IN (%s, %s, %s) AND p.sku = 'aashirvaad-atta-1kg'
            """,
            (store_slug, partner_slug, closer_slug),
        )
        db.execute("INSERT INTO platform_admins (user_id) VALUES (%s)", (admin,))

    def payload(request_id, quantity=1):
        return {
            "store_slug": store_slug, "request_id": str(request_id),
            "fulfillment": "pickup",
            "items": [{"sku": "aashirvaad-atta-1kg", "quantity": quantity}],
        }

    try:
        with TestClient(app) as client:
            assert client.post("/orders", json=payload(first_id)).status_code == 401
            app.dependency_overrides[current_user] = lambda: customer
            assert client.get("/session/portals").json() == {"portals": ["/orders"]}
            assert client.get("/merchant/orders").status_code == 403
            assert client.get("/partner/offers").status_code == 403
            assert client.get("/admin/summary").status_code == 403
            with ThreadPoolExecutor(max_workers=2) as pool:
                replies = list(pool.map(lambda key: client.post("/orders", json=payload(key)), [first_id, second_id]))
            assert all(reply.status_code == 201 for reply in replies), [r.text for r in replies]
            orders = [reply.json() for reply in replies]
            assert {order["status"] for order in orders} == {"confirmed", "sourcing"}
            winner = next(order for order in orders if order["status"] == "confirmed")
            sourcing = next(order for order in orders if order["status"] == "sourcing")
            app.dependency_overrides[current_user] = lambda: seller
            assert client.get("/session/portals").json() == {"portals": ["/seller"]}
            sourced = client.post(f"/merchant/orders/{sourcing['id']}/source")
            assert sourced.status_code == 200 and sourced.json()["attempts"][0]
            first_attempt = sourced.json()["attempts"][0]
            assert client.get("/partner/offers").status_code == 403
            assert client.get("/orders").status_code == 403
            with connect() as db:
                db.execute("UPDATE relay_attempts SET expires_at = now() WHERE id = %s", (first_attempt,))
            assert advance_expired_offers() >= 1
            app.dependency_overrides[current_user] = lambda: partner
            assert client.get("/session/portals").json() == {"portals": ["/partner"]}
            assert client.get("/merchant/orders").status_code == 403
            offer, = client.get("/partner/offers").json()
            attempt = offer["id"]
            assert attempt != first_attempt
            assert set(offer) == {"id", "sku", "name", "quantity", "expires_at", "selling_store"}
            decision_url = f"/partner/offers/{attempt}/decision"
            assert client.post(decision_url, json={"action": "accept", "verified_sku": "wrong"}).status_code == 422
            assert client.post(decision_url, json={"action": "accept", "verified_sku": offer["sku"], "unit_cost_paise": 7000}).status_code == 422
            decision = {"action": "accept", "verified_sku": offer["sku"], "unit_cost_paise": 5800}
            assert client.post(decision_url, json=decision).json() == {"status": "accepted"}
            assert client.post(decision_url, json=decision).status_code == 409
            app.dependency_overrides[current_user] = lambda: customer
            assert client.get(f"/orders/{sourcing['id']}").json()["status"] == "confirmed"
            fulfillment = f"/merchant/orders/{sourcing['id']}/fulfillment"
            assert client.post(f"{fulfillment}/ready").status_code == 403
            app.dependency_overrides[current_user] = lambda: seller
            assert client.post(f"{fulfillment}/complete").status_code == 409
            assert client.post(f"{fulfillment}/ready").status_code == 409
            assert client.get("/merchant/settlement").json() == []
            with connect() as db:
                payment = "pickup" + uuid4().hex
                db.execute(
                    """
                    INSERT INTO test_payments (order_id, provider_order_id, amount_paise, commission_bps, commission_paise)
                    VALUES (%s, %s, 6600, 0, 0)
                    """, (sourcing["id"], payment),
                )
            assert client.post(f"{fulfillment}/ready").status_code == 409
            with connect() as db:
                db.execute(
                    "UPDATE test_payments SET provider_payment_id = %s, captured_at = now() WHERE order_id = %s",
                    (payment, sourcing["id"]),
                )
            assert client.post(f"{fulfillment}/ready").json()["status"] == "ready"
            assert client.post(f"{fulfillment}/ready").json()["status"] == "ready"
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
            owes, = client.get("/merchant/settlement").json()
            assert owes["net_paise"] == -6440
            app.dependency_overrides[current_user] = lambda: partner
            receives, = client.get("/merchant/settlement?role=partner").json()
            assert receives["net_paise"] == 6440
            app.dependency_overrides[current_user] = lambda: customer
            replay_key = [first_id, second_id][orders.index(winner)]
            replay = client.post("/orders", json=payload(replay_key))
            assert replay.status_code == 201 and replay.json()["id"] == winner["id"]
            assert client.post("/orders", json=payload(replay_key, 2)).status_code == 409
            app.dependency_overrides[current_user] = uuid4
            assert client.get(f"/orders/{winner['id']}").status_code == 404
            app.dependency_overrides[current_user] = lambda: customer
            for _ in range(2):
                cancelled = client.post(f"/orders/{winner['id']}/cancel")
                assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
            delivery = client.post("/orders", json={**payload(uuid4()), "fulfillment": "delivery"}).json()
            assert delivery["status"] == "confirmed"
            app.dependency_overrides[current_user] = lambda: seller
            unpaid_delivery = client.post(f"/merchant/orders/{delivery['id']}/fulfillment/complete")
            assert unpaid_delivery.status_code == 409 and "payment" in unpaid_delivery.json()["detail"]
            app.dependency_overrides[current_user] = lambda: customer
            payment_url = f"/orders/{delivery['id']}/payment"
            provider_order = "order_" + uuid4().hex
            provider_payment = "pay_" + uuid4().hex
            proof = {
                "razorpay_order_id": provider_order, "razorpay_payment_id": provider_payment,
                "razorpay_signature": hmac.digest(
                    b"fixture-only", f"{provider_order}|{provider_payment}".encode(), "sha256",
                ).hex(),
            }
            captured = {"id": provider_payment, "order_id": provider_order, "amount": 6600,
                        "currency": "INR", "status": "captured"}
            with patch.dict(os.environ, {"TEST_COMMISSION_BPS": "200"}), patch(
                "payments.credentials", return_value=("rzp_test_fixture", "fixture-only")
            ), patch(
                "payments.provider", side_effect=[
                    {"id": provider_order, "amount": 6600, "currency": "INR"},
                    {**captured, "amount": 100}, captured,
                ],
            ) as payment_provider:
                assert client.post(payment_url).json()["order_id"] == provider_order
                assert client.post(payment_url).json()["order_id"] == provider_order
                assert client.post(f"{payment_url}/verify", json={**proof, "razorpay_signature": "0" * 64}).status_code == 400
                assert client.post(f"{payment_url}/verify", json=proof).status_code == 409
                assert client.post(f"{payment_url}/verify", json=proof).json() == {"status": "test_paid"}
                assert client.post(f"{payment_url}/verify", json=proof).json() == {"status": "test_paid"}
                assert payment_provider.call_count == 3
                with connect() as db:
                    recorded = db.execute(
                        "SELECT commission_paise FROM test_payments WHERE order_id = %s", (delivery["id"],)
                    ).fetchone()
                assert recorded["commission_paise"] == 132
            app.dependency_overrides[current_user] = lambda: seller
            fulfillment = f"/merchant/orders/{delivery['id']}/fulfillment"
            assert client.post(f"{fulfillment}/ready").status_code == 409
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
            assert client.get("/admin/summary").status_code == 403
            assert client.get("/admin/exports/customers").status_code == 403
            assert client.get("/admin/exports/orders").status_code == 403
            app.dependency_overrides[current_user] = lambda: admin
            assert client.get("/session/portals").json() == {"portals": ["/admin"]}
            summary = client.get("/admin/summary").json()
            assert summary["completed_orders"] >= 2
            assert summary["captured_sales_paise"] >= 6600
            daily = summary["daily_orders"]
            assert len(daily) == 7 and all(day["placed"] >= day["completed"] for day in daily)
            assert [day["day"] for day in daily] == sorted({day["day"] for day in daily})
            customer_row = next(row for row in summary["recent_customers"] if row["customer_id"] == str(customer))
            assert customer_row["orders"] >= customer_row["completed_orders"] >= 2
            row = next(row for row in summary["recent_orders"] if row["reference"] == delivery["id"][:8])
            assert row["test_paid"] and row["status"] == "completed"
            assert set(row) == {"reference", "store", "status", "fulfillment", "total_paise", "created_at", "test_paid"}
            for dataset, header in (
                ("customers", "customer_id,orders,completed_orders"),
                ("selling-stores", "slug,name,orders,completed_orders"),
                ("partners", "slug,name,offers,accepted_offers"),
                ("orders", "order_id,customer_id,store,status,fulfillment,total_paise,test_paid,created_at"),
            ):
                exported = client.get(f"/admin/exports/{dataset}")
                assert exported.status_code == 200 and exported.text.startswith(header)
            assert "'=Checkout test" in client.get("/admin/exports/selling-stores").text
            with connect() as db:
                assert db.execute(
                    "SELECT count(*) AS total FROM admin_export_log WHERE admin_id = %s", (admin,)
                ).fetchone()["total"] == 5
            stores = client.get("/stores", params={"lat": 13.0588, "lng": 80.2756, "radius_m": 1000}).json()
            assert stores[0]["slug"] == "senthil-stores" and stores[1]["slug"] == "murugan-provision"
        print("PASS: checkout, role boundaries, expiry, fulfillment, ranking, audited exports, and mocked Razorpay verification")
    finally:
        app.dependency_overrides.clear()
        with connect() as db:
            db.execute("DELETE FROM supplier_payables WHERE attempt_id IN (SELECT r.id FROM relay_attempts r JOIN orders o ON o.id = r.order_id WHERE o.customer_id = %s)", (customer,))
            db.execute("DELETE FROM test_payments WHERE order_id IN (SELECT id FROM orders WHERE customer_id = %s)", (customer,))
            db.execute("DELETE FROM admin_export_log WHERE admin_id = %s", (admin,))
            db.execute("DELETE FROM platform_admins WHERE user_id = %s", (admin,))
            db.execute("DELETE FROM relay_attempts WHERE order_id IN (SELECT id FROM orders WHERE customer_id = %s)", (customer,))
            db.execute("DELETE FROM order_lines WHERE order_id IN (SELECT id FROM orders WHERE customer_id = %s)", (customer,))
            db.execute("DELETE FROM orders WHERE customer_id = %s", (customer,))
            db.execute("DELETE FROM merchant_memberships WHERE user_id IN (%s, %s)", (seller, partner))
            db.execute("DELETE FROM inventory WHERE store_id IN (SELECT id FROM stores WHERE slug IN (%s, %s, %s))", (store_slug, partner_slug, closer_slug))
            db.execute("DELETE FROM stores WHERE slug IN (%s, %s, %s)", (store_slug, partner_slug, closer_slug))


if __name__ == "__main__":
    main()
