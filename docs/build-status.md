# Build status

## Verified locally

- Cognito sign-in and separate role sessions for customer, seller, partner, and admin. Role checks are enforced in FastAPI and PostgreSQL membership records.
- Stockout relay with atomic reservations, a timed offer worker, exact-SKU confirmation, pickup and delivery transitions, weekly supplier payables, and role-scoped views.
- A signed-in local sandbox run produced a captured Razorpay Test Mode payment for a completed ₹66 order and a ₹64.40 supplier payable.
- Fulfillment now requires verified capture. The API blocks unpaid and pending orders and the seller view shows Awaiting payment. Earlier completed test orders remain in local history.
- Admin dashboard with seven-day order activity in India time, fulfillment-stage counts, recent purchases and customer IDs, captured test sales, commission, and four audited CSV exports.
- Sign-in stays on the requested workspace and denies an account that lacks that role. A local browser-session regression with controlled identity responses confirmed that partner sign-out leaves the admin session active.
- Mobile discovery tested against local PostgreSQL and portal navigation and basket interactions exercised in Chrome.

## Verified on AWS

- The [Mumbai demo](https://rcc6oj4je4.execute-api.ap-south-1.amazonaws.com) runs on one healthy ECS Fargate task. API Gateway reaches its internal load balancer through a VPC link.
- Private RDS initialization completed with the schema, restricted application database role, demo stock, and portal memberships.
- The deployed storefront loads its images and returns nearby stores from PostgreSQL. The four protected APIs reject unauthenticated requests, and their sign-in redirects use the hosted Cognito callback with secure session cookies.

## Remaining before the hosted handoff

1. Verify the signed-in order, Razorpay Test Mode capture, and reporting through the HTTPS site using the existing demo accounts.
2. Pin the verified base commit, then share the [packet-verification assignment](packet-verification-handoff.md). The supplier currently confirms an exact SKU manually. Packet photo verification and AI bill intake remain separate work.

## Scope notes

- The hosted demo uses an AWS-generated HTTPS hostname. Google sign-in is optional and requires a Google OAuth client.
- Customer location uses browser geolocation on secure origins. The local Wi-Fi HTTP preview supports manual Triplicane selection.
- The platform fee defaults to zero. Razorpay runs in Test Mode. Orders with payment attempts require manual cancellation resolution.
- Hosted deployment commands, role grants and current topology are in the [AWS runbook](../infra/aws/README.md).
