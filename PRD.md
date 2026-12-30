# PRD: KiranaPulse Mesh — Guest & Judge Zero-Friction Sandbox

## Objective
Enable any competition judge or guest to test the full multi-role KiranaPulse Mesh workflow
(Customer -> Seller -> Partner -> Payment -> Admin) solo in under 3 minutes without typing
passwords, guessing barcodes, hitting empty categories, or breaking stock for the next guest.

## Target User & Constraints
- **User:** Non-technical retail judge or guest on desktop or mobile browser.
- **Time budget:** 2 to 3 minutes total.
- **Zero-setup rule:** Guests must never need to open `/login`, remember `Password123!`,
  or inspect Swagger docs to complete the loop.
- **Production safety:** Every demo shortcut MUST be gated behind `DEMO_MODE=true` (API)
  and `NEXT_PUBLIC_DEMO_MODE=true` (Web). When `false`, zero demo UI or endpoints exist.

## Non-Technical Guardrails (Agents Must Enforce)
1. **Customer Privacy Story:** On `/partner`, visibly display a muted trust badge:
   `Customer identity hidden · SKU & selling shop only`. Never add customer name, phone,
   or address to any partner view or API response.
2. **Authentic Triplicane Catalogue:** All seeded products must be recognizable Indian
   household staples priced accurately in INR (`price_paise`) across `Pantry`, `Dairy`,
   and `Produce`. No placeholder names ("Item 1", "Test Product").
3. **Visible Safeguards:** Do not silently disable guarded buttons.
   - If a guest clicks **Mark Ready** on `/seller` before paying, show an explicit inline
     toast/banner: `Payment capture required before fulfillment (HTTP 409 guard active).`
   - If a guest tests the wrong 5 kg packet preset on `/partner`, show the exact
     `mismatch` status and `ReasonCode` returned by `packet_verification.py`.
4. **Copyable Payment Helper:** Directly under **Pay with Razorpay (test)** on `/orders`,
   show a compact helper strip: `Test UPI: success@razorpay` with a 1-click Copy button.

## The 5-Step Guided Guest Journey ("Try the Mesh" Banner)
Render a compact, collapsible 5-step progress strip across `/`, `/orders`, `/seller`,
`/partner`, and `/admin` when `NEXT_PUBLIC_DEMO_MODE=true`:

1. **Order a Stockout (`/`)** — Add `Aashirvaad Whole Wheat Atta 1 kg` (marked *Out here · partner stock check*) + any in-stock item and checkout.
2. **Trigger the Mesh (`/seller`)** — Click **Request partner stock** on the new order.
3. **Verify & Accept (`/partner`)** — Test a wrong `5 kg` lookalike (rejected), then accept with the valid `1 kg` preset (or simulate timeout failover to Lakshmi Super Mart).
4. **Pay in Test Mode (`/orders`)** — Complete Razorpay Test checkout using `success@razorpay`.
5. **Fulfill & Audit (`/seller` & `/admin`)** — Mark the paid order ready, then inspect live test sales, commission, and CSV exports.
