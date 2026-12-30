"""Seller Shop Location Picker & Nominatim geocoding proxy.

Enforces OpenStreetMap Nominatim usage policy:
- <= 1 request/second global rate limit
- Custom descriptive User-Agent header
- In-memory caching by rounded coordinates (4 decimals) or normalized query
- Never called on keystrokes (only explicit Search button / pin drop end)
"""

from __future__ import annotations

import json
import threading
import time
from typing import Annotated, Optional
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from checkout import connect, current_user

router = APIRouter()

NOMINATIM_USER_AGENT = "KiranaPulseMesh/1.0 (contact@kiranapulse.local)"
_geo_lock = threading.Lock()
_last_geo_request_at = 0.0
_reverse_cache: dict[str, dict] = {}
_search_cache: dict[str, dict] = {}


def _require_seller_store(db, user_id: UUID):
    row = db.execute(
        """
        SELECT m.store_id, s.slug, s.name
        FROM merchant_memberships m
        JOIN stores s ON s.id = m.store_id
        WHERE m.user_id = %s AND m.portal_role IN ('seller', 'both')
        ORDER BY m.store_id
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()
    if not row:
        raise HTTPException(403, "Sign in with an account assigned to the seller portal")
    return row


def _nominatim_get(path: str, params: dict[str, str]):
    global _last_geo_request_at
    with _geo_lock:
        elapsed = time.monotonic() - _last_geo_request_at
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)
        _last_geo_request_at = time.monotonic()
    url = f"https://nominatim.openstreetmap.org{path}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": NOMINATIM_USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(502, "Geocoding service temporarily unavailable") from exc


class UpdateStoreLocationBody(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    address_line: Optional[str] = Field(default=None, max_length=240)
    area_label: Optional[str] = Field(default=None, max_length=100)
    pincode: Optional[str] = Field(default=None, max_length=10)
    relay_radius_m: int = Field(default=1000, ge=500, le=3000)


@router.get("/merchant/store/location")
def get_store_location(user_id: Annotated[UUID, Depends(current_user)]):
    with connect() as db:
        membership = _require_seller_store(db, user_id)
        store = db.execute(
            """
            SELECT id, slug, name, latitude, longitude, address_line, area_label, pincode, relay_radius_m
            FROM stores WHERE id = %s
            """,
            (membership["store_id"],),
        ).fetchone()
        neighbors = db.execute(
            """
            SELECT id, slug, name, latitude, longitude
            FROM stores WHERE id <> %s ORDER BY name
            """,
            (membership["store_id"],),
        ).fetchall()
    return {
        "id": str(store["id"]),
        "slug": store["slug"],
        "name": store["name"],
        "lat": float(store["latitude"]),
        "lng": float(store["longitude"]),
        "address_line": store["address_line"] or "",
        "area_label": store["area_label"] or "",
        "pincode": store["pincode"] or "",
        "relay_radius_m": int(store["relay_radius_m"]),
        "nearby_stores": [
            {
                "id": str(n["id"]),
                "slug": n["slug"],
                "name": n["name"],
                "lat": float(n["latitude"]),
                "lng": float(n["longitude"]),
            }
            for n in neighbors
        ],
    }


@router.patch("/merchant/store/location")
def update_store_location(
    body: UpdateStoreLocationBody,
    user_id: Annotated[UUID, Depends(current_user)],
):
    with connect() as db:
        membership = _require_seller_store(db, user_id)
        row = db.execute(
            """
            UPDATE stores
            SET latitude = %s,
                longitude = %s,
                address_line = COALESCE(%s, address_line),
                area_label = COALESCE(%s, area_label),
                pincode = COALESCE(%s, pincode),
                relay_radius_m = %s,
                location_updated_at = clock_timestamp()
            WHERE id = %s
            RETURNING id, slug, name, latitude, longitude, address_line, area_label, pincode, relay_radius_m
            """,
            (
                body.lat,
                body.lng,
                body.address_line,
                body.area_label,
                body.pincode,
                body.relay_radius_m,
                membership["store_id"],
            ),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Store not found")
    return {
        "id": str(row["id"]),
        "slug": row["slug"],
        "name": row["name"],
        "lat": float(row["latitude"]),
        "lng": float(row["longitude"]),
        "address_line": row["address_line"] or "",
        "area_label": row["area_label"] or "",
        "pincode": row["pincode"] or "",
        "relay_radius_m": int(row["relay_radius_m"]),
    }


@router.get("/geo/reverse")
def geo_reverse(
    lat: float = Query(ge=-90.0, le=90.0),
    lng: float = Query(ge=-180.0, le=180.0),
):
    cache_key = f"{round(lat, 4)}:{round(lng, 4)}"
    if cache_key in _reverse_cache:
        return _reverse_cache[cache_key]
    data = _nominatim_get(
        "/reverse",
        {"format": "jsonv2", "lat": f"{lat:.6f}", "lon": f"{lng:.6f}", "addressdetails": "1"},
    )
    addr = data.get("address") or {}
    area_parts = [
        addr.get("suburb") or addr.get("neighbourhood") or addr.get("city_district") or "",
        addr.get("city") or addr.get("town") or addr.get("state_district") or "",
    ]
    result = {
        "address_line": data.get("display_name", "")[:240],
        "area_label": ", ".join(p for p in area_parts if p)[:100],
        "pincode": str(addr.get("postcode") or "")[:10],
    }
    _reverse_cache[cache_key] = result
    return result


@router.get("/geo/search")
def geo_search(q: str = Query(min_length=2, max_length=160)):
    normalized = " ".join(q.strip().lower().split())
    if normalized in _search_cache:
        return _search_cache[normalized]
    hits = _nominatim_get(
        "/search",
        {"format": "jsonv2", "q": q.strip(), "limit": "1", "addressdetails": "1"},
    )
    if not hits:
        raise HTTPException(404, "Location not found")
    hit = hits[0]
    addr = hit.get("address") or {}
    area_parts = [
        addr.get("suburb") or addr.get("neighbourhood") or addr.get("road") or "",
        addr.get("city") or addr.get("town") or "",
    ]
    result = {
        "lat": float(hit["lat"]),
        "lng": float(hit["lon"]),
        "address_line": str(hit.get("display_name") or "")[:240],
        "area_label": ", ".join(p for p in area_parts if p)[:100],
        "pincode": str(addr.get("postcode") or "")[:10],
    }
    _search_cache[normalized] = result
    return result
