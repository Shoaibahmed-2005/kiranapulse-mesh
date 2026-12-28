# KiranaPulse Mesh

An AI-assisted storefront that helps neighbourhood grocers complete orders with stock from nearby partner shops.

Read the [build checkpoint](BUILD-STATUS.md) for the current product flow, build status, and acceptance tests.

## Local API

### Storefront preview

Run `npm install` and `npm run dev` from `apps/web`, then open `http://localhost:3000`. Set `API_URL=http://127.0.0.1:8000` in the frontend process environment to read the real local catalogue. The preview catalogue is used when the API is unavailable. Basket and fulfillment picks are local to the page at this stage.

For authenticated checkout, configure `SUPABASE_URL` and `SUPABASE_ANON_KEY` in the API's root `.env` and separately in the web runtime environment. For deployed HTTPS, set `SECURE_COOKIES=true` in the web environment. Use `/workspace` to sign in with an existing project user. To act as a seller or supplier, that user's Supabase UUID must be granted a row in `merchant_memberships` for the corresponding store. Run `python apps/api/relay_worker.py` alongside the API outside Docker to move expired offers to the next partner.

Run the backend integration checks against the initialized local database with `$env:PYTHONPATH='apps/api'; python scripts/test-checkout.py`. Tests create and remove temporary shops and orders.

Platform admins sign in via `/workspace`, then open `/admin`. Grant the relevant Supabase user UUID in `platform_admins`. The admin dashboard shows order activity and test commission, with audited CSV downloads for customers, selling stores, and partners.

For a real Razorpay sandbox run, set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in the API environment. Only test-mode keys are accepted. Set `TEST_COMMISSION_BPS` once the test rate is agreed. The default is zero. Customers can open test checkout from a confirmed order. A payment affects reporting only after the backend checks the signature and provider capture. If verification is temporarily pending, the customer can retry from the order screen before leaving the page. Orders with a payment attempt require manual resolution for cancellation in this build.

Run `docker compose up --build -d` to start PostgreSQL and FastAPI. On a new local database volume, PostgreSQL runs the catalogue migration and loads three seeded shops. The database port stays inside the Compose network.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/healthz
Invoke-RestMethod http://127.0.0.1:8000/stores/senthil-stores/catalogue | ConvertTo-Json -Depth 4
Invoke-RestMethod http://127.0.0.1:8000/stores/murugan-provision/catalogue | ConvertTo-Json -Depth 4
```

The same atta SKU should be out of stock at Senthil Stores and in stock at Murugan Provision Store. Use `docker compose down` to stop the services while retaining the database. If you kept a volume from an earlier schema, apply subsequent migrations to it explicitly.

### How this slice works

1. FastAPI reads the shop slug from the URL and passes it to PostgreSQL as a query parameter.
2. PostgreSQL joins the shop to its inventory and the shared product catalogue. Stock is available when on-hand units exceed reserved units.
3. The response model exposes the SKU, name, store-specific price and availability. A customer can see these fields without seeing exact inventory counts.

A **migration** creates the tables and constraints. The **seed** adds repeatable demo data. The database prevents reserved units from exceeding on-hand units. Checkout will also need an atomic reservation so two concurrent orders cannot both take the last unit.

### Use an existing local PostgreSQL installation

Copy `.env.example` to `.env` if needed. Set `DATABASE_PASSWORD` to the password for your PostgreSQL role. The example assumes role `postgres` on port `5432`. Keep the password in its separate variable so it does not need URL encoding. In dotenv, quote the value if it contains spaces or comment characters. From this checkout, create and activate a Python virtual environment, then run:

```powershell
python -m pip install -r apps/api/requirements.txt
python scripts/setup-local-db.py
python -m uvicorn main:app --app-dir apps/api --reload
```

Open `http://127.0.0.1:8000/healthz` to check the API or `http://127.0.0.1:8000/docs` to inspect its OpenAPI interface.

Refresh the server's Databases node in pgAdmin. The script creates the dedicated `kiranapulse` database if needed. Look under Schemas > public > Tables for the three catalogue tables.

### Catalogue images

PostgreSQL stores a nullable image URL per product. The image bytes live in regular WebP, JPEG, or PNG files. Use local static assets during development and object storage for published assets when deployed. Use images that match the exact pack and have a source we can use. Keep customer and merchant uploads private with access-controlled delivery.

## Prototype review

The earlier prototype at commit `b8c615e` contains Chennai seed data, a trigram SKU matcher, Gemini parsing, an 80/20 payout calculation, relay code, and API test fixtures. Reuse the seed and focused helpers after validating behavior against the new work. Existing offline fallbacks and dashboard flows are useful references for the demo. New work must verify store-scoped authorization, durable reservations, both fulfillment paths, and clear distinction between seeded and live AI output.
