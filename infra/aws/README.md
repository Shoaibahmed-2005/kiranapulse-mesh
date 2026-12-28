# KiranaPulse on AWS

Use the `kiranapulse` AWS project in `ap-south-1`. Terraform defines a Cognito user pool and can also create private Amazon RDS PostgreSQL. The RDS resources stay disabled until the application VPC, private subnets, API security group, and instance class are selected. Confirm the AWS plan and estimated spend before enabling the database.

## Local live sign-in

- Use the Terraform Cognito outputs or create the equivalent user pool with a public app client, Cognito managed login domain, authorization-code grant, and `openid` scope. Set the callback to `http://localhost:3000/api/session/callback` and sign-out URL to `http://localhost:3000/workspace`. Use the same hostname in the browser as in the callback.
- Create separate test users for shopper, seller, supplying partner and platform admin. Complete each first-login password change in Cognito. Get each role's immutable Cognito `sub` from its user record. A customer's first order establishes their customer ID and requires no extra database grant.
- Copy [the web environment example](../../apps/web/.env.example) to `apps/web/.env.local` and fill in `COGNITO_DOMAIN` and `COGNITO_CLIENT_ID`. Keep `APP_ORIGIN=http://localhost:3000` for the local check. In the repository root `.env`, set `COGNITO_ISSUER` and the same `COGNITO_CLIENT_ID`. Set `SECURE_COOKIES=true` in the HTTPS deployment.
- In the target KiranaPulse PostgreSQL database, grant shop and admin access using each user's Cognito UUID. Replace the placeholders before running the SQL as the database owner.

```sql
INSERT INTO merchant_memberships (user_id, store_id)
SELECT '<seller-sub>'::uuid, id FROM stores WHERE slug = 'senthil-stores';

INSERT INTO merchant_memberships (user_id, store_id)
SELECT '<partner-sub>'::uuid, id FROM stores WHERE slug = 'murugan-provision';

INSERT INTO platform_admins (user_id) VALUES ('<admin-sub>'::uuid);
```

- In the root `.env`, set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` using the keys from Razorpay Test Mode. Keep the secret local. Launch the local API, expiry worker, and web app using the repository README. Use separate browser profiles for each role.

## Hosted database

Supply the two private subnets in separate Availability Zones, their VPC, the application security group, and an approved instance size through `database_network`. The database only allows PostgreSQL connections from the API security group. Run migrations from inside that network, then use a dedicated application database role for the API and a separate role for schema changes. Configure PostgreSQL TLS with certificate validation. Keep database credentials in AWS Secrets Manager. This stack creates the database and identity layer. The ECS deployment, migration job, and secret injection are separate work.
