# KiranaPulse build checkpoint

The local signed-in relay and actual Razorpay Test Mode flow succeeded. PostgreSQL confirmed a completed paid order and its supplier payable. A manual edge-case test found fulfillment could previously complete with no payment attempt. The seller API now requires captured payment for pickup and delivery, and the UI shows Awaiting payment until capture. Historical test orders were left intact.

AWS hosting preparation adds a gated demo VPC, ECR and private database configuration, a production web Dockerfile, and GitHub Actions image builds. The AWS-generated HTTPS address will be used. The deployment preview has not been applied. ECS, CloudFront, cloud secrets and a hosted acceptance run remain pending.

Read this alongside the [build plan](KiranaPulse-Build-Plan.pdf). It captures requirements added after the PDF. Resume here when Shoaib says “start again.”

## Resume point

- Bootstrap is in progress. The storefront preview, wordmark, catalogue API, local database setup, and membership schema are in place. The full order-to-ledger milestone is open.
- The local `.env` is configured and `python scripts/setup-local-db.py` completed against Windows PostgreSQL. The catalogue API confirmed Senthil's atta stockout and Murugan's availability. Build authenticated checkout and atomic reservation next.
- Build a responsive website with mobile and desktop acceptance checks. The packet-verification assignment is specified in [DANISH-HANDOFF.md](DANISH-HANDOFF.md).
- The storefront and customer, seller, and partner workspaces now use the order endpoints through a same-origin session proxy. Checkout, relay, and fulfillment use PostgreSQL transactions. A separate worker advances timed-out offers. Local integration tests cover concurrency, retry, authorization, cancellation, exact SKU, expiry, and both fulfillment paths. A mobile Chrome test passed the pickup flow with a simulated identity provider and API. Live Supabase credentials and shop memberships are still needed for a full connected browser run.
- Mobile store discovery was verified in Chrome against local PostgreSQL. Admin summary, audited CSV exports, and weekly supplier payables are implemented. Razorpay test checkout and capture verification were tested with mocked provider responses. Live test-mode keys and a real provider checkout are pending. Default test commission is zero. AI intake and cloud deployment remain open.
- The hosted database is planned for private Amazon RDS PostgreSQL. Local Windows PostgreSQL remains available for development. The app now uses Cognito managed sign-in and verifies Cognito access tokens on the API. AWS setup and live credentials are described in [the infrastructure setup](infra/aws/README.md). Real Cognito and Razorpay browser runs are still handoff gates.
- Terraform created the Cognito user pool, app client, and domain in `ap-south-1`. Local environments point at the pool. The RDS resources remain disabled until the application private network and instance size are selected. Terraform validation, signed token fixture tests, callback tests with a simulated provider, checkout integration, and the frontend production build passed.
- The catalogue opens directly on products. The customer, seller, and supplier have distinct entry URLs (`/orders`, `/seller`, `/partner`) and return from Cognito to the selected workspace. The Cognito hosted page uses the KiranaPulse classic theme. Google federation is optional and awaits a Google OAuth client.

## Four experiences

| Experience | Scope |
| --- | --- |
| Customer | Basket, pickup or shop delivery, test payment, and own order timeline |
| Selling merchant | Own catalogue, orders, relay requests, and settlement |
| Supplying partner | Assigned offers, packet verification, handoffs, and partner payables |
| Platform admin | Platform activity, commission totals, and separate customer, selling-store, and partner exports |

A single merchant can sell on one order and supply another. Store membership and the corresponding order or relay assignment determine access. Admin access is a separate grant. Test those checks at the API and preserve supplier privacy.

## Razorpay and commission

- Use Razorpay test mode. Create payment orders server-side, verify the returned payment signature and provider status, and bind the amount and IDs to the original order. Verify webhook signatures if enabled. Keep private keys server-side.
- Commission replaces the earlier zero-platform-commission assumption. Agree on rate, calculation basis, and who pays before enabling it. Save the applied rule and amount in paise with the order. The supplier margin split is a separate entry.
- Record test payment and commission once. All dashboards read from those persisted records. Label test earnings clearly. Test payment success, failure, mismatched amount, invalid signature, and duplicate callbacks.
- Authorize and audit admin exports. Use separate dataset field allowlists and formula-safe CSV encoding. Test that customers and merchants cannot access any admin export.

## Location, search, and filtering

- Ask for browser geolocation after a customer chooses “Use my location.” Provide manual area selection when location is unavailable or declined. Use OpenStreetMap-based mapping or geocoding when appropriate. Browser permission is what supplies a device position.
- Rank customer stores by distance and show availability or fulfillment filters. Use the selling store's coordinates for relay routing. Require the exact SKU and available quantity, restrict candidates to the 1 km service radius, and order eligible partners by distance with a stable tie-break.
- Let the seller initiate a relay, then offer it to one partner at a time and advance on decline or expiry. Also allow a seller to select a specific eligible partner when operationally useful. Accept and reserve in one transaction. Keep customer coordinates off the supplying partner view.
- Customer search covers shops and groceries. Seller search covers orders, inventory, and eligible partners. Partner search covers relay SKU, status, and deadline. The admin view filters exports and metrics by dataset and date.
- `apps/api/distance.py` provides straight-line distance. Connect it to discovery and relay ranking in the next slice. Any future road-distance estimate should be labeled separately.

## Verification to carry forward

Latest passing checks: production Next.js build and TypeScript, Chrome at 390 px with category filter and basket controls, distance fixture ordering, a scratch PostgreSQL 18 catalogue check with setup run twice, and the same catalogue checks against the user's local PostgreSQL server.

Check both fulfillment paths, cross-store denial, concurrent reservation contention, partner timeout and expiry, wrong-pack rejection, duplicate ledger writes, mobile presentation, and keyboard navigation.
