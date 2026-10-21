# Testing strategy

## Layers

- **Frontend components:** Vitest + React Testing Library verify accessible loading/error/empty states, health indicator behavior, ticket listing/creation/retry, assignment/unassignment, allowed status choices, closed tickets, stale conflicts including history refresh, successful cache refresh, failed post-save refresh, user-search retry without accidental submission, and assignment beyond the first user page. Mock fetch only at the HTTP boundary.
- **API units:** FastAPI TestClient verifies liveness, readiness, ticket contracts, missing-ticket errors, invalid/extra update fields (including actor), bounded pagination, safe database failures/rollback, PATCH CORS, unknown routes, and OpenAPI scope. DB calls are overridden explicitly; PostgreSQL is not required.
- **Database integration:** Run against migrated PostgreSQL, never SQLite. Verify schema revision, defaults, uniqueness, foreign keys, all 25 status pairs through HTTP, assignment/reassignment/unassignment/no-ops, invalid/inactive users, minimal user responses, history pagination/UTC/null actors, PostgreSQL append-only triggers, atomic rollback on history insert failure, competing assignment/status updates after a ticket row-lock wait, and assignment rejected after concurrent user deactivation. Most tests use savepoints and roll back records. Competing-writer tests need committed synthetic rows across connections; those remain until the disposable database is dropped.
- **Static checks:** TypeScript and mypy check types; ESLint and Ruff check code; Prettier and Ruff check formatting; Vite builds the production bundle.
- **Browser smoke:** Confirm every placeholder route, theme persistence, sidebar collapse, mobile navigation, keyboard focus, and a real API-connected indicator. Confirm production output omits the development indicator.

## Disposable PostgreSQL integration database

With Compose PostgreSQL running, create a separate test database once:

```powershell
# Default .env user is opsiq. Adjust if you changed POSTGRES_USER.
docker compose exec db createdb -U opsiq opsiq_test
Set-Location backend
$env:POSTGRES_DB = 'opsiq_test'
# Use IPv4 loopback on hosts where localhost resolves to an unavailable IPv6 listener.
$env:POSTGRES_HOST = '127.0.0.1'
uv run --frozen alembic upgrade head
# Builds the URL from settings without displaying the local password.
$env:TEST_DATABASE_URL = uv run --frozen python -c 'from app.core.config import Settings; print(Settings().database_url.render_as_string(hide_password=False))'
uv run --frozen alembic check
uv run --frozen pytest -m integration
# Only against this disposable test DB:
uv run --frozen alembic downgrade base
uv run --frozen alembic upgrade head
Remove-Item Env:TEST_DATABASE_URL
Remove-Item Env:POSTGRES_DB
Remove-Item Env:POSTGRES_HOST
```

The URL assignment remains in process memory; never paste it into logs or commit it. Never point integration tests at a production or shared database. Migration round trips remove assignment/history data; the concurrency test leaves committed synthetic rows. Drop only the disposable test database when finished. Non-PostgreSQL URLs explicitly fail rather than silently using SQLite.

For migration preservation, first upgrade a fresh disposable database to `0002`, insert a synthetic ticket, then upgrade to `0003`. Verify ticket UUID, number, fields, status, and timestamp are unchanged; `assignee_id` is null and no history was fabricated. Run `alembic check`, the integration suite, and downgrade/upgrade round trips only on that owned test database.

Without `TEST_DATABASE_URL`, integration tests report **skipped**, not passed. CI sets this variable and supplies a disposable PostgreSQL service so those tests run there. The CI migration downgrade is safe only because CI owns that disposable database.

## Manual acceptance checklist

1. `docker compose up --build` completes; `docker compose ps` reports healthy services.
2. `alembic current` reports `0003`; `alembic check` finds no pending operations.
3. `/api/v1/health` and `/api/v1/health/db` return 200.
4. Dashboard renders without invented KPI values and shows `API connected` in development.
5. Create a synthetic ticket, assign an existing active synthetic user, unassign it, resolve/reopen/close it, and inspect refreshed history. Confirm closed controls are absent, inactive users are excluded from choices, invalid transitions are rejected, and history is labeled unattributed.
6. Remaining planned navigation destinations explain that their feature is planned.
7. Stop only the backend: the indicator eventually shows `API unreachable`; retry recovers after restart.
8. Switch theme, reload, collapse sidebar, and test mobile dialog/Escape behavior.
9. Validate a production build; the development status indicator is absent.

See [verification record](verification.md) for what was actually executed on the initialization host.
