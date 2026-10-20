# Initialization verification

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
