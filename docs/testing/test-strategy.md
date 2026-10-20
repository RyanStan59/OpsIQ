# Testing strategy

## Layers

- **Frontend components:** Vitest + React Testing Library verify accessible loading/error/empty states, health indicator behavior, and ticket listing/creation/retry. Mock fetch only at the HTTP boundary.
- **API units:** FastAPI TestClient verifies liveness, readiness response contracts, ticket creation/listing, request validation, safe database failures, CORS, unknown routes, and OpenAPI scope. DB calls are overridden explicitly; PostgreSQL is not required.
- **Database integration:** Run against migrated PostgreSQL, never SQLite. Verify schema revision, connectivity, UUID/timestamp defaults, email uniqueness, foreign keys, and ticket identity/default/check constraints. Each test uses a transaction with savepoints and rolls back its records.
- **Static checks:** TypeScript and mypy check types; ESLint and Ruff check code; Prettier and Ruff check formatting; Vite builds the production bundle.
- **Browser smoke:** Confirm every placeholder route, theme persistence, sidebar collapse, mobile navigation, keyboard focus, and a real API-connected indicator. Confirm production output omits the development indicator.

## Disposable PostgreSQL integration database

With Compose PostgreSQL running, create a separate test database once:

```powershell
# Default .env user is opsiq. Adjust if you changed POSTGRES_USER.
docker compose exec db createdb -U opsiq opsiq_test
Set-Location backend
$env:POSTGRES_DB = 'opsiq_test'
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
```

The URL assignment remains in process memory; never paste it into logs or commit it. Avoid pointing integration tests at a production or shared database. The tests roll back rows, but migrations and schema inspection require a controlled environment.

Without `TEST_DATABASE_URL`, integration tests report **skipped**, not passed. CI sets this variable and supplies a disposable PostgreSQL service so those tests run there. The CI migration downgrade is safe only because CI owns that disposable database.

## Manual acceptance checklist

1. `docker compose up --build` completes; `docker compose ps` reports healthy services.
2. `alembic current` reports `0001`; `alembic check` finds no pending operations.
3. `/api/v1/health` and `/api/v1/health/db` return 200.
4. Dashboard renders without invented KPI values and shows `API connected` in development.
5. Create a synthetic ticket, confirm it appears in the recent list, and verify invalid input is rejected.
6. Remaining planned navigation destinations explain that their feature is planned.
7. Stop only the backend: the indicator eventually shows `API unreachable`; retry recovers after restart.
8. Switch theme, reload, collapse sidebar, and test mobile dialog/Escape behavior.
9. Validate a production build; the development status indicator is absent.

See [verification record](verification.md) for what was actually executed on the initialization host.
