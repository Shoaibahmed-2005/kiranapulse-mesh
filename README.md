# KiranaPulse Mesh

A grocery fulfillment system for neighbourhood shops. When the selling shop runs out of an item, it can request the exact SKU from a nearby partner and keep the customer’s basket together. Built for the BIMTECH Build to Lead Challenge, Retail, D2C & Consumer Tech.

**AWS demo** · [Storefront](https://rcc6oj4je4.execute-api.ap-south-1.amazonaws.com) · [Seller](https://rcc6oj4je4.execute-api.ap-south-1.amazonaws.com/seller) · [Partner](https://rcc6oj4je4.execute-api.ap-south-1.amazonaws.com/partner) · [Admin](https://rcc6oj4je4.execute-api.ap-south-1.amazonaws.com/admin)

## Verified results

| Check | Result |
| --- | --- |
| Signed-in local order | Customer, seller, partner and admin accounts verified with Amazon Cognito. |
| Stockout recovery | Seeded demo has **3 shops**. A requested SKU is routed to an eligible partner within **1 km**, with **30 seconds** to respond before the next offer. |
| Concurrent stock | **2 simultaneous checkouts** for the last unit produced **1 reservation** and **1 order awaiting partner stock** in the PostgreSQL integration test. |
| Payment and settlement | A real Razorpay **Test Mode** flow completed a **₹66** order and recorded a **₹64.40** supplier payable. Regression checks reject fulfillment before capture and prevent duplicate ledger entries. |
| Responsive UI | Chrome checks exercised shop discovery, basket controls and role-specific navigation at **390 px** and **1440 px**. |

The AWS HTTPS smoke check verified PostgreSQL-backed store discovery, storefront images, authentication gates on all four portals, and secure Cognito redirects. The signed-in Razorpay Test Mode flow was verified locally. The hosted checkout acceptance run is tracked in [build status](docs/build-status.md).

## Architecture

```mermaid
flowchart LR
    B["Browser · storefront and role workspaces"] --> G["API Gateway HTTPS · private load balancer"]
    G --> W["Next.js · session and API proxy"]
    W <--> C["Amazon Cognito · hosted sign-in"]
    W --> A["FastAPI · checkout and fulfillment"]
    A --> P[("PostgreSQL · stock, orders, payments and ledger")]
    A <--> R["Razorpay · Test Mode"]
    X["Relay expiry worker"] --> P
```

**Stack:** Next.js App Router, React, TypeScript, FastAPI, Python, PostgreSQL, Cognito, Razorpay Test Mode, Docker, Terraform, and GitHub Actions. The Mumbai demo runs on ECS/Fargate with ECR, private RDS, and API Gateway HTTPS.

## Repository layout

```text
apps/api/            FastAPI, payment verification, relay worker, API image
apps/web/            Next.js storefront, role workspaces and web image
database/            PostgreSQL migrations and demo seed data
infra/aws/           Terraform configuration and AWS runbook
scripts/             Local database setup and integration checks
docs/                Build status and packet-verification handoff
.github/workflows/   API, web and container build checks
```

## Run locally

**Prerequisites:** Node.js 24, npm, Python 3.12, and PostgreSQL 17 or later. The commands below use PowerShell.

### 1. Initialize the database and API

From the repository root:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r apps/api/requirements.txt
```

Set `DATABASE_PASSWORD` in the ignored root `.env`. The template assumes `postgres@127.0.0.1:5432`. Then run:

```powershell
python scripts/setup-local-db.py
python -m uvicorn main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

Start the expiry worker in a second terminal from the root, using the same environment:

```powershell
.\.venv\Scripts\Activate.ps1
python apps/api/relay_worker.py
```

The API exposes [health](http://127.0.0.1:8000/healthz) and [OpenAPI docs](http://127.0.0.1:8000/docs). As an alternative, `docker compose up --build -d` starts the API, worker, and seeded PostgreSQL together. A fresh Docker database volume applies the SQL automatically. Existing volumes need new migrations applied explicitly.

### 2. Start the frontend

In another terminal:

```powershell
Set-Location apps/web
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Open the [storefront](http://localhost:3000). For sign-in and checkout, configure a Cognito pool and the runtime variables in the [AWS runbook](infra/aws/README.md). Put Razorpay Test Mode credentials in the ignored root `.env`. The supplier only receives item and shop details needed for the request. The seller must wait for verified capture before marking ready or complete.

### 3. Demo the relay

1. In the [Senthil Stores catalogue](http://localhost:3000/?store=senthil-stores), order one **Aashirvaad Whole Wheat Atta 1 kg** for pickup using a customer account. The item is out of stock at Senthil in the seed.
2. In the [seller queue](http://localhost:3000/seller), request stock. In the [partner inbox](http://localhost:3000/partner), confirm SKU `aashirvaad-atta-1kg` at a wholesale cost of **₹58** within **30 seconds**.
3. In [My orders](http://localhost:3000/orders), complete the Razorpay Test Mode payment. Back in the seller queue, mark it ready and collected.
4. Check the partner settlement and the [admin dashboard](http://localhost:3000/admin). The default platform test commission is zero. The supplier payable and platform commission are separate records.

## Verification

Run from the repo root with the local database up. The PostgreSQL suite creates and removes its own temporary records.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install 'httpx>=0.28,<1'
$env:PYTHONPATH = 'apps/api'
python scripts/test-auth.py
python scripts/test-checkout.py
npm --prefix apps/web run build
node scripts/test-portal-sessions.mjs
```

GitHub Actions runs the API checks with a disposable PostgreSQL service, builds the Next.js app, and builds both Docker images. Tests cover portal access, checkout retries, reservation contention, relay expiry, unpaid fulfillment, Razorpay verification with fixtures, and audited CSV exports.
