# Verification record

## Asset backend blocks 5-9 (December 9, 2026)

The owner authorized continuing from Block 5 in small checked steps and explicitly selected the smaller six-field slice, deferred version, and permanent tags. Implemented only create/list/detail with tag/name search. The frontend remains a placeholder. No assignment, editing, retirement, asset history, or organization lookup delivery is claimed.

| Check | Command / coverage | Result |
| --- | --- | --- |
| Focused API checks | `python -m pytest tests/test_assets_api.py tests/test_health.py tests/test_auth_api.py -q --tb=short` | Initial pass: 59 tests; one further failure-path case added and included in the full run |
| PostgreSQL migration/parity | `python -m alembic upgrade head`; `python -m alembic check` | Head `0005`, no pending model operations |
| Focused PostgreSQL checks | `python -m pytest tests/test_assets_database.py tests/test_asset_migration.py tests/test_auth_migrations.py -q --tb=short` | Initial pass: 24 tests; two reference-deletion cases added and included in the full run |
| Full project checks | `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check`, with isolated PostgreSQL settings and `TEST_DATABASE_URL` | Passed: Ruff lint/format (52 files), mypy (34 source files), all 175 backend tests with no skips, ESLint, Prettier, all 37 frontend tests, TypeScript build, Vite production build |
| Documentation | Parse API JSON examples against real schemas; local links; `git diff --check` | Passed |

Integration used a fresh, owned native **PostgreSQL 17.6** cluster at loopback `127.0.0.1:55441`, database `opsiq_asset_test`. The throwaway synthetic cluster used local trust authentication; it is not deployment configuration. Existing application databases were untouched. PostgreSQL 18 remains the configured CI/Compose version; neither a new CI run nor Compose startup is claimed here. No SQLite was used. The temporary test server was stopped after verification.

Tests cover real current-user/CSRF checks on assets, minimal reference responses, normalized duplicate rejection, two independent connections competing for one tag, fresh-connection reads, reference deletion after a cached read, actual asset FK deletion restrictions, invalid direct database writes, case-insensitive literal search, pagination/counts/order, and safe error envelopes. API unit tests use explicit mocks; they are not presented as persistence evidence.

The asset migration test owns a separate randomly named database, seeds organization/profile/credential/session/ticket/attributed-history rows at `0004`, upgrades to head, saves an asset, downgrades only to `0004`, then reapplies. It compares existing rows before/after and checks model parity. The existing authentication tests still prove full blank/legacy round trips and refusal to erase attributed history. Downgrading `0005` deletes asset rows and is tested only on disposable data; no rollback was performed on an application database.

Files prepared for review: new asset model, schema, service, router, migration, and three focused test modules. Small existing-code changes register the model/router, include assets in `no-store`, and extend OpenAPI/security/head expectations. README, requirements, API examples, and learning notes document the actual subset. The pre-existing local build-plan edits are preserved. No frontend code, dependency files, old migrations, or ticket behavior changed. At the time this verification was recorded, no commit, push, deployment, or PR had been made.

## Previous status (October 27, 2026)

- Before this documentation refresh, local `main` was clean and matched `origin/main` at commit `428d81710aec476b5a0fef27265f2081b44c0611`.
- GitHub Actions run [#2](https://github.com/RyanStan59/OpsIQ/actions/runs/39688734048), on that commit, completed successfully for both backend and frontend. Backend CI brought up PostgreSQL 18, passed Alembic upgrade/parity checks and the full pytest suite, then passed downgrade-to-base and upgrade-to-head. Frontend lint, formatting, typecheck, tests, and production build all passed.
- Local `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check` passed on October 27: backend lint/format/type checks passed; 35 backend tests passed and 43 PostgreSQL integration cases skipped because no disposable local test database was configured; all 18 frontend tests passed, along with lint, formatting, typecheck, and production build.
- Docker Compose could not connect to Docker Desktop's Linux engine on this machine, so local Compose startup is not verified. The successful CI PostgreSQL service and October 21 temporary-cluster verification cover database tests and migrations, but do not prove local Compose behavior.
- GitHub reports this repository as private. No public demo or production deployment is configured.

The dated entries below are historical. Earlier statements that no remote existed or CI had not run were true at the time and are superseded by this current status.

Executed on **October 14, 2026**, Windows PowerShell, in this repository. Results distinguish code checks from infrastructure that could not be exercised.

## Passed

| Check | Executed command or evidence | Result |
| --- | --- | --- |
| Frontend dependency installation | `npm install` with exact package versions; generated `package-lock.json` | Installed; npm reported 0 vulnerabilities |
| Backend dependency installation | `uv sync --python 3.13`; final frozen sync using uv 0.13.1 | Installed into `backend/.venv`; universal lockfile accepted |
| Windows command runner | `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check` | Exit 0 |
| Frontend lint / formatting | ESLint and Prettier through task runner | Passed |
| Frontend tests | `npm test` | 5 passed, 2 test files |
| Frontend typing / production build | `npm run build` (`tsc -b && vite build`) | Passed |
| Development-only indicator | Searched emitted production JavaScript for indicator text | Absent from production output |
| Backend lint / formatting | Ruff check and format check | Passed |
| Backend typing | mypy strict mode | Passed, 17 source files |
| API tests | Pytest with current Starlette/httpx2 TestClient | 6 passed; 3 PostgreSQL integration tests skipped |
| Compose syntax | `docker compose config --quiet` | Passed with local `.env` |
| CI configuration syntax | Parsed YAML and inspected job/trigger keys | Frontend/backend jobs and push/pull-request triggers present |
| Migration SQL generation | `alembic upgrade head --sql`; `alembic downgrade 0001:base --sql` | Both generated SQL successfully; no DB execution implied |
| Frontend HTTP | Request to port 5173 | HTTP 200 |
| API liveness HTTP | `GET /api/v1/health` | HTTP 200 with `opsiq-api`, version `0.1.0` |
| DB failure HTTP | `GET /api/v1/health/db` with no DB server | Correct HTTP 503; safe envelope and matching request ID |
| Browser integration | Real dashboard against the running API | `API connected` displayed |
| Browser failure recovery | Stopped the local API, reloaded dashboard, then restarted API | `API unreachable`, then automatic recovery to `API connected` |
| Navigation | Clicked all seven planned destinations plus dashboard | Correct titles and coming-later messages |
| Desktop interaction | Collapsed and expanded sidebar; switched themes and reloaded | Passed; saved theme restored |
| Mobile interaction | 390 × 844 viewport; opened menu, selected Imports, tested Escape | Responsive shell; navigation and dialog close passed |
| Environment-file protection | Re-ran setup and compared file hashes; `git check-ignore` | Existing `.env` preserved and ignored |

The optional system status widget uses API liveness only; its success is not evidence of database readiness.

## Environment blockers and checks not completed

**Docker Desktop's Linux engine is unavailable on this machine.** The CLI reports version 29.5.3 and Compose v5.1.4, but `docker info` and the escalated `docker compose build` attempt fail because the `dockerDesktopLinuxEngine` named pipe does not exist. Starting the desktop executable did not produce a running engine; `docker desktop start` reported a missing Docker Desktop registry key.

Consequently, no successful image build, complete Compose startup, healthy PostgreSQL container, applied migration, online `alembic check`, or PostgreSQL integration test is claimed. All three database integration tests are visibly skipped. Offline migration SQL generation is not a substitute for executing the migration.

GitHub Actions is defined but has not run on GitHub: there is no configured remote. No commit was created because Git author name/email are unset. Source files are present and reviewable in the existing repository.

The first backend test attempt stalled under Windows sandbox restrictions. The unchanged tests completed in under one second outside the sandbox. Local HTTP requests likewise needed loopback access outside that sandbox. No application workaround or weakened security setting was introduced. A deprecated test-client fallback warning was removed by using the current Starlette-supported `httpx2` development dependency.

## Resume full-stack verification

Repair or complete Docker Desktop setup and start its Linux engine. Confirm `docker info` works. Then, from the root:

```powershell
docker compose up --build -d --wait
docker compose ps
docker compose exec backend alembic current
docker compose exec backend alembic check
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-RestMethod http://localhost:8000/api/v1/health/db
```

Run the disposable-database integration instructions in [test-strategy.md](test-strategy.md), then attach a GitHub remote and run CI. A successful local runtime setup requires both health endpoints to return 200 and migration parity checks to pass.

Temporary local preview servers were used for smoke verification and stopped after testing. Restart using the documented local commands; container definitions remain available for the Docker follow-up.

## Ticket intake verification (October 19, 2026)

- `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check`: passed. Backend: 12 passed, 4 PostgreSQL integration tests skipped because no disposable database was available. Frontend: 8 passed; lint, formatting, type checks, and production build passed.
- Alembic generated both `upgrade head --sql` and `downgrade 0002:base --sql`; ticket table, identity, constraints, indexes, and downgrade SQL were present. SQL generation does not confirm execution against PostgreSQL.
- Local HTTP smoke check: frontend returned 200 and `/api/v1/health` returned 200. `/api/v1/health/db` and `GET /api/v1/tickets` returned safe 503 responses because PostgreSQL was unavailable.
- `docker compose build` could not connect to `dockerDesktopLinuxEngine`; the ticket migration and PostgreSQL integration tests remain unverified against a live database.
- Frontend and API development servers are running at `http://127.0.0.1:5173/tickets` and `http://127.0.0.1:8000` for this session.

## Ticket assignment and lifecycle verification (October 21, 2026)

The project owner explicitly approved the transition table, active-user assignment/unassignment rules (including closed-ticket restrictions), and null actor representation in this chat on October 21. Existing uncommitted implementation was inspected and completed; no commit or push was made. The separate asset requirements draft was not changed.

### Executed checks

| Check | Evidence | Result |
| --- | --- | --- |
| Full project check with database enabled | `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check`, with `TEST_DATABASE_URL` targeting the isolated test cluster | Passed, exit 0 |
| Backend tests | Full runner executes `pytest` | **78 passed, 0 skipped**: 35 non-integration tests and 43 PostgreSQL integration cases |
| Frontend tests | Full runner executes `npm run test` | **18 passed**, 4 files |
| Backend quality | Ruff lint/format and mypy via full runner | Passed; 23 application files type-checked |
| Frontend quality | ESLint, Prettier, TypeScript and Vite production build via full runner | Passed |
| Migration/model parity | `alembic upgrade head`, `alembic check` | Head `0003`; no pending model operations |
| Migration preservation | Fresh database upgraded to `0002`; inserted synthetic organization records and ticket, then upgraded to head | Original ticket fields/UUID/number/timestamp and organization records preserved; assignee null; no fabricated history |
| Slice rollback/reapply | Created synthetic assignment/history, then `alembic downgrade 0002` and `alembic upgrade head` in separate migration-test database | Intake preserved; assignment/history additions removed and recreated without backfill |
| Full migration round trip | `alembic downgrade base`, `alembic upgrade head`, `alembic check` on disposable migration-test database | Passed |
| Diff whitespace | `git diff --check` | Passed |

PostgreSQL coverage includes all 25 status pairs through HTTP, active/inactive/unknown assignees, unassignment/reassignment/no-op behavior, minimal assignee response fields, FK restrictions, null actor enforcement, append-only UPDATE/DELETE/TRUNCATE rejection, history pagination, and atomic rollback when history insertion fails. Independent connections verify assignment and status requests recheck a ticket after a concurrent close, and assignment rejects a user deactivated while waiting for its lock.

Frontend checks cover pending/error/success states, successful list/detail/history refresh, closed-ticket controls, inactive-user unassignment, rejected transitions with current history refresh, failed post-save reads, and active-user search/paging. Paging makes users beyond the first 50 results reachable even when names repeat. Retry and page controls do not submit assignment forms.

## Authentication implementation check (October 27, 2026)

- Backend Ruff lint/format and strict mypy: passed; 30 source files type-checked.
- Backend pytest: **54 passed, 64 PostgreSQL integration cases skipped** because `TEST_DATABASE_URL` was not configured. Auth API, database integration, and migration tests still need a disposable PostgreSQL run; CI is configured to provide PostgreSQL 18.
- Frontend ESLint and Prettier: passed. TypeScript typecheck passed after correcting one test matcher option.
- Frontend Vitest: **37 passed**, 5 files. Production build passed.
- `git diff --check`: passed. `make check` could not run because GNU Make is not installed in this Windows shell; equivalent available project checks were run directly.
- Docker/CI were not run as part of this local check. No browser end-to-end or production deployment claim is made.

### Environment and limits

- Tests used installed **PostgreSQL 17.6**, running in a newly initialized temporary cluster bound to `127.0.0.1:55439`. Only synthetic test databases `opsiq_ticket_test` and `opsiq_ticket_migration` were used; existing application databases were untouched. The local throwaway cluster used trust authentication; this is not application authentication or a deployment configuration.
- Sandbox file/loopback restrictions prevented cluster startup/connections. Approved elevated commands initialized the temporary cluster and ran database checks. No application security setting was weakened.
- An initial full run without database configuration passed 35 backend tests and skipped 41 integration cases; those skips were superseded by the final database-enabled run, after two concurrency cases were added. One intermediate full run stopped at formatting of the added test; formatting was corrected before the final passing run.
- Docker's Linux engine remained unavailable. The repository's **PostgreSQL 18 Compose/CI target**, container build/startup, and remote CI were not verified by this PostgreSQL 17 run. Historical Docker blockers above remain relevant; historical statements that no live PostgreSQL tests ran are superseded for this slice.
- No new interactive browser smoke test was performed. UI evidence is component testing plus production build; no end-to-end browser or production-readiness claim is made.
- Temporary PostgreSQL is stopped after verification. Integration tests need a running disposable PostgreSQL database and `TEST_DATABASE_URL` when rerun; no permanent test environment configuration was added.
