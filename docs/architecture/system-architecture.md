# System architecture

## Implemented boundaries

OpsIQ is a monorepo containing a browser SPA, one modular API process, and PostgreSQL. It is deliberately a modular monolith: deployment and transaction boundaries stay understandable while domain code gains structure over time.

```mermaid
flowchart TB
    subgraph Browser
        Routes[React Router / application shell]
        Query[TanStack Query]
        Client[Typed fetch client]
        Routes --> Query --> Client
    end
    subgraph API
        Router[FastAPI /api/v1 health + ticket routes]
        Config[Validated environment configuration]
        Errors[Central error handling + JSON logs]
        Session[SQLAlchemy session per request]
        Router --> Session
        Config --> Session
        Router --- Errors
    end
    Client -->|JSON + explicit local CORS| Router
    Session -->|Psycopg 3 / bounded pool| DB[(PostgreSQL)]
    Alembic[Versioned migrations] --> DB
    TicketService[Ticket intake/list service] --> Session
    Analytics[Planned curated SQL / analytics] -.-> DB
    BI[Planned Power BI] -.-> Analytics
```

## Frontend

`routes/navigation.ts` defines the eight navigation destinations. `AppLayout` owns the responsive shell, desktop sidebar, breadcrumb, and theme toggle. Mobile navigation uses a modal HTML dialog for focus containment and Escape support. Shared empty/loading/error components define consistent UI states.

`api/client.ts` centralizes the API base URL, bounded request timeout, cancellation, and HTTP failure handling. Queries own remote state; ordinary React state owns presentation choices. `SystemStatus` calls the liveness endpoint every 30 seconds in development. A production build removes the dashboard's status widget. Recharts is reserved for future truthful data visualizations.

## Backend

`create_app()` supports independent test instances. Startup creates an engine and a session factory without eagerly opening a database connection; shutdown disposes the pool. Each DB-dependent request gets a session that closes afterward. Future services must explicitly commit successful writes; exceptions or uncommitted changes roll back when sessions close.

The engine uses `pool_pre_ping`, a 5-connection pool, up to 5 overflow connections, a 5-second pool wait, a 3-second connection timeout, and a 5-second statement timeout. Sessions set the PostgreSQL timezone to UTC. Pool limits apply per process.

Routes contain HTTP concerns and validate request/response contracts. The ticket service owns intake, reads, assignment, lifecycle validation, atomic history writes, and explicit transaction commits. `analytics/` will own analytical calculations; `automation/` will own rule execution. No scheduler or job runner has been selected.

## Health and errors

| Endpoint | Meaning | Response |
| --- | --- | --- |
| `GET /api/v1/health` | API liveness, independent of DB | 200: `status`, `service`, `version` |
| `GET /api/v1/health/db` | Read-only `SELECT 1` connectivity check | 200: connected; 503: safe error envelope |

Database readiness does not validate migration state. Compose runs `alembic upgrade head` before serving requests; CI also runs `alembic check`.

Errors use `{ "error": { "code", "message", "request_id" } }`. Responses carry a generated `X-Request-ID`; application request logs contain method, path, status, duration, and the same identifier. Logs avoid query strings, submitted values, and raw connection exceptions. Unexpected failures log the exception class; detailed diagnostics should be added in a controlled development environment when needed.

OpenAPI is generated at `/openapi.json`; Swagger UI is at `/docs`. Unknown routes use the structured 404 response. CORS permits configured local origins and GET/POST/PATCH requests for health checks and ticket workflows.

## Organization model

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    DEPARTMENTS ||--o{ USERS : contains
    ROLES {
        uuid id PK
        varchar name UK
        timestamptz created_at
    }
    DEPARTMENTS {
        uuid id PK
        varchar name UK
        timestamptz created_at
    }
    LOCATIONS {
        uuid id PK
        varchar name UK
        text address
        timestamptz created_at
    }
    USERS {
        uuid id PK
        varchar full_name
        varchar email UK
        uuid role_id FK
        uuid department_id FK
        boolean active
        timestamptz created_at
    }
```

All primary keys are UUIDs, generated in Python for ORM writes or by PostgreSQL `gen_random_uuid()` for direct SQL. Creation timestamps use database `now()` and `TIMESTAMP WITH TIME ZONE`; presentation timezone conversion belongs at the edge. Users require a role and department, indexed foreign keys, and deletion restrictions. Email uniqueness uses a functional unique index on `lower(email)`. Role, department, and location names are unique and case-sensitive in this initial model. Location addresses are optional; the user-location relationship is deliberately deferred.

There are no password or authentication fields. Roles represent organization reference data, not an implemented authorization system. User records, including emails, will require input validation and access controls when CRUD is introduced.

## Ticket intake, assignment, and lifecycle

`tickets` stores a generated integer ticket number, requester name and email, summary, description, category, priority, status, creation timestamp, and nullable indexed `assignee_id` referencing `users.id` with restricted deletion. PostgreSQL generates UUID identity and ticket number. Database checks constrain category, priority, and status values. The API starts each ticket as `open` and unassigned. Requester information in examples and local use must be synthetic until access controls and retention requirements are defined.

The ticket service owns active-user assignment validation and the approved transition map. PATCH operations lock the ticket row and refresh it before validation, serializing competing writers. Assignment additionally locks the selected user against deactivation/deletion until commit. Read schemas expose only user UUID, full name, and active flag. `allowed_statuses` comes from the backend transition map so the frontend does not duplicate business rules.

Migration `0003` adds `ticket_history`: event UUID, UTC creation timestamp, identity sequence, ticket FK, change type, previous/new values, and nullable actor FK. Assignment values are UUID-string snapshots; status values are checked enum strings. The ticket change and event insert share one transaction. Same-assignment requests produce no event; invalid transitions and failed transactions produce none. A PostgreSQL trigger blocks history updates/deletes/truncation; a restrictive ticket FK prevents implicit history loss.

History actors are always null, enforced by a check constraint. There is no authentication or invented system actor. This history is not an authenticated audit trail. A future authentication slice must explicitly migrate the actor contract. See [lifecycle requirements](../requirements/ticket-lifecycle.md) and [API contract](../api/tickets.md).

## Development topology

Compose uses project-scoped names (`opsiq-db-1`, `opsiq-backend-1`, `opsiq-frontend-1`) rather than fixed global container names. Host ports bind to loopback. PostgreSQL 18 persists under `/var/lib/postgresql` with its versioned data directory. Frontend dependencies use a Linux-specific named volume separate from host `node_modules`. The API virtual environment lives in `/opt/venv`, outside its source bind mount.

Development startup applies migrations automatically. A production release should run migrations as a separate controlled step, serve compiled frontend assets, disable reload, configure TLS, enforce authentication/authorization, and provide backup and recovery procedures. Those deployment mechanisms are not implemented here.
