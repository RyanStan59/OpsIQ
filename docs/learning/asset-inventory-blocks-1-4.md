# Asset inventory: foundations for Blocks 1–4

Prepared December 9, 2026 against the current checkout. Follow the [small-step plan](../requirements/two-week-build-plan.md), one block at a time. This is a reading and review guide, not an implemented asset feature. Blocks 1–2 are inspected; Blocks 3–4 contain proposals awaiting your choices. No application code or migrations changed.

**Later follow-up that day:** The owner confirmed the smaller slice, deferred version, and permanent tags, then authorized continuing. [Blocks 5–9](asset-inventory-blocks-5-9.md) now implement the small backend. The descriptions below preserve the pre-implementation reading exercise; current decisions and scope are in the requirements worksheet and API contract.

## Block 1 — follow one ticket being created

**Goal:** understand where a form becomes a saved database row. Start with an already signed-in browser and the ticket creation form. Read only the named functions below first; assignment/history can wait.

```mermaid
sequenceDiagram
    participant Page as React TicketsPage
    participant Client as API client
    participant Route as FastAPI ticket route
    participant Service as Ticket service
    participant DB as PostgreSQL
    Page->>Client: apiPost('tickets', form values)
    Note over Client,Route: Cookie + CSRF header; server validates session and input
    Client->>Route: POST /api/v1/tickets
    Route->>Service: create_ticket(db, ticket_data)
    Service->>DB: INSERT and commit
    DB-->>Service: Saved row with generated fields
    Service-->>Route: Ticket model
    Route-->>Client: 201 TicketRead JSON
    Client-->>Page: Successful mutation
    Page->>Client: Refetch ticket list after invalidation
    Client->>Route: GET /api/v1/tickets?limit=50
    Route->>Service: list_tickets(db, limit, offset)
    Service->>DB: SELECT page and count
    DB-->>Page: Persisted results, returned through API
```

### Read these files in order

| Stop | File and symbol | What to look for |
| --- | --- | --- |
| 1 | [tickets.tsx](../../frontend/src/pages/tickets.tsx): `TicketForm.handleSubmit`, then `TicketsPage` | `FormData` collects inputs. `createMutation.mutate(ticket)` starts the save. `useMutation` tracks pending/error/success; it is not database storage. |
| 2 | [client.ts](../../frontend/src/api/client.ts): `apiPost`, `apiWrite` | Turns the object into JSON with `JSON.stringify`, sends cookies and `X-CSRF-Token`, throws `ApiError` for failed responses. The frontend type describes the expected response; it does not validate JSON at runtime. |
| 3 | [router.py](../../backend/app/api/v1/router.py), then [tickets.py](../../backend/app/api/v1/tickets.py): `post_ticket` | `/api/v1` plus `/tickets` makes the URL. The route translates HTTP into a service call and returns a `TicketRead` with HTTP 201. |
| 4 | [auth_dependencies.py](../../backend/app/api/auth_dependencies.py): `current_user` | Every ticket route requires a valid session and active user. Writes also check origin and CSRF. Hiding a page in React cannot replace this server check. |
| 5 | [tickets.py schemas](../../backend/app/schemas/tickets.py): `TicketCreate`, `EmailAddress`, `TicketRead` | Pydantic validates body shape, lengths, allowed categories, and email; rejects extra fields; trims text and lowercases email. `TicketRead` defines the response. |
| 6 | [tickets.py service](../../backend/app/services/tickets.py): `create_ticket` | `model_dump()` produces validated values. `Ticket(**values)` constructs the ORM object. `add` stages it, `commit` persists it, `refresh` reads generated values back. |
| 7 | [ticket.py](../../backend/app/models/ticket.py): `Ticket`; [base.py](../../backend/app/db/base.py): `IdentityTimestampMixin` | SQLAlchemy maps Python attributes to columns. PostgreSQL generates the ticket number; the mixin supplies UUID/time conventions. Database checks also restrict categories, priorities, and states. |
| 8 | Back to `TicketsPage.createMutation.onSuccess` | `invalidateQueries(['tickets'])` marks cached list data stale and refetches the active list. The UI renders what the server returns, then closes the form. |

The database session comes from [get_db](../../backend/app/db/session.py). It lasts for a request and closes afterward; successful writes commit explicitly. A SQLAlchemy model describes a table, while an Alembic migration creates or changes the real table. Read [0002_ticket_management.py](../../backend/alembic/versions/0002_ticket_management.py) to see that distinction; do not edit an applied migration.

### Three different kinds of rules

- **Input validation:** “Is category a supported value?” lives in the Pydantic schema. Browser `required` fields help people, but callers can bypass a browser form.
- **Business rules:** “May a closed ticket change assignee?” lives in `assign_ticket` in the service. Ticket creation itself is intentionally small; don't invent extra service logic for the diagram.
- **Persistence/integrity:** “Does this referenced user exist?” belongs in a PostgreSQL foreign key too. Only real database tests prove that constraint works.

For failures, inspect [errors.py](../../backend/app/core/errors.py). Invalid input returns a safe 422 envelope. Database failures on ticket routes roll back uncommitted work and return 503. A lost response can occur after a successful commit; an error is not proof that nothing saved.

**Read the tests next:** [backend API tests](../../backend/tests/test_tickets_api.py) cover create/validation with a mocked database; [frontend tests](../../frontend/src/pages/tickets.test.tsx) cover submission and refreshed list with mocked fetch. Their names do not prove real PostgreSQL persistence. [Database tests](../../backend/tests/test_database.py) exercise actual constraints when a disposable PostgreSQL database is configured.

**Pause checkpoint:** Explain why both `TicketCreate` and `Ticket` exist, which line persists a ticket, and why the list refreshes after saving. If any answer is unclear, stay in this block.

## Block 2 — understand the asset placeholder

**Goal:** find what already exists before building anything new.

| Existing piece | How it will help assets |
| --- | --- |
| [navigation.ts](../../frontend/src/routes/navigation.ts): `/assets` entry | Already supplies the sidebar label, icon, description, and path. No second navigation entry needed. |
| [app-routes.tsx](../../frontend/src/routes/app-routes.tsx): mapped placeholder routes | `/assets` currently becomes `PlaceholderPage` through the navigation loop, inside `ProtectedRoute` and `AppLayout`. When adding an explicit asset route later, exclude `/assets` from that loop as tickets already are. |
| [placeholder.tsx](../../frontend/src/pages/placeholder.tsx) | Shows “Planned module”; no asset fetch, form, or storage. There is no asset page/model/API yet. |
| [states.tsx](../../frontend/src/components/ui/states.tsx) | Reuse `LoadingState`, `ErrorState` with retry, and `EmptyState`. Empty data is different from a failed request. |
| `TicketsPage` and [TicketEditor](../../frontend/src/components/tickets/ticket-editor.tsx) | Examples of query keys, mutation states, labeled controls, refreshing data, and detail loading. Copy the small pattern needed, not the entire ticket editor. Ticket details currently use an inline editor; an asset detail URL still needs route work. |
| [api.ts](../../frontend/src/types/api.ts) and shared API client | Follow typed request/response conventions, cookie handling, and safe errors. Asset types do not exist yet. |
| [organization.py](../../backend/app/models/organization.py) | `Department`, `Location`, and `User` already exist. A table is not a lookup endpoint. The existing ticket assignee endpoint only searches active users. |

Keep the current shell, theme, spacing, buttons, and form styles. Use asset-specific query keys so a save refreshes asset data rather than ticket data. Later asset endpoints must explicitly use `current_user`; the frontend guard does not automatically protect new backend routes. The current `no-store` middleware also lists auth/ticket paths explicitly, so assets need inclusion when their API is added.

**Pause checkpoint:** Find the three files responsible for the asset menu, route, and placeholder content. Explain why departments need a lookup API even though their database table already exists.

## Block 3 — propose one small workflow

**Workflow approved in principle; remaining data choices stay in Block 4.** As a signed-in demo operator, I add synthetic laptop `DEMO-LT-001`, find it by tag or name, and open its persisted details after a browser refresh. OpsIQ runs in Docker on the user's always-on NAS, so the laptop can reach the demo while away from home. Access stays private to the user's devices; do not publish a public HTTPS site.

1. Open Assets and choose Add asset.
2. Enter tag, name, category, and an existing synthetic owning department. Optionally choose an existing location or enter a synthetic serial number.
3. Save once. The server validates and persists the record in stock, with no user custodian.
4. Open the returned asset detail. Return to the list, search by tag/name, and open it again.
5. Reload the detail URL. The API returns the same saved asset.
6. Restart the application containers and confirm the asset still exists. The laptop may be off; the NAS hosts the running app and database.

| First form field | Proposal | Reason |
| --- | --- | --- |
| `asset_tag` | Required, trim/uppercase, 1–50 characters, existing draft pattern, unique and immutable | Stable human-readable identifier; `demo-lt-001` and `DEMO-LT-001` must collide. |
| `name` | Required, trimmed 1–160 characters | Useful label, such as “Synthetic training laptop.” |
| `category` | Required, seven existing draft categories; use `laptop` in the learning story | Small fixed dropdown, no category administration. |
| `department_id` | Required selection of a real synthetic reference row | Identifies organizational accountability. |
| `location_id` | Optional selection; omitted/null means unknown | No guessed location or free-text UUID entry. |
| `serial_number` | Optional synthetic text, trimmed 1–100 characters; duplicates allowed | Descriptive information, not inventory identity. |

Server-managed identity, creation time, and initial `in_stock` state are not form inputs. The user does not pick a custodian in this workflow. Optional blank text should become null before submission; the API still rejects a supplied blank string. Manufacturer/model/notes and editing remain later proposals. The requirements review section records this smaller scope alongside the broader draft.

**Proposed done checks:** saved data survives browser reload and application-container restart; normalized duplicate tag gives a recoverable conflict; invalid fields/references do not save; empty list, no search matches, loading, and failure look different; detail has a direct URL and missing-record state; anonymous API calls are rejected; only the owner's privately connected laptop can reach the NAS demo from away. Search is only literal tag/name matching, with bounded pagination. No advanced filters, reports, or lifecycle controls.

**Dependencies to understand:** the form cannot work without departments. Prepare synthetic reference data and department/location lookups before declaring the workflow complete. Block 14 connects selectors; an earlier form can remain an unfinished learning step, but must not ship with fake choices or hand-entered UUIDs. The owner has a UGREEN DXP4800 Pro and wants Docker. UGREEN lists DXP models as Docker-capable AMD64 systems ([Docker guide](https://ai.ugreen.com/blogs/knowledge/docker-docker-compose-ugreen-nas)); confirm the installed UGOS version and Docker app. The current Compose file is for local development (hot reload, source mounts, localhost-only ports); NAS hosting needs a separate, reviewed runtime setup and private remote-access path. Keep the database on persistent storage and use synthetic data only.

**Pause checkpoint:** Describe the difference between an owning department and a user custodian. Decide whether these six inputs are enough for the first useful record.

## Block 4 — review choices before implementation

The [requirements decision worksheet](../requirements/asset-inventory.md#first-four-blocks-review-worksheet) maps D1–D8 to a recommended first slice and later decisions. You approved NAS-hosted Docker and private-only laptop access for the demo; exact NAS/runtime details remain open. Other listed product choices remain pending. Preparing this guide does not count as approval of those choices.

Review D1/D2 (what to record), D3 (what department means), D5 (create/read/list scope), and D6 (where selector choices come from) first. D4's full lifecycle and D5's versioned updates can wait until Blocks 16–19; agree only on stock/unassigned creation now. D7 keeps history deferred. D8 now targets synthetic NAS hosting with private-only access; public access and real data remain out of scope.

Record an explicit answer or change beside each decision before building dependent behavior. Block 4's “no unresolved choice” checkpoint is **not complete** until those answers exist. You can approve the first-slice choices without approving the full lifecycle.

**Pause checkpoint:** Explain what this first slice deliberately leaves for later, then review the proposed defaults. No need to learn every assignment or concurrency rule before understanding create/read/list.

## Learning notes and review routine

| Block | Work prepared | Check performed | Still yours to review |
| --- | --- | --- | --- |
| 1 | End-to-end ticket map and reading order | Compared named functions with current source and test boundaries | Explain validation, business rules, commit, and refetch |
| 2 | Placeholder/reuse map | Confirmed actual route loop, navigation entry, shared states, organization models | Locate each piece yourself |
| 3 | Minimal story, six inputs, done checks | Compared with draft; explicitly called out narrower scope and lookup dependency | Accept or adjust workflow/fields |
| 4 | D1–D8 worksheet and current auth baseline | Separated first-slice gates from later lifecycle decisions | Record owner choices; no approval inferred |

No application tests were needed for these documentation changes; no new runtime behavior is claimed. Documentation links and whitespace are checked separately. The draft contained stale authentication/client assumptions; those are corrected in the requirements review. The working plan already had local edits when this work began; they are preserved.

Before a future PR, review each small diff locally: explain what changed, which layer owns it, what can fail, and which test checks that failure. During PR review, repeat the same trace against the full diff and test evidence. Unclear code is a reason to ask for explanation or simplify it before merging, even when tests pass. No PR, commit, or push is part of these four blocks.
