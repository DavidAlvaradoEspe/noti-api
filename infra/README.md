# `noti-infra` — AWS CDK (Python) for the Live `noti-api` Backend MVP

Backend-only Infrastructure as Code (IaC) using **AWS CDK v2 (Python + `uv`)** mirroring the currently deployed `noti-api` MVP (`https://api.mysitepage.me/docs`).

> Frontend (`noti-fe`) S3 + CloudFront hosting is intentionally excluded from this backend repository so each service owns its own lifecycle.

## Stack Architecture (`NotiMvpStack`)

| Module | AWS Resources Provisioned |
| :--- | :--- |
| [`noti_infra/network.py`](noti_infra/network.py) | Dedicated VPC (`10.0.0.0/16`, 2 AZs, `0` NAT Gateways), Public + Private Isolated subnets, VPC Flow Logs (7-day CloudWatch retention), Zero-SSH EC2 Security Group (`80`/`443` only), SG-chained RDS Security Group (`5432` strictly from EC2 SG). |
| [`noti_infra/compute_data.py`](noti_infra/compute_data.py) | Amazon ECR (`IMMUTABLE` tags, scan-on-push, keep last 10 images), private RDS PostgreSQL `18.3` (`db.t4g.micro`, Single-AZ, encrypted, Secrets Manager credentials), EC2 `t3.micro` (Amazon Linux 2023, 20 GB encrypted `gp3`, IMDSv2 required, Zero-SSH), least-privilege EC2 IAM role (`SSM` + `grant_pull` ECR + Secrets Manager read + scoped `SES` sender), automated Nginx reverse-proxy (`127.0.0.1:8000`) & `.env` bootstrap from Secrets Manager. |
| [`noti_infra/cicd.py`](noti_infra/cicd.py) | Customer-managed KMS key (auto-rotation enabled), KMS-encrypted S3 artifact bucket (30-day TTL), CodeBuild build & deploy projects (`STANDARD_8_0`, 30-day CloudWatch LogGroups, `buildspec-build.yml` / `buildspec-deploy.yml`, scoped `ssm:SendCommand`), CodePipeline **V2** (`QUEUED` execution mode) connected to GitHub via CodeConnections. |

All physical resource names are CDK-generated so you can deploy a test/staging stack into the same AWS account without colliding with existing live resources.

## Quick Start

Run all commands below from the `infra/` directory.

### 1. Install dependencies

```bash
uv sync
```

### 2. Run CDK assertion + `cdk-nag` (`AwsSolutionsChecks`) tests

```bash
uv run pytest -v
```

### 3. Synthesize CloudFormation in strict mode (\$0 AWS cost)

```bash
npx aws-cdk synth --strict
```

*(On Windows PowerShell with restricted script execution, use `npx.cmd aws-cdk synth --strict`.)*

The synthesized CloudFormation template is written to `infra/cdk.out/NotiMvpStack.template.json` and validated against `cdk-nag` (`AwsSolutionsChecks`) with zero unsuppressed errors.

### 4. Deploy to AWS (optional)

```bash
npx aws-cdk bootstrap
npx aws-cdk deploy --strict \
  --parameters GitHubConnectionArn="arn:aws:codeconnections:<region>:<account>:connection/<id>"
```

#### Post-Deploy HTTPS Setup (Cloudflare Full Strict TLS)

- `UserData` configures Nginx to redirect plaintext port `80` → `https://` (`301`), terminates TLS 1.2/1.3 on port `443` with a temporary self-signed certificate (`/etc/ssl/noti-api/origin.pem` and `origin.key`), applies the `5 req/min` auth rate limit (`CF-Connecting-IP`) to `/v1/auth/register`, `/v1/auth/token`, and `/v1/auth/login`, and generates `/home/ec2-user/noti-api/.env` (`chmod 600`) from the RDS Secrets Manager secret.
- Before pointing `api.mysitepage.me` to `Ec2PublicIp` with Cloudflare **Full (Strict)** TLS, connect via **AWS Systems Manager Session Manager** (Zero-SSH), replace `/etc/ssl/noti-api/origin.pem` and `/etc/ssl/noti-api/origin.key` (`chmod 600`) with your Cloudflare Origin Certificate, and validate + reload Nginx:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

#### Updating `ses_sender_email` on an Existing Host

Changing the `ses_sender_email` context value updates the EC2 IAM `ses:FromAddress` condition immediately, but EC2 `UserData` does not rewrite an existing `/home/ec2-user/noti-api/.env` on an in-place stack update. After deploying a sender change, update `SES_FROM_EMAIL` via SSM Session Manager and restart the container (or replace the EC2 host and update DNS):

```bash
sed -i 's/^SES_FROM_EMAIL=.*/SES_FROM_EMAIL=<new-verified-sender>/' /home/ec2-user/noti-api/.env
docker restart noti-api
```
