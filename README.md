# OpsIQ

**Business Operations Intelligence & Automation Platform**<br>
A portfolio project for the fictional **Northstar Technology Services** company.

OpsIQ brings IT service work, technology assets, and operational reporting into a shared workspace. The intended audience includes service desk analysts, IT managers, department leads, business analysts, and executives.

**Current release: platform foundation, service-ticket workflows, and first-party authentication (0.1.0).** Provisioned users can sign in, use server-backed sessions, and create, review, assign, and update tickets through approved lifecycle transitions. Ticket history records the authenticated actor for new changes; prior unattributed events remain intact. Role-specific permissions, asset workflows, operational metrics, and Power BI integration remain planned. Use synthetic data only.

## Business problem

Northstar's hypothetical teams rely on disconnected spreadsheets and manual handoffs. They cannot consistently explain ticket ownership, asset assignment, service-level performance, or the quality of management reports. OpsIQ will make these processes explicit and turn validated operational records into dependable decision support.

This project demonstrates requirements analysis, relational modeling, API design, frontend engineering, testing, data analysis, and technical documentation. It does not claim measured business benefits before workflows and data exist.

## Implemented and planned

| Available now | Planned for later |
| --- | --- |
| Responsive workspace, collapsible sidebar, mobile navigation | Role-specific permissions and user administration |
| Light/dark themes and reusable UI states | Asset ownership and inventory |
| Tickets route plus seven honest placeholders | Public signup and password recovery |
| Development-only live API status | CSV validation and import workflows |
| API liveness, database readiness, ticket API, OpenAPI docs | SLA monitoring and workflow automation |
| Ticket creation and paginated listing with safe validation | KPIs, analytics, exports, Power BI |
| Active-user assignment, approved status transitions, authenticated history attribution | |
| Login, server-side sessions, CSRF/origin checks, and ticket API protection | |
| Organization, ticket, and asset models with Alembic migrations | |
| Asset create/list/detail API with tag/name search (backend only) | Asset forms, selectors, assignment, and lifecycle |
| Compose, lockfiles, tests, lint, type checks, CI definition | Production deployment and security hardening |

### Technology stack

- **Frontend:** React 19, TypeScript 6, Vite 8, Tailwind CSS 4, React Router 8, TanStack Query 5, Lucide. Recharts 3 is installed for future charts; no charts or invented KPIs are rendered.
- **Backend:** Python 3.12–3.14 (3.13 recommended), FastAPI, SQLAlchemy 2, Pydantic 2, Alembic, Psycopg 3.
- **Database:** PostgreSQL 18, UUID primary keys, timezone-aware timestamps.
- **Quality:** Pytest, Ruff, mypy, ESLint, Prettier, Vitest, React Testing Library, GitHub Actions.
- **Development:** Node.js 24 LTS, npm, uv, Docker Desktop and Compose v2+.

Exact frontend versions are in `frontend/package-lock.json`; Python dependencies are pinned across platforms in `backend/uv.lock`. Use `npm ci` and `uv sync --frozen` for reproducible installs.

The first asset backend slice is documented in [Asset API](docs/api/assets.md). Follow the [Blocks 5–9 code walkthrough](docs/learning/asset-inventory-blocks-5-9.md) for a small review of validation, storage, and transactions. `/assets` in the frontend remains a placeholder; no asset editing or lifecycle operations are available yet.

## Architecture

```mermaid
flowchart LR
    Browser[React workspace :5173] -->|HTTP /api/v1| API[FastAPI modular monolith :8000]
    API -->|SQLAlchemy + Psycopg| DB[(PostgreSQL 18 :5432)]
    Migration[Alembic migrations] --> DB
    DB -. planned curated views .-> BI[Power BI / analytics]
```

The frontend uses a typed API client and TanStack Query for server state. FastAPI routes handle HTTP contracts; ticket services own assignment and lifecycle rules. SQLAlchemy manages request-scoped sessions and a bounded connection pool. Alembic alone owns schema changes; the application never calls `create_all()` on startup.

## Repository layout

This checkout is the repository root; no extra nested `opsiq/` directory is needed.

```text
.
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── api/              # HTTP client and query configuration
│   │   ├── assets/
│   │   ├── components/{layout,ui}/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── routes/
│   │   ├── test/
│   │   ├── types/
│   │   └── utils/
│   ├── Dockerfile
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── analytics/
│   │   └── automation/
│   ├── alembic/versions/
│   ├── tests/
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── uv.lock
├── data/{generators,synthetic}/
├── sql/{analysis,views}/
├── powerbi/
├── docs/{requirements,architecture,process-maps,testing,case-study}/
├── scripts/                  # PowerShell setup and task runner
├── .github/workflows/ci.yml
├── .env.example
├── docker-compose.yml
├── Makefile
└── README.md
```

Reserved folders contain `.gitkeep` files rather than unused scaffolding.

## Prerequisites

For the full container workflow, install Git and Docker Desktop with its Linux engine running. On Windows, Docker Desktop requires its supported WSL2 or Hyper-V configuration. `docker info` must succeed before building.

For local frontend/backend development, also install **Node.js 24 LTS**, **Python 3.13**, and **uv**. Node 22.12+ also satisfies Vite's requirements. Python 3.12–3.14 is supported. Make is optional; every operation has a PowerShell/direct-command equivalent.

## Quick start with Docker (PowerShell)

Run from the repository root:

```powershell
# Creates .env only if it is missing, with a random local database password.
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
docker compose up --build
```

If you prefer to configure values manually, copy `.env.example` to `.env` and replace `POSTGRES_PASSWORD` before starting. Never commit `.env`.

Startup waits for PostgreSQL, applies migrations in the backend container, then starts the frontend after API readiness succeeds. Hot reload is enabled for both applications. Database data lives in the `opsiq_postgres_data` named volume and survives ordinary `docker compose down`.

| Service | URL |
| --- | --- |
| Workspace | http://localhost:5173/dashboard |
| API liveness | http://localhost:8000/api/v1/health |
| Database readiness | http://localhost:8000/api/v1/health/db |
| Interactive API documentation | http://localhost:8000/docs |
| OpenAPI schema | http://localhost:8000/openapi.json |

The backend root `/` intentionally returns a structured 404. Use the versioned health route or `/docs`.

Useful container commands:

```powershell
docker compose up --build -d --wait
docker compose ps
docker compose logs -f
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
docker compose exec backend alembic check
docker compose down
```

**Do not use `docker compose down -v` unless you intend to delete local database data.** These Dockerfiles and Compose settings are for development, not deployment to the public internet.

## Local development (PowerShell)

Use Docker for PostgreSQL and run the frontend/backend directly for faster iteration:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
docker compose up -d db --wait
npm --prefix frontend ci
Set-Location backend
uv sync --frozen --python 3.13
uv run --frozen alembic upgrade head
uv run --frozen uvicorn app.main:app --reload --no-access-log
```

In a second PowerShell terminal, from the repository root:

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1
```

No virtual-environment activation is required with `uv run`. Do not start local servers on the same ports while the corresponding Compose services are running. If PostgreSQL is unavailable, the shell and API liveness still work; database readiness correctly returns HTTP 503. This is a partial development mode, not a verified database installation.

For this initialized checkout, Python is also available under the ignored `.tools/python/` directory and the populated backend virtual environment can be used via `scripts/dev.ps1`. That generated runtime is not part of the repository.

## Environment configuration

| Variable | Purpose | Local value/default |
| --- | --- | --- |
| `POSTGRES_USER` | Database role | `opsiq` |
| `POSTGRES_PASSWORD` | Local database password | Generated by setup script |
| `POSTGRES_DB` | Database name | `opsiq` |
| `POSTGRES_HOST` | Database address | `localhost`; Compose overrides to `db` |
| `POSTGRES_PORT` | Host database port | `5432`; internal container port stays `5432` |
| `APP_ENV` | Runtime environment label | `development`, `test`, or `production` |
| `LOG_LEVEL` | Application JSON log level | `INFO` |
| `CORS_ORIGINS` | Allowed frontend origins, JSON array | localhost and 127.0.0.1 on port 5173 |
| `VITE_API_BASE_URL` | Public browser-facing API URL | `http://localhost:8000/api/v1` |
| `WATCH_POLLING` | Optional Docker Desktop file polling | `false` |
| `DB_POOL_SIZE` | Persistent pooled DB connections per API process | `5` |
| `DB_MAX_OVERFLOW` | Extra temporary connections per API process | `5` |
| `TEST_DATABASE_URL` | Explicit disposable database for integration tests | Unset; tests skip without it |

Vite reads the root `.env` through `envDir`; only `VITE_*` keys are exposed to browser code. Pydantic reads root `.env`, then optional `backend/.env`, with process environment taking precedence. Compose passes selected values explicitly. Do not place secrets in `VITE_*` values. Restart dev services after changing environment variables.

The browser needs a host address such as `localhost:8000`, not the Docker service name `backend`. Changing the PostgreSQL password in `.env` does not rotate credentials inside an existing database volume; update the database role separately rather than deleting data.

## Tests and quality

```powershell
# All checks, using installed local dependencies:
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check

# Individual checks:
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run format:check
npm --prefix frontend run typecheck
npm --prefix frontend run build
Set-Location backend
uv run --frozen pytest
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy
```

`scripts/dev.ps1` also accepts `up`, `down`, `logs`, `migrate`, `backend`, `frontend`, `test`, `lint`, and `typecheck`. Equivalent optional Make targets are available.

Unit tests do not need PostgreSQL. Integration tests require a migrated disposable PostgreSQL database and `TEST_DATABASE_URL`; see [testing strategy](docs/testing/test-strategy.md). CI provisions its own PostgreSQL service using disposable credentials. It checks migration/model parity, tests both migration directions, and runs both stacks' lint, type checks, and tests.

## Roadmap

1. **Foundation:** complete this setup and confirm the full Compose/migration path on a working Docker engine.
2. **Service and asset workflows:** document process rules, then implement small vertical slices with real persistence and tests.
3. **Data quality and reporting:** CSV validation, operational definitions, SQL views, dashboards, and exports.
4. **Automation and BI:** SLA rules, observable background execution, Power BI integration, and measured case-study results.
5. **Access and release readiness:** role-specific authorization, auditability improvements, backups, and deployment controls before shared use.

Ticket intake, assignment, approved status transitions, and authenticated history attribution are implemented. See [ticket lifecycle and acceptance criteria](docs/requirements/ticket-lifecycle.md), [ticket API contract](docs/api/tickets.md), and [authentication API](docs/api/authentication.md). Active-user choices read existing organization users; user administration and role-specific permissions remain planned. All provisioned active users currently share ticket capabilities. Use only synthetic records; this project is not production-ready.

## Documentation and verification

- [Project overview and stakeholders](docs/requirements/project-overview.md)
- [Feature roadmap](docs/requirements/feature-roadmap.md)
- [System architecture and data model](docs/architecture/system-architecture.md)
- [Authentication API and local account setup](docs/api/authentication.md)
- [Beginner authentication walkthrough](docs/learning/authentication-walkthrough.md)
- [Technical decisions](docs/architecture/technical-decisions.md)
- [Test strategy](docs/testing/test-strategy.md)
- [Executed verification and remaining environment limits](docs/testing/verification.md)

GitHub Actions runs on every push and pull request. Its workflow checks the frontend and backend, exercises PostgreSQL integration tests and migration round trips, and builds the production frontend. See [workflow runs](https://github.com/RyanStan59/OpsIQ/actions/workflows/ci.yml) and the [verification record](docs/testing/verification.md) for current results and environment limits. A production deployment is not configured; use synthetic data only.
