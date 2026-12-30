# KiranaPulse Mesh Build Status

This document tracks the current repository checkpoint and verification status across branches.

## Branches

- **`main`** (`dc10e97`): Storefront, FastAPI checkout/relay/payment/admin APIs, PostgreSQL migrations (`0001`–`0009`), AWS Cognito auth, and Terraform deployment config.
- **`feature/packet-verification`** (`02e5155`, pushed to `origin`): Offline partner packet-verification module (`apps/api/packet_verification.py`), relay usage example (`apps/api/packet_verification_example.py`), and 22 unit tests (`scripts/test-packet-verification.py`).
- **`feature/local-auth`** (`be4a01e`): Local PostgreSQL email/password auth, packet verification wired into `relay.py`, admin memberships UI, dynamic `<title>`, SVG favicon, and `compose.yml` Razorpay env forwarding.
- **`feature/guest-demo-mode`** *(active)*: Zero-friction guest sandbox gated by `DEMO_MODE=true` / `NEXT_PUBLIC_DEMO_MODE=true` with 15 authentic Triplicane SKUs, configurable relay TTL, instant timeout failover, auto-replenishing partner stock, 1-click role switcher, `Try the Mesh` tour banner, `/partner` privacy badge & verification presets, `/seller` 409 guard test button, and `/orders` Razorpay test UPI helper.

## New Environment Flags

- `DEMO_MODE=true` (FastAPI: mounts `/demo/reset`, `/demo/relay/{offer_id}/expire-now`, and partner auto-replenish)
- `RELAY_OFFER_TTL_SECONDS=120` (FastAPI: offer expiry window; defaults to `30`)
- `RELAY_WORKER_POLL_SECONDS=2` (relay expiry worker poll interval)
- `NEXT_PUBLIC_DEMO_MODE=true` (Next.js: enables `/api/session/demo`, `DemoTourBanner`, `DemoControlBar`, presets, and helpers)

## Verification Results (`feature/guest-demo-mode`)

| Check | Result |
| --- | --- |
| `scripts/test-packet-verification.py` | **22/22 passed** (`0.006s`) |
| `scripts/test-demo-mode.py` | **All 5 checks passed** (reset 3 stores/15 SKUs, 3 hero stockouts, zero partner PII, 5 kg mismatch → blurry `needs_review` → 1 kg match, instant failover escalation, `DEMO_MODE=false` returns `404`) |
| `npx tsc --noEmit` (`apps/web`) | **0 errors** |
| `POST /api/session/demo` (`role: "all"`) | **200 OK**, sets all 4 isolated `HttpOnly` cookies (`kp_session_orders`, `kp_session_seller`, `kp_session_partner`, `kp_session_admin`) |
| Playwright live UI check (`/`) | **Pass** — `Try the Mesh` tour banner, 15 seeded Indian SKUs with 3 *Out here · partner stock check* items, and floating `Sandbox` dock |

## Guest Walkthrough

1. Open `http://localhost:3000/` and click **Unlock All 4** on the bottom **Sandbox** bar.
2. Add **Aashirvaad Whole Wheat Atta 1 kg** (out of stock at Senthil Stores) and place a pickup order.
3. Switch to **Seller** → click **Request partner stock**.
4. Switch to **Partner** → confirm privacy badge (`Customer identity hidden · SKU & selling shop only`), test **Wrong 5 kg Lookalike (Reject)** and **Blurry Photo (Needs Review)**, then click **Valid 1000 g Match** (or **Simulate 30s Timeout → Escalate to Lakshmi Super Mart**).
5. Switch to **Orders** → copy `success@razorpay` and click **Pay with Razorpay (test)**.
6. Switch to **Admin** → view live sales, accepted relays, CSV exports, and click **Reset** in the dock whenever ready for the next guest.
