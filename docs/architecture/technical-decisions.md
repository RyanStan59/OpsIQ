# Technical decisions

Status: accepted for the foundation. Revisit these choices when requirements provide evidence for a change.

| Decision | Reason | Tradeoff / revisit trigger |
| --- | --- | --- |
| One monorepo and modular API | Keeps contracts, migrations, UI, and documentation reviewable together | Separate deployment can come later; microservices would add unnecessary operations now |
| React + TypeScript + Vite | Clear client/server boundary, fast development, typed component contracts | SPA hosting needs history fallback; browser types do not validate network payloads automatically |
| React Router declarative routes | Direct, beginner-readable route definitions | Add route-level lazy loading as modules grow |
| Tailwind 4 Vite plugin + CSS tokens | Supported integration with shared colors, spacing, themes, and responsive styles | Semantic CSS classes keep the shell readable; avoid introducing a component framework without need |
| TanStack Query | Centralizes fetching, caching, request cancellation, and retry state | Avoid copying server data into unrelated global state |
| Recharts installed but unused | Respects the planned analytics stack without inventing numbers | Implement charts only after agreeing on data definitions |
| FastAPI + Pydantic 2 | Typed contracts, generated API docs, configuration validation | Keep business rules outside transport schemas |
| Synchronous SQLAlchemy 2 + Psycopg 3 | Straightforward session lifetimes and transactions; sync handlers run in the thread pool | Measure concurrency needs before adopting async DB code |
| PostgreSQL 18 | Supported PostgreSQL version with relational integrity and native UUID generation | Container volume layout differs from PostgreSQL 16/17; use the documented 18 mount |
| Alembic migrations | Reviewable schema evolution and model-drift checks | Never replace migrations with startup `create_all()` |
| UUID + timezone-aware creation timestamps | Stable external identifiers and unambiguous time conventions | UUID indexes are larger; timestamp business semantics still need explicit requirements |
| Case-insensitive unique email index | Prevents duplicate organization identities that differ only by capitalization | Full email validation and normalization belong to future create/update boundaries |
| Explicit commits in services | Makes write transactions deliberate and failure rollback predictable | Service methods must document transaction ownership |
| Two health endpoints | Separates process liveness from database dependency readiness | A green liveness badge does not guarantee migrated schema or business readiness |
| First-party authentication for ticket access | Protects business routes and attributes new ticket history | All active provisioned users currently share capabilities; role-specific authorization and production controls remain open |
| npm lockfile + uv universal lock | Repeatable local, container, and CI dependency resolution | Updates require intentional lockfile changes and verification |
| httpx2 for TestClient | Current Starlette deprecates its older `httpx` test-client fallback | Keep it a development-only dependency |
| Native modal dialog on mobile | Browser-provided focus containment and Escape behavior | Test responsive navigation and focus behavior in target browsers |
| PowerShell runner plus optional Makefile | Native Windows workflow without Unix-only requirements | Docker containers themselves use Linux tools internally |

## References checked during initialization

- [Vite runtime requirements](https://vite.dev/guide/)
- [Tailwind CSS with Vite](https://tailwindcss.com/docs/installation/using-vite)
- [FastAPI release notes](https://fastapi.tiangolo.com/release-notes/)
- [Starlette TestClient and httpx2](https://starlette.dev/testclient/)
- [PostgreSQL supported versions](https://www.postgresql.org/support/versioning/)

Package registries were consulted during installation; exact resolved versions are committed in lockfiles. These references explain the integration choices, not a claim that the host's Docker runtime has been verified.
