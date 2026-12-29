# KiranaPulse on AWS

Use the `kiranapulse` AWS project in `ap-south-1`. Terraform defines a Cognito user pool and can also create private Amazon RDS PostgreSQL. The RDS resources stay disabled until the application VPC, private subnets, API security group, and instance class are selected. Confirm the AWS plan and estimated spend before enabling the database.

## Local live sign-in

- Use the Terraform Cognito outputs or create the equivalent user pool with a public app client, Cognito managed login domain, authorization-code grant, and `openid` scope. Set the callback to `http://localhost:3000/api/session/callback` and sign-out URL to `http://localhost:3000/workspace`. Use the same hostname in the browser as in the callback.
- Create separate test users for shopper, seller, supplying partner and platform admin. Complete each first-login password change in Cognito. Get each role's immutable Cognito `sub` from its user record. A customer's first order establishes their customer ID and requires no extra database grant.
- Copy [the web environment example](../../apps/web/.env.example) to `apps/web/.env.local` and fill in `COGNITO_DOMAIN` and `COGNITO_CLIENT_ID`. Keep `APP_ORIGIN=http://localhost:3000` for the local check. In the repository root `.env`, set `COGNITO_ISSUER` and the same `COGNITO_CLIENT_ID`. Set `SECURE_COOKIES=true` in the HTTPS deployment.
- In the target KiranaPulse PostgreSQL database, grant shop and admin access using each user's Cognito UUID. Replace the placeholders before running the SQL as the database owner.

```sql
INSERT INTO merchant_memberships (user_id, store_id, portal_role)
SELECT '<seller-sub>'::uuid, id, 'seller' FROM stores WHERE slug = 'senthil-stores';

INSERT INTO merchant_memberships (user_id, store_id, portal_role)
SELECT '<partner-sub>'::uuid, id, 'partner' FROM stores WHERE slug = 'murugan-provision';

INSERT INTO platform_admins (user_id) VALUES ('<admin-sub>'::uuid);
```

- In the root `.env`, set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` using the keys from Razorpay Test Mode. Keep the secret local. Launch the local API, expiry worker, and web app using the repository README. Use separate browser profiles for each role.

## Hosted database

The demo network supplies private subnets in two Availability Zones and a security group for the ECS tasks. An existing network can supply these values and an instance size through `database_network`. The database accepts PostgreSQL connections from the ECS task security group. The bootstrap task runs migrations with the RDS-managed owner credential. The running API uses its dedicated database role and verifies the RDS certificate. AWS Secrets Manager stores both credentials.

### Mumbai demo plan

The demo Terraform switches are off by default. Plan before applying:

```powershell
$env:AWS_PROFILE = 'kiranapulse'
terraform plan -var 'cognito_domain_prefix=kiranapulse-shoaib-mumbai' -var 'enable_demo_network=true' -var 'enable_demo_registries=true' -var 'enable_demo_database=true'
```

This plans two availability zones, two private subnets for the load balancer and PostgreSQL, two subnets for task outbound traffic, two ECR repositories, and one private single-AZ PostgreSQL 17 instance. PostgreSQL accepts traffic only from the task security group. Add `enable_demo_builder=true` to create the CodeBuild image builder. Start that build with `BUILD_COMMIT` set to a full SHA from this repository.

The demo uses one day of automated RDS backups to fit the AWS Free plan.

If CodeBuild cannot start a build in the account, apply with `enable_github_builder=true` and `enable_demo_registries=true`. Run **Publish demo images** from the repository's Actions tab on `main` and supply the `github_image_builder_role` Terraform output. GitHub obtains a temporary AWS credential through OIDC. The role can push only to the two KiranaPulse ECR repositories. Both images are tagged with the workflow commit SHA. If the AWS account already has a GitHub OIDC provider, pass its ARN in `github_oidc_provider_arn`.

At Mumbai on-demand list rates, the planned steady-use baseline is approximately **$1.90 for 24 hours** or **$58 for 730 hours**, before credits or additional usage. This includes a db.t4g.micro instance at $0.021/hour, 20 GB gp3 at $0.131/GB-month, one Linux x86 Fargate task at 0.5 vCPU and 1 GB, the ALB hourly charge, and one task public IPv4 address. It excludes ALB capacity units, image storage, Secrets Manager, CloudFront usage, logs, transfers, and extra snapshots. No NAT Gateway is planned. Keep the first run short and review actual usage before leaving it running.

Add `enable_demo_edge=true` to plan the internal ALB and CloudFront HTTPS edge. No custom domain is required. Terraform connects the generated URL to Cognito while retaining the local callback.

Set `demo_https_provider=api-gateway` to use an API Gateway HTTPS endpoint if CloudFront distribution creation is unavailable. The gateway reaches the same internal ALB over a VPC link, and Terraform adds the gateway HTTPS callback to Cognito. Use the `demo_url` output for the demo.

After both commit-tagged images exist, set `demo_image_tag` to that SHA. Supply `demo_secret` as an ephemeral Terraform input with `APP_DATABASE_PASSWORD`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `DEMO_SELLER_SUB`, `DEMO_PARTNER_SUB`, and `DEMO_ADMIN_SUB`. Keep the ECS service at `demo_task_count=0` until the one-off `bootstrap_task` exits successfully. Run it in a demo egress subnet, using the task security group and an assigned public IP for AWS service access. The bootstrap task uses the RDS-managed owner secret to migrate the private database and create the limited application role. The web, API, and relay worker run together in one task with `demo_task_count=1`. The running API uses the application role. Raise `demo_secret_version` when rotating the write-only input.

## Optional Google sign-in

Create a Web application OAuth client under Google Auth Platform. Configure an External audience and basic sign-in scopes (`openid email profile`). Set the Google authorized redirect URI to `https://kiranapulse-shoaib-mumbai.auth.ap-south-1.amazoncognito.com/oauth2/idpresponse`. That callback belongs to Cognito. The web app's callback remains `/api/session/callback`.

In the Cognito console, add Google as a federated identity provider and enter the OAuth client ID and secret there. Then enable `google_sign_in_enabled` for the Terraform web app client. Cognito will display Google alongside email sign-in. Users who sign in through Google use Google's credentials. A new federated account can have a different Cognito subject from an existing email/password account, so grant merchant/admin access to the intended subject after testing it. Keep the Google OAuth secret out of Git and Terraform inputs.

## Hosting checkpoints

- Confirm the spending limit and intended public HTTPS hostname before provisioning RDS or the ECS stack. A custom hostname requires access to its DNS. The deployment must add the HTTPS callback and sign-out URLs to Cognito.
- Enter the Razorpay Test Mode credentials privately. In AWS, inject the secret from Secrets Manager and keep it in the API task only.
- Create the test identities and confirm their roles. Check customer checkout, seller sourcing, partner confirmation, Razorpay sandbox success, and admin reporting with separate sessions before the handoff.
