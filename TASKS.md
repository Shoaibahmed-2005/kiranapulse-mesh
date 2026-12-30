# TASKS: KiranaPulse Mesh Guest Sandbox Sprint

## Wave 1: Data, Backend & Session Plumbing

### [A1-Data]
- [x] **T1: Compose & env config** (`DEMO_MODE`, `RELAY_OFFER_TTL_SECONDS`, `RELAY_WORKER_POLL_SECONDS`, `NEXT_PUBLIC_DEMO_MODE`, Razorpay keys)
- [x] **T2: Expand `database/seed.sql` to 15 Indian SKUs** across `Pantry` (7), `Dairy` (4), `Produce` (4) with `brand`, `variant`, `pack_grams`, `price_paise`; 3 hero stockouts at `senthil-stores` (`aashirvaad-atta-1kg`, `amul-butter-100g`, `fortune-oil-1l`) stocked at both `murugan-provision` and `lakshmi-super-mart`.

### [A2-Backend]
- [x] **T3: Configurable Relay TTL & Fast Demo Polling** (`RELAY_OFFER_TTL_SECONDS`, `RELAY_WORKER_POLL_SECONDS`)
- [x] **T4: Implement `apps/api/demo.py` & mount conditionally in `main.py`** (`POST /demo/relay/{offer_id}/expire-now`, `POST /demo/reset`)
- [x] **T5: Partner Stock Auto-Replenish in Demo Mode** (`on_hand += 5` if `on_hand - reserved < 2`)

### [A3-ProxyAuth]
- [x] **T6: Implement `POST /api/session/demo`** (`role`: `customer` | `seller` | `partner` | `admin` | `all`)
- [x] **T7: Update `/api/mesh/[...parts]` Allowlist** (`POST /demo/reset`, `POST /demo/relay/:id/expire-now` when demo mode enabled)

## Wave 2: Guest-Facing Demo UX

### [A4-Frontend]
- [x] **T8: Build `DemoControlBar.tsx` & mount in `layout.tsx`**
- [x] **T9: Build `DemoTourBanner.tsx`** (collapsible 5-step guided strip with `sessionStorage`)
- [x] **T10: Partner Interactive Packet Presets, Privacy Badge & Failover Button (`/partner`)**
- [x] **T11: Seller 409 Guardrail Toast & Orders Razorpay Helper (`/seller`, `/orders`)**

## Wave 3: Automated Verification & Final Gate

### [A5-QA]
- [x] **T12: Write `scripts/test-demo-mode.py`**
- [x] **T13: Run Full Regression Suite** (`test-packet-verification.py`, `npx tsc --noEmit`, `test-demo-mode.py`)
- [x] **T14: Update `docs/build-status.md`**
