"""Integration checks against the configured local PostgreSQL database."""

from concurrent.futures import ThreadPoolExecutor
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
    seller, partner = uuid4(), uuid4()
    first_id, second_id = uuid4(), uuid4()
    with connect() as db:
        db.execute(
            "INSERT INTO stores (slug, name, latitude, longitude) VALUES (%s, 'Checkout test', 0, 0)",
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
            INSERT INTO merchant_memberships (user_id, store_id)
            SELECT %s, id FROM stores WHERE slug = %s
            UNION ALL SELECT %s, id FROM stores WHERE slug = %s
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
            with ThreadPoolExecutor(max_workers=2) as pool:
                replies = list(pool.map(lambda key: client.post("/orders", json=payload(key)), [first_id, second_id]))
            assert all(reply.status_code == 201 for reply in replies), [r.text for r in replies]
            orders = [reply.json() for reply in replies]
            assert {order["status"] for order in orders} == {"confirmed", "sourcing"}
            winner = next(order for order in orders if order["status"] == "confirmed")
            sourcing = next(order for order in orders if order["status"] == "sourcing")
            app.dependency_overrides[current_user] = lambda: seller
            sourced = client.post(f"/merchant/orders/{sourcing['id']}/source")
            assert sourced.status_code == 200 and sourced.json()["attempts"][0]
            first_attempt = sourced.json()["attempts"][0]
            assert client.get("/partner/offers").json() == []
            with connect() as db:
                db.execute("UPDATE relay_attempts SET expires_at = now() WHERE id = %s", (first_attempt,))
            assert advance_expired_offers() >= 1
            app.dependency_overrides[current_user] = lambda: partner
            offer, = client.get("/partner/offers").json()
            attempt = offer["id"]
            assert attempt != first_attempt
            assert set(offer) == {"id", "sku", "name", "quantity", "expires_at", "selling_store"}
            decision_url = f"/partner/offers/{attempt}/decision"
            assert client.post(decision_url, json={"action": "accept", "verified_sku": "wrong"}).status_code == 422
            decision = {"action": "accept", "verified_sku": offer["sku"]}
            assert client.post(decision_url, json=decision).json() == {"status": "accepted"}
            assert client.post(decision_url, json=decision).status_code == 409
            app.dependency_overrides[current_user] = lambda: customer
            assert client.get(f"/orders/{sourcing['id']}").json()["status"] == "confirmed"
            fulfillment = f"/merchant/orders/{sourcing['id']}/fulfillment"
            assert client.post(f"{fulfillment}/ready").status_code == 404
            app.dependency_overrides[current_user] = lambda: seller
            assert client.post(f"{fulfillment}/complete").status_code == 409
            assert client.post(f"{fulfillment}/ready").json()["status"] == "ready"
            assert client.post(f"{fulfillment}/ready").json()["status"] == "ready"
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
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
            fulfillment = f"/merchant/orders/{delivery['id']}/fulfillment"
            assert client.post(f"{fulfillment}/ready").status_code == 409
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
            assert client.post(f"{fulfillment}/complete").json()["status"] == "completed"
            stores = client.get("/stores", params={"lat": 13.0588, "lng": 80.2756, "radius_m": 1000}).json()
            assert stores[0]["slug"] == "senthil-stores" and stores[1]["slug"] == "murugan-provision"
        print("PASS: checkout concurrency, replay, authorization, cancellation, store ranking, and partner acceptance")
    finally:
        app.dependency_overrides.clear()
        with connect() as db:
            db.execute("DELETE FROM relay_attempts WHERE order_id IN (SELECT id FROM orders WHERE customer_id = %s)", (customer,))
            db.execute("DELETE FROM order_lines WHERE order_id IN (SELECT id FROM orders WHERE customer_id = %s)", (customer,))
            db.execute("DELETE FROM orders WHERE customer_id = %s", (customer,))
            db.execute("DELETE FROM merchant_memberships WHERE user_id IN (%s, %s)", (seller, partner))
            db.execute("DELETE FROM inventory WHERE store_id IN (SELECT id FROM stores WHERE slug IN (%s, %s, %s))", (store_slug, partner_slug, closer_slug))
            db.execute("DELETE FROM stores WHERE slug IN (%s, %s, %s)", (store_slug, partner_slug, closer_slug))


if __name__ == "__main__":
    main()
