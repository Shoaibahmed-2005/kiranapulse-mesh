# ARCHITECTURE: Guest Demo Mode Upgrade

## Branch & Scope Rules
- **Base branch:** `feature/local-auth` (commit `be4a01e`).
- **Working branch:** `feature/guest-demo-mode`.
- **DO NOT MODIFY:** `feature/packet-verification` branch (`02e5155`) or the pure verification
  logic inside `apps/api/packet_verification.py` (only consume its existing interface).
- **Repo layout note:** Next.js App Router lives under `apps/web/app/` (not `apps/web/src/app/`).

## New Environment Variables
Add to `.env.example`, `compose.yml`, FastAPI config, and Next.js config:
- `DEMO_MODE=true` (FastAPI: enables `/demo/*` routes; default `false`)
- `RELAY_OFFER_TTL_SECONDS=120` (FastAPI: offer expiry window; default `30` when unset)
- `RELAY_WORKER_POLL_SECONDS=2` (FastAPI worker: poll interval; default `2`)
- `NEXT_PUBLIC_DEMO_MODE=true` (Next.js: renders Demo Control Bar, Tour Banner, and Presets)

## Non-Negotiable System Invariants
1. Keep portal-isolated `HttpOnly`, `SameSite=Lax` cookies intact:
   - `kp_session_orders`
   - `kp_session_seller`
   - `kp_session_partner`
   - `kp_session_admin`
2. Keep transactional `FOR UPDATE` row locking and `CHECK (reserved <= on_hand)`.
3. Keep `/api/mesh/[...parts]` strict allowlist — explicitly allowlist ONLY the new demo routes
   when `DEMO_MODE=true` or `NEXT_PUBLIC_DEMO_MODE=true`.
4. Never expose JWTs to client-side JavaScript or `localStorage`.
5. Keep plain CSS styling in `apps/web/app/store.css` and `apps/web/app/demo.css`;
   do not introduce Tailwind or new CSS frameworks into `apps/web`.

## New API Contracts

### 1. Next.js One-Click Role Switcher
`POST /api/session/demo`
- **Guard:** Returns `404` if `process.env.NEXT_PUBLIC_DEMO_MODE !== "true"`.
- **Request JSON:**
  `{ "role": "customer" | "seller" | "partner" | "admin" | "all" }`
- **Behavior:**
  - Maps role -> seeded credentials (`customer@kirana.local`, `seller@kirana.local`,
    `partner@kirana.local`, `admin@kirana.local`; password from `DEMO_SEED_PASSWORD`
    defaulting to `Password123!`).
  - Calls FastAPI `POST /auth/login` server-side for the requested role(s), verifies
    `/session/portals`, and sets the corresponding `HttpOnly` portal cookie(s).
  - When `"role": "all"`, sets all 4 portal cookies in one response so guests can open
    all portals side-by-side without logging in again.
- **Response JSON (`200`):**
  `{ "ok": true, "role": "partner", "redirectTo": "/partner" }`

### 2. FastAPI Instant Failover Simulator
`POST /demo/relay/{offer_id}/expire-now`
- **Guard:** Returns `404` if `DEMO_MODE != "true"`. Requires valid `seller`, `partner`,
  or `admin` JWT.
- **Behavior:** Inside a DB transaction, verifies `relay_attempts.id = offer_id` and
  `status = 'offered'`, updates `expires_at = clock_timestamp() - interval '1 second'`.
  `relay_worker.py` picks it up on the next poll tick (<= 2s) and automatically escalates
  the offer to `lakshmi-super-mart` (355 m).
- **Response JSON (`200`):**
  `{ "ok": true, "offer_id": "<uuid>", "status": "expiring_for_failover" }`

### 3. FastAPI Sandbox Reset & Auto-Replenish
`POST /demo/reset`
- **Guard:** Returns `404` if `DEMO_MODE != "true"`. Rate-limited in-memory (max 1 reset
  per 10 seconds to prevent abuse).
- **Behavior:**
  - Clears transient demo records (`supplier_payables`, `relay_attempts`, `test_payments`,
    `order_lines`, `orders`, `admin_export_log`) while preserving `local_users`, `stores`,
    `merchant_memberships`, `platform_admins`, and `products`.
  - Restores canonical `inventory` (`on_hand`, `reserved = 0`) for all 3 Triplicane stores.
- **Auto-Replenish Hook:** Inside `relay.py` after a partner accepts an offer, if
  `DEMO_MODE == "true"` and partner's `(on_hand - reserved) < 2`, bump `on_hand` by `+5`
  so consecutive judges never exhaust demo stock.
- **Response JSON (`200`):**
  `{ "ok": true, "restored_stores": 3, "restored_skus": 15 }`

### 4. Packet Verification Presets (Frontend -> Existing `POST /partner/offers/{id}/decision`)
No changes to `packet_verification.py` required. Frontend populates the existing
verification payload fields on `/partner`:
- **Preset A (`Valid Match`):** Exact brand/variant/weight matching the offered SKU -> returns `matched`.
- **Preset B (`Wrong 5 kg Lookalike`):** Matching brand & variant, conflicting pack size
  (`5 kg`) -> triggers deterministic `mismatch` + `pack_size_mismatch`.
- **Preset C (`Blurry / Unreadable Photo`):** `readable: false` photo payload -> triggers `needs_review` + `photo_unreadable`.
