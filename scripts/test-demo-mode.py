"""Smoke test suite for Guest Demo Mode (requires Docker stack with DEMO_MODE=true).

Run from the repository root:
    python scripts/test-demo-mode.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import uuid

import httpx

API = os.getenv("API_URL", "http://127.0.0.1:8000")
WEB = os.getenv("WEB_URL", "http://localhost:3000")
PASSWORD = os.getenv("DEMO_SEED_PASSWORD", "Password123!")

PII_FORBIDDEN_KEYS = {"customer_id", "customer_email", "email", "phone", "address", "customer_name"}


def login(client: httpx.Client, email: str) -> str:
    res = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, f"Login failed for {email}: {res.status_code} {res.text}"
    return res.json()["access_token"]


def main() -> None:
    with httpx.Client(timeout=10.0) as client:
        # 1. Reset sandbox restores 3 stores & 15 SKUs
        r = client.post(f"{API}/demo/reset")
        assert r.status_code == 200, f"Reset failed: {r.status_code} {r.text}"
        body = r.json()
        assert body["ok"] is True and body["restored_stores"] == 3 and body["restored_skus"] == 15, body
        print("PASS 1: POST /demo/reset restored 3 stores and 15 SKUs")

        cat = client.get(f"{API}/stores/senthil-stores/catalogue").json()
        out_of_stock = {item["sku"] for item in cat["items"] if not item["in_stock"]}
        assert {"aashirvaad-atta-1kg", "amul-butter-100g", "fortune-oil-1l"}.issubset(out_of_stock), out_of_stock
        print(f"PASS 1b: Hero stockouts verified at senthil-stores: {sorted(out_of_stock)}")

        # Login all 4 roles
        cust_h = {"Authorization": f"Bearer {login(client, 'customer@kirana.local')}"}
        seller_h = {"Authorization": f"Bearer {login(client, 'seller@kirana.local')}"}
        partner_h = {"Authorization": f"Bearer {login(client, 'partner@kirana.local')}"}

        # 2. Full relay loop: 5 kg mismatch -> blurry needs_review -> 1 kg match
        order = client.post(
            f"{API}/orders",
            headers=cust_h,
            json={
                "store_slug": "senthil-stores",
                "request_id": str(uuid.uuid4()),
                "fulfillment": "pickup",
                "items": [{"sku": "aashirvaad-atta-1kg", "quantity": 1}],
            },
        )
        assert order.status_code in (200, 201), f"Order failed: {order.status_code} {order.text}"
        order_id = order.json()["id"]

        src = client.post(f"{API}/merchant/orders/{order_id}/source", headers=seller_h)
        assert src.status_code == 200, f"Source failed: {src.status_code} {src.text}"

        offers = client.get(f"{API}/partner/offers", headers=partner_h).json()
        assert len(offers) >= 1, "Expected active partner offer"
        offer = offers[0]

        # 4. Zero customer PII on partner offers
        leaked = PII_FORBIDDEN_KEYS.intersection(offer.keys())
        assert not leaked, f"Customer PII leaked in /partner/offers: {leaked}"
        print(f"PASS 4: Zero PII on /partner/offers (keys: {sorted(offer.keys())})")

        # Wrong 5 kg lookalike -> 422 mismatch
        bad = client.post(
            f"{API}/partner/offers/{offer['id']}/decision",
            headers=partner_h,
            json={
                "action": "accept",
                "unit_cost_paise": 5800,
                "extracted_fields": {
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "5 kg",
                    "similarity": 0.99,
                },
            },
        )
        assert bad.status_code == 422 and "pack_size_mismatch" in bad.text, f"Expected 422 mismatch: {bad.status_code} {bad.text}"

        # Blurry photo -> 422 needs_review
        blurry = client.post(
            f"{API}/partner/offers/{offer['id']}/decision",
            headers=partner_h,
            json={
                "action": "accept",
                "unit_cost_paise": 5800,
                "extracted_fields": {"readable": False},
            },
        )
        assert blurry.status_code == 422 and "photo_unreadable" in blurry.text, f"Expected 422 needs_review: {blurry.status_code} {blurry.text}"

        # Valid 1 kg match -> accepted
        good = client.post(
            f"{API}/partner/offers/{offer['id']}/decision",
            headers=partner_h,
            json={
                "action": "accept",
                "unit_cost_paise": 5800,
                "extracted_fields": {
                    "brand": "Aashirvaad",
                    "variant": "Whole Wheat Atta",
                    "pack_size": "1000 g",
                    "confidence": 0.96,
                },
            },
        )
        assert good.status_code == 200 and good.json()["status"] == "accepted", f"Expected accepted: {good.status_code} {good.text}"
        print("PASS 2: 5 kg mismatch rejected -> blurry needs_review -> 1000 g accepted")

        # 3. Instant failover via /demo/relay/{id}/expire-now
        order2 = client.post(
            f"{API}/orders",
            headers=cust_h,
            json={
                "store_slug": "senthil-stores",
                "request_id": str(uuid.uuid4()),
                "fulfillment": "pickup",
                "items": [{"sku": "amul-butter-100g", "quantity": 1}],
            },
        ).json()
        client.post(f"{API}/merchant/orders/{order2['id']}/source", headers=seller_h)
        offer2 = [o for o in client.get(f"{API}/partner/offers", headers=partner_h).json() if o["sku"] == "amul-butter-100g"][0]
        exp = client.post(f"{API}/demo/relay/{offer2['id']}/expire-now", headers=partner_h)
        assert exp.status_code == 200 and exp.json()["status"] == "expiring_for_failover", exp.text
        time.sleep(3.5)
        remaining = [o for o in client.get(f"{API}/partner/offers", headers=partner_h).json() if o["id"] == offer2["id"]]
        assert not remaining, "Expired offer should have cleared from primary partner inbox"
        print("PASS 3: POST /demo/relay/{id}/expire-now escalated offer via relay_worker")

        # 5. Verify demo routes return 404 when DEMO_MODE=false (offline FastAPI check)
        check = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os; os.environ['DEMO_MODE']='false'; sys_path='apps/api'; import sys; sys.path.insert(0, sys_path); "
                "from fastapi.testclient import TestClient; import main; c=TestClient(main.app); "
                "assert c.post('/demo/reset').status_code == 404; "
                "assert c.post('/demo/relay/00000000-0000-0000-0000-000000000001/expire-now').status_code == 404; "
                "print('PASS 5: /demo/* returns 404 when DEMO_MODE=false')",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        print(check.stdout.strip())


if __name__ == "__main__":
    main()
