# Noti API

[![CI](https://github.com/DavidAlvaradoEspe/noti-api/actions/workflows/ci.yml/badge.svg)](https://github.com/DavidAlvaradoEspe/noti-api/actions/workflows/ci.yml)

An asynchronous backend REST API for multi-channel notification management built with **FastAPI**, **SQLAlchemy 2 (async + `asyncpg`)**, and **PostgreSQL**, following **Clean Architecture**. Email delivery integrates with **Amazon SES v2**, while SMS and Push channels are simulated for local and demo workflows.

## Deployed App (AWS Production)

- **Interactive API Docs (Swagger UI):** https://api.mysitepage.me/docs
- **Readiness Health Check:** https://api.mysitepage.me/health/ready

### Quick Try on Swagger UI

1. Create a test account using `POST /v1/auth/register` (include `invite_code` when invite-only registration is enabled on the live deployment).
2. Click **Authorize** in the top-right corner of `/docs` and sign in with your email and password (Swagger automatically exchanges them for a JWT via `POST /v1/auth/token`).
3. Try `GET /v1/users/me` and `POST /v1/notifications`.

> **Note on Amazon SES (Production Access & Invite-Only Signup):** Amazon SES v2 runs with **Production Access** granted, so registered users can deliver real emails to any valid recipient address. To protect SES sender reputation and prevent automated abuse on this public demo, production signups are gated by a rotatable `REGISTRATION_INVITE_CODE` alongside strict per-user (**10/day**) and global (**100/day**) email quotas. If you would like an invite code to test live email delivery, feel free to contact me on LinkedIn (linked on my [GitHub profile](https://github.com/DavidAlvaradoEspe)).

## Architecture & CI/CD

```mermaid
flowchart LR
    Client["Client / Swagger UI"] -->|HTTPS| CF["Cloudflare (Full Strict TLS)"]
    CF -->|"Origin Cert (443)"| Nginx["Nginx on EC2 (Rate Limit + Proxy)"]
    Nginx -->|"127.0.0.1:8000"| API["Noti API Container"]
    API -->|"TCP 5432 (SG-to-SG)"| RDS["Private AWS RDS (PostgreSQL 18)"]
    API -->|"IAM Instance Profile"| SES["Amazon SES v2 (Production)"]

    GH["GitHub (main)"] -->|CodeConnections Webhook| CP["AWS CodePipeline V2"]
    CP --> CB["CodeBuild: Lint, Unit Tests, Docker Build"]
    CB -->|"Immutable Tag"| ECR["Amazon ECR (Last 3 Images)"]
    CP --> CD["CodeBuild Deploy"]
    CD -->|"SSM Run Command (No SSH)"| API
```

## Features

- **Authentication & Password Security:** OAuth2 JWT Bearer tokens (`PyJWT`), Argon2id password hashing (`pwdlib`), local password strength policy on registration, and a dedicated non-blocking breach-check endpoint (`POST /v1/auth/password-check`) using Have I Been Pwned k-anonymity (`fail-open`, `Cache-Control: no-store`) intended for frontend signup UX.
- **User Management:** User registration, authenticated profile (`GET /v1/users/me`), public profile lookup (`GET /v1/users/{user_id}`), owner-only updates (`PATCH`), and soft deactivation (`DELETE`) that immediately invalidates existing tokens. Enforces Unicode-normalized (`NFC` + `casefold()`) uniqueness for usernames and emails.
- **Multi-Channel Notifications:** Create, list (paginated), update, and soft-delete (`deleted_at`) notifications across `EMAIL` (real Amazon SES v2), `SMS` (simulated), and `PUSH` (simulated), with per-recipient delivery status tracking (`PENDING` -> `SENT` / `FAILED`).
- **Concurrency-Safe Daily Quotas:** PostgreSQL-backed daily email quotas (**10 emails/user/day** and **100 emails/day globally** in UTC), returning `429 Too Many Requests` with a `Retry-After` header when exceeded.
- **Operational Endpoints:** Liveness (`GET /health`) and database readiness (`GET /health/ready`) probes.

## Pre-Requisites

- Docker installed (without `sudo`)
- Docker Compose v2 installed (without `sudo`)
- Free local ports: `8000` (API), `5432` (dev PostgreSQL), and `5433` (test PostgreSQL)
- *(Optional, only if running outside Docker: Python 3.14+ and `uv`)*

## How to Run the App

`up_dev.sh` automatically generates `.env` from [`.env.example`](.env.example) with random hex values for `SECRET_KEY` and `POSTGRES_PASSWORD` (only if `.env` does not already exist), starts PostgreSQL 17, applies Alembic migrations, and launches the API:

```sh
chmod +x ./up_dev.sh
./up_dev.sh
```

Run `docker compose down` to stop the containers while preserving your local PostgreSQL data in the `postgres-data` volume.

> **Windows PowerShell users:** Run `./up_dev.sh` from **Git Bash** or **WSL**, or copy `.env.example` to `.env`, set `SECRET_KEY` and `POSTGRES_PASSWORD`, and run `docker compose up --build`.
>
> **Local Email Note:** All endpoints work locally without an AWS account. Sending real emails through Amazon SES requires valid AWS credentials and a verified sender identity.

## How to Run the Tests

`up_test.sh` runs the full suite (67 unit + integration tests) inside Docker against an ephemeral in-memory (`tmpfs`) PostgreSQL 17 database and cleans up the test database container on exit — no local Python or `uv` installation required:

```sh
chmod +x ./up_test.sh
./up_test.sh
```

If you develop locally with `uv`, you can also use the `poethepoet` shortcuts:

```sh
uv run poe test-unit  # Unit tests only (no Docker or DB)
uv run poe test       # Full suite using local uv + Docker db-test
uv run poe lint       # Ruff check + format check
```

## Tech Stack

- **Backend:** Python 3.14, FastAPI 0.165, SQLAlchemy 2.1 (async) + `asyncpg`, Pydantic v2, Alembic, `pwdlib[argon2]`, PyJWT, `httpx`, `boto3` (SES v2), `uv`, Ruff, Pytest
- **Database & Containers:** PostgreSQL 17 (local Docker) / PostgreSQL 18 (AWS RDS), Docker multi-stage builds (non-root `noti` user), Docker Compose
- **Cloud & DevOps:** GitHub Actions, AWS EC2 (`t3.micro`), AWS RDS (private), Amazon ECR, AWS CodePipeline V2, AWS CodeBuild, AWS Systems Manager (SSM Run Command), Nginx, Cloudflare

## Decisions Made

### Code & Architecture Decisions

- **Clean Architecture + Unit of Work:** Keeps business rules (`application/`) completely decoupled from FastAPI, SQLAlchemy, and external SDKs. Services coordinate atomic database transactions via a Unit of Work while repositories flush changes, making unit tests fast and deterministic with in-memory fakes.
- **Explicit Database Migrations (Alembic):** Tables are never auto-created at application startup. Schema evolution is strictly versioned with Alembic migrations, executed by a dedicated `migrate` container locally and before container swap during production deployments.
- **Pessimistic Locking & 2-Transaction Quota Reservation for Notifications:** Enforcing daily email quotas (**10/user/day** and **100/day globally**, UTC) under concurrent requests uses a PostgreSQL transaction-scoped advisory lock (`pg_advisory_xact_lock`) to prevent race conditions. Transaction 1 acquires the lock, counts deliveries (intentionally including `PENDING`, `FAILED`, and soft-deleted notifications so quotas cannot be bypassed), inserts `PENDING` delivery rows, and commits—releasing the DB lock and connection *before* calling Amazon SES. A second short transaction records final `SENT`/`FAILED` outcomes.
- **Argon2id + Non-Blocking HIBP Breach Check (`k-anonymity`):** Passwords are hashed with Argon2id (`pwdlib`). Registration enforces deterministic local strength rules, while `POST /v1/auth/password-check` provides a non-blocking Have I Been Pwned check (sending only the first 5 SHA-1 hash characters and failing open if HIBP is unavailable) so a frontend can warn users without blocking signups on third-party outages.
- **Unicode-Safe Identifier Uniqueness:** Usernames and emails are canonicalized with Unicode `NFC` + `casefold()` keys backed by PostgreSQL unique constraints (`SQLSTATE 23505` mapped cleanly to `400`), preventing lookalike duplicates.
- **In-Memory (`tmpfs`) PostgreSQL for Integration Tests:** Running `db-test` in RAM on port `5433` keeps the 67-test suite fast (no disk `fsync`), completely isolated from local dev data (`5432`), and faithful to real PostgreSQL semantics (`pg_advisory_xact_lock`, Alembic migrations, unique constraints) rather than SQLite approximations.

### Password worker threads

The [auth service](src/noti_api/application/auth/service.py) defines one shared `_password_workers` executor per API process. Its `max_workers=4` setting allows up to four simultaneous password operations. Registration submits a hash, and login submits one verification. For an unknown email, login verifies against a dummy Argon2 hash and then rejects the request. The [password hasher](src/noti_api/infrastructure/security/password_hasher.py) creates that dummy hash once per process.

If all four workers are busy, the next password operation waits. The event loop can handle other requests while it waits. With two API processes, up to eight password operations can run at once. Four is an initial concurrency limit. The appropriate value depends on CPU, available memory, and measured login load.

### Deployment & Infrastructure Decisions

- **GitHub Actions CI + AWS CodePipeline CD (Why Not CircleCI or Coveralls?):**
  - **Why GitHub Actions over CircleCI:** [`.github/workflows/ci.yml`](.github/workflows/ci.yml) is native to GitHub (zero third-party CI accounts or secrets), runs Ruff linting plus all 67 unit and integration tests against a real PostgreSQL 17 service container on every push and Pull Request, and provides an auditable public status badge. Production deployment stays cleanly separated inside AWS CodePipeline. Adding CircleCI alongside GitHub and AWS would add unnecessary tool sprawl.
  - **Why no Coveralls:** Instead of chasing a standalone coverage percentage or managing external coverage tokens, test confidence is focused on real behavioral coverage (transactions, advisory locks, Unicode constraints, auth permissions, and external provider error handling).
- **Cloudflare + Nginx Reverse Proxy + Rate Limiting:** The production domain (`api.mysitepage.me`) is routed through Cloudflare with `Full (strict)` TLS using a Cloudflare Origin Certificate installed in Nginx on EC2. Nginx proxies to the FastAPI container bound strictly to `127.0.0.1:8000` and applies per-IP rate limiting (`5 req/min`, honoring `CF-Connecting-IP`) on auth endpoints (`/v1/auth/register`, `/v1/auth/token`, `/v1/auth/login`).
- **Amazon SES v2 in Production Mode with Invite-Only Signup & Quotas:** Email delivery uses Amazon SES v2 with **Production Access** authenticated through an EC2 IAM Instance Profile (least-privilege `ses:SendEmail` restricted to `noreply@mysitepage.me`, zero static AWS keys). To prevent automated abuse and protect SES sender reputation, public registration is protected by an optional, rotatable `REGISTRATION_INVITE_CODE` (validated in constant time before Argon2 hashing or database writes) alongside the 10/user and 100/global daily quotas.
- **Private RDS with Security Group Chaining:** PostgreSQL 18 on AWS RDS has public access disabled and only accepts port `5432` from the EC2 Security Group.
- **Zero-SSH Automated CI/CD (CodePipeline V2 -> CodeBuild -> ECR -> SSM):** EC2 has no port `22` open and no SSH keys. Every push to `main` triggers CodePipeline via AWS CodeConnections (GitHub App), runs Ruff lint and unit tests in CodeBuild, pushes an immutable Docker image (`<commit>-<build>`) to Amazon ECR (lifecycle policy keeps the last 3 images), and deploys via AWS SSM `AWS-RunShellScript` with `flock` deploy locking, `alembic upgrade head`, `/health/ready` verification, and automatic rollback to the previous image if startup or readiness fails.

## Areas to Improve

- **Multi-AZ Production Infrastructure:** Evolve the backend MVP AWS CDK stack (`infra/`) into a full Multi-AZ architecture with WAF, ALB, Auto Scaling Group in private subnets, and RDS Multi-AZ.
- **Asynchronous Delivery Queue:** Decouple external notification delivery from HTTP request latency using Amazon SQS + background workers with exponential backoff retries and a Dead-Letter Queue (DLQ).
- **Real SMS & Push Providers:** Replace the simulated SMS and Push adapters with real providers (e.g., AWS SNS, Twilio, Firebase Cloud Messaging).
- **Extended Auth Lifecycle:** Add email verification, refresh tokens, password reset flows, and explicit session revocation.
- **Observability:** Add structured JSON logging and OpenTelemetry metrics/tracing.

## Development Approach & AI Usage

In the spirit of full transparency:

- **Core Foundation (Built Without AI):** The base REST API fulfilling the core challenge requirements—including the initial Clean Architecture structure, core domain/application design, and foundational endpoints—was written manually without AI assistance.
- **Hands-On Infrastructure & Operations:** Dockerization, AWS infrastructure setup (EC2, private RDS, SES, IAM, ECR, CodePipeline/CodeBuild/SSM), Nginx reverse proxy, and Cloudflare TLS configuration were configured hands-on.
- **Guided AI Collaboration (Not Autopilot Generation):** After establishing the base project, AI was used strictly as an interactive technical mentor and code reviewer—asking for step-by-step guidance on more advanced production patterns (such as PostgreSQL advisory locks, HIBP k-anonymity, least-privilege IAM policies, rollback-safe SSM deploys, and code/documentation refinement)—with every technical decision cross-checked against official documentation (FastAPI, SQLAlchemy, PostgreSQL, and AWS).

## Project Structure

```text
.
├── .github/workflows/ci.yml # GitHub Actions CI (Ruff + 67 unit & integration tests on Postgres 17)
├── src/noti_api/
│   ├── application/         # Use cases, policies, ports (UoW, repositories, channels, security)
│   ├── infrastructure/      # SQLAlchemy models/repos, AWS SES v2, HIBP client, Argon2/JWT
│   ├── presentation/        # FastAPI routers (/v1/*, /health*), schemas, auth dependencies
│   └── main.py              # App factory, CORS middleware, lifespan wiring
├── migrations/              # Alembic schema migrations
├── tests/                   # Unit tests (fakes) and integration tests (real PostgreSQL)
├── scripts/deploy-ec2.sh    # Zero-SSH SSM deployment script with readiness check & rollback
├── buildspec-build.yml      # AWS CodeBuild CI + immutable ECR image push
├── buildspec-deploy.yml     # AWS CodeBuild SSM deployment trigger
├── Dockerfile               # Multi-stage image (builder, test, non-root runtime)
├── compose.yaml             # Local Postgres, migrations, API, and in-memory test DB
├── up_dev.sh                # One-command local environment bootstrap & startup
└── up_test.sh               # One-command Dockerized full test suite runner
```

## Routes & Environment Variables

- **Local Swagger UI:** http://127.0.0.1:8000/docs
- **Live Swagger UI:** https://api.mysitepage.me/docs
- **Environment Variables:** See [`.env.example`](.env.example) for all required and optional configuration variables (auto-populated for local development by `./up_dev.sh`).
