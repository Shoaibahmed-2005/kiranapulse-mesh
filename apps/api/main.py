import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel
from checkout import connect, router as checkout_router
from demo import router as demo_router
from distance import distance_meters
from relay import router as relay_router
from admin import router as admin_router
from local_auth import router as local_auth_router
from merchant_location import router as merchant_location_router
from payments import router as payments_router

app = FastAPI(title="KiranaPulse Mesh API")
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(checkout_router)
app.include_router(relay_router)
app.include_router(admin_router)
app.include_router(local_auth_router)
app.include_router(merchant_location_router)
app.include_router(payments_router)
if os.getenv("DEMO_MODE", "").strip().lower() == "true":
    app.include_router(demo_router)


@app.get("/healthz")
def health(db: int = Query(default=0)) -> dict[str, str | bool]:
    if db:
        with connect() as connection:
            connection.execute("SELECT 1").fetchone()
    return {"status": "ok", "ok": True}


@app.get("/stores")
def nearby_stores(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    radius_m: int = Query(default=5000, gt=0, le=25000),
):
    with connect() as connection:
        rows = connection.execute(
            "SELECT slug, name, latitude, longitude, area_label, address_line, relay_radius_m FROM stores"
        ).fetchall()
    ranked = []
    for row in rows:
        lat_val = float(row["latitude"])
        lng_val = float(row["longitude"])
        meters = distance_meters(lat, lng, lat_val, lng_val)
        if meters <= radius_m:
            ranked.append((meters, row["slug"], row["name"], lat_val, lng_val, row["area_label"], row["address_line"], int(row["relay_radius_m"])))
    ranked.sort()
    return [
        {
            "slug": slug,
            "name": name,
            "distance_m": round(meters),
            "lat": lat_val,
            "lng": lng_val,
            "area_label": area_label,
            "address_line": address_line,
            "relay_radius_m": relay_radius_m,
        }
        for meters, slug, name, lat_val, lng_val, area_label, address_line, relay_radius_m in ranked
    ]


class CatalogueItem(BaseModel):
    sku: str
    name: str
    image_url: str | None
    price_paise: int
    in_stock: bool


class Catalogue(BaseModel):
    store: str
    items: list[CatalogueItem]


@app.get("/stores/{slug}/catalogue")
def catalogue(slug: str) -> Catalogue:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(503, "Catalogue database is not configured")

    try:
        password = os.getenv("DATABASE_PASSWORD")
        options = {"password": password} if password is not None else {}
        with psycopg.connect(
            database_url,
            row_factory=dict_row,
            connect_timeout=5,
            prepare_threshold=None,
            **options,
        ) as connection:
            rows = connection.execute(
                """
                SELECT s.name AS store, p.sku, p.name, p.image_url, i.price_paise,
                       i.on_hand > i.reserved AS in_stock
                FROM stores AS s
                LEFT JOIN inventory AS i ON i.store_id = s.id
                LEFT JOIN products AS p ON p.id = i.product_id
                WHERE s.slug = %s
                ORDER BY p.name, p.sku
                """,
                (slug,),
            ).fetchall()
    except psycopg.OperationalError as exc:
        raise HTTPException(503, "Catalogue database is unavailable") from exc

    if not rows:
        raise HTTPException(404, "Store not found")
    return Catalogue(
        store=rows[0]["store"],
        items=[CatalogueItem.model_validate(row) for row in rows if row["sku"] is not None],
    )
