# Build status

## Verified locally

- Cognito sign-in and separate role sessions for customer, seller, partner, and admin. Role checks are enforced in FastAPI and PostgreSQL membership records.
- Stockout relay with atomic reservations, a timed offer worker, exact-SKU confirmation, pickup and delivery transitions, weekly supplier payables, and role-scoped views.
- A signed-in local sandbox run produced a captured Razorpay Test Mode payment for a completed ₹66 order and a ₹64.40 supplier payable.
- Fulfillment now requires verified capture. The API blocks unpaid and pending orders and the seller view shows Awaiting payment. Earlier completed test orders remain in local history.
- Admin dashboard with seven-day order activity in India time, fulfillment-stage counts, recent purchases and customer IDs, captured test sales, commission, and three audited CSV exports.
- Sign-in stays on the requested workspace and denies an account that lacks that role. A local browser-session regression with controlled identity responses confirmed that partner sign-out leaves the admin session active.
- Mobile discovery tested against local PostgreSQL and portal navigation and basket interactions exercised in Chrome.

## Remaining before the hosted handoff

1. Build and provision the ECS/ALB/CloudFront deployment, private RDS connection, migration runner, and cloud secret injection. The Mumbai Terraform preview validated the VPC, ECR, and optional RDS configuration. Cognito is provisioned. The rest of the stack has not been deployed.
2. Run the signed-in order and Razorpay Test Mode flow through the public HTTPS site and verify payment and ledger records there. Keep the public URL available during evaluation.
3. Pin the verified base commit, then share the [packet-verification assignment](packet-verification-handoff.md). The supplier currently confirms an exact SKU manually. Packet photo verification and AI bill intake remain separate work.

## Scope notes

- The first hosted demo uses the AWS-generated CloudFront hostname. Google sign-in is optional and requires a Google OAuth client.
- Customer location uses browser geolocation on secure origins. The local Wi-Fi HTTP preview supports manual Triplicane selection.
- The platform fee defaults to zero. Razorpay runs in Test Mode. Orders with payment attempts require manual cancellation resolution.
- Hosted deployment commands, role grants and current topology are in the [AWS runbook](../infra/aws/README.md).
