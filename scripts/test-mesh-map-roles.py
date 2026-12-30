"""Automated tests for Shop Location Picker, geo validation, and reset restore."""

from __future__ import annotations

import os
import httpx

API = os.getenv("API_URL", "http://127.0.0.1:8000")
PASSWORD = os.getenv("DEMO_SEED_PASSWORD", "Password123!")


def login(client: httpx.Client, email: str) -> str:
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    return r.json()["access_token"]


def main() -> None:
    with httpx.Client(timeout=10.0) as client:
        # 1. All 3 Triplicane stores return coordinates & radius
        stores = client.get(f"{API}/stores", params={"lat": 13.0588, "lng": 80.2756, "radius_m": 10000})
        assert stores.status_code == 200, stores.text
        data = stores.json()
        assert len(data) == 3, data
        for s in data:
            assert -90 <= s["lat"] <= 90 and -180 <= s["lng"] <= 180, s
            assert 500 <= s["relay_radius_m"] <= 3000, s
        print("PASS 1: GET /stores returns valid lat/lng/relay_radius_m for all 3 stores")

        seller_h = {"Authorization": f"Bearer {login(client, 'seller@kirana.local')}"}
        partner_h = {"Authorization": f"Bearer {login(client, 'partner@kirana.local')}"}

        # 2. Partner cannot update seller store location (403)
        denied = client.patch(
            f"{API}/merchant/store/location",
            headers=partner_h,
            json={"lat": 13.06, "lng": 80.27, "relay_radius_m": 1500},
        )
        assert denied.status_code == 403, f"Expected 403, got {denied.status_code} {denied.text}"
        print("PASS 2: Partner rejected from PATCH /merchant/store/location (403)")

        # 3. Invalid coordinates & radius rejected (422)
        bad_lat = client.patch(
            f"{API}/merchant/store/location",
            headers=seller_h,
            json={"lat": 99.0, "lng": 80.27, "relay_radius_m": 1000},
        )
        assert bad_lat.status_code == 422, bad_lat.text
        bad_rad = client.patch(
            f"{API}/merchant/store/location",
            headers=seller_h,
            json={"lat": 13.06, "lng": 80.27, "relay_radius_m": 100},
        )
        assert bad_rad.status_code == 422, bad_rad.text
        print("PASS 3: Out-of-range lat (99.0) and relay_radius_m (100) rejected (422)")

        # 4. Seller updates own shop location -> GET /stores immediately updates
        moved = client.patch(
            f"{API}/merchant/store/location",
            headers=seller_h,
            json={
                "lat": 13.0615,
                "lng": 80.2780,
                "address_line": "Updated Test Road",
                "area_label": "Triplicane East",
                "pincode": "600005",
                "relay_radius_m": 2000,
            },
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["slug"] == "senthil-stores"
        assert moved.json()["relay_radius_m"] == 2000

        after = {s["slug"]: s for s in client.get(f"{API}/stores", params={"lat": 13.0588, "lng": 80.2756, "radius_m": 10000}).json()}
        assert after["senthil-stores"]["lat"] == 13.0615
        assert after["senthil-stores"]["distance_m"] > 200
        assert after["senthil-stores"]["relay_radius_m"] == 2000
        print(f"PASS 4: Location updated live; new distance_m={after['senthil-stores']['distance_m']}m")

        # 5. GET /merchant/store/location returns shop + neighbor pins
        loc = client.get(f"{API}/merchant/store/location", headers=seller_h)
        assert loc.status_code == 200 and len(loc.json()["nearby_stores"]) == 2, loc.text
        print("PASS 5: GET /merchant/store/location returns shop + 2 neighbor pins")

        # 6. POST /demo/reset restores canonical Triplicane coordinates
        reset = client.post(f"{API}/demo/reset")
        if reset.status_code == 429:
            import time
            time.sleep(10.5)
            reset = client.post(f"{API}/demo/reset")
        assert reset.status_code == 200, reset.text
        restored = {s["slug"]: s for s in client.get(f"{API}/stores", params={"lat": 13.0588, "lng": 80.2756, "radius_m": 10000}).json()}
        assert round(restored["senthil-stores"]["lat"], 4) == 13.0588
        assert restored["senthil-stores"]["relay_radius_m"] == 1000
        print("PASS 6: POST /demo/reset restored canonical Triplicane coordinates and radius")


if __name__ == "__main__":
    main()
