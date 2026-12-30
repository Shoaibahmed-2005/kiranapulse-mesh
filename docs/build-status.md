# KiranaPulse Mesh Build Status

This document tracks the current repository checkpoint and verification status across branches.

## Branches

- **`main`** (`dc10e97`): Storefront, FastAPI checkout/relay/payment/admin APIs, PostgreSQL migrations (`0001`–`0009`), AWS Cognito auth, and Terraform deployment config.
- **`feature/packet-verification`** (`02e5155`, pushed to `origin`): Offline partner packet-verification module (`apps/api/packet_verification.py`), relay usage example (`apps/api/packet_verification_example.py`), and 22 unit tests (`scripts/test-packet-verification.py`).
- **`feature/local-auth`**: Local PostgreSQL email/password auth (`0010_local_users.sql`, `apps/api/local_auth.py`, `/login` UI), packet verification wired into `apps/api/relay.py` (`0011_product_verification_fields.sql`), admin seller/partner membership management, dynamic page `<title>`, and SVG favicon.

## Verified locally

| Check | Result |
| --- | --- |
| Packet verification unit tests | `22/22` passed offline (`python scripts/test-packet-verification.py`). |
| Docker Compose stack | `db` (PostgreSQL 17, healthy), `api`, and `relay-worker` running on `127.0.0.1:8000`. |
| Store discovery & live catalogues | `GET /stores` and `GET /stores/{slug}/catalogue` return `200` for all 3 seeded Triplicane shops. |
| Local email/password auth | `/auth/signup`, `/auth/login`, `/api/session/local`, `/api/session/logout` verified (`401` wrong password, `403` cross-portal, `200` proxy access across all 4 portals). |
| Storefront Playwright checks | Category filter, basket add/increment/drawer, shop finder modal, store switching (`senthil-stores` → `murugan-provision`), and mobile viewport (`390×844`) verified. |

## Pending (out of scope for local-only run)

- **Razorpay Test Mode keys:** Local checkout payment capture requires `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in the API environment.
- **AWS hosted checkpoints:** Hosted checkout acceptance run, optional Google federated sign-in, and pre-handoff AWS checks are tracked in [infra/aws/README.md](../infra/aws/README.md).
