# Asset backend: Blocks 5–9

Work in small steps. Start with the [API examples](../api/assets.md); they show the data crossing the browser/server boundary. The owner approved the smaller field set, deferring version until editing, and permanent tags on December 9, 2026. Later lifecycle decisions remain open.

## Block 5 — agree on the messages

The first API has three operations: create, list, detail. A create request supplies six possible input fields. The response adds identity, initial state, timestamp, and minimal department/location names. The API page includes actual JSON shapes, validation rules, paging, search, and safe errors. No separate framework, generic CRUD builder, or new dependency is needed.

Read one request and response side by side. Identify which fields the person enters and which the server owns. A UUID is a reference to an existing row, not an instruction to create a department.

## Block 6 — put each rule in the right place

| Rule | Pydantic / HTTP | Service | PostgreSQL |
| --- | --- | --- | --- |
| Tag | Trim/uppercase, validate ASCII format and length | Map duplicate constraint failure to safe 409 | Required, canonical-format CHECK, UNIQUE |
| Name | Trim, length 1–160 | No extra workflow rule | Required varchar(160), nonblank CHECK |
| Category | Seven allowed values | No inferred category | Required varchar(20), membership CHECK |
| Department | Required UUID | Confirm existing row for helpful error | Required indexed FK, `ON DELETE RESTRICT` |
| Location | Optional UUID/null | Confirm supplied row exists | Nullable indexed FK, `ON DELETE RESTRICT` |
| Serial | Optional/null; trim; supplied text 1–100 | Duplicate serial allowed | Nullable varchar(100), nonblank CHECK when supplied |
| State | Not accepted in create body | No state-changing operation | Default and CHECK for `in_stock` only in this slice |
| Identity/time | Not accepted in body | Return generated fields | Existing UUID/UTC mixin defaults |
| Pagination/search | Bounded query parameters | Parameterized literal matching; identical count filters | Fixed creation-time/UUID ordering index |
| Sign-in/CSRF | Existing dependency on every asset route | No client-supplied actor | Existing session tables; no new auth model |

A pre-check cannot guarantee uniqueness: two requests can both see that a tag is free. PostgreSQL's UNIQUE constraint decides the winner. The service rolls back the losing insert and returns a useful conflict. Likewise a reference can disappear after an existence check; the FK still prevents a dangling asset.

One asset save is one transaction. Validate and build the response before commit so avoidable serialization failures do not happen after a successful save. Unexpected database errors use the existing safe 503 path. No database trigger is needed for tag immutability while there are no asset update endpoints; future editing must explicitly forbid changing it. This is not a claim that database administrators cannot modify rows.

State currently permits only `in_stock`. A later lifecycle migration expands this CHECK when state-changing behavior is approved and tested. Do not add future statuses or unused custody/retirement/version columns now.

## Blocks 7–9 — code reading order

1. [schemas/assets.py](../../backend/app/schemas/assets.py): accepted inputs and returned shapes. Compare with the API examples.
2. [models/asset.py](../../backend/app/models/asset.py) and [0005_asset_inventory.py](../../backend/alembic/versions/0005_asset_inventory.py): columns, reference links, and constraints. The model describes storage; the migration changes it.
3. [services/assets.py](../../backend/app/services/assets.py): create transaction, bounded list/search, missing-detail handling. Keep domain rules here, not in React.
4. [api/v1/assets.py](../../backend/app/api/v1/assets.py): connect HTTP routes to the service and existing authentication/error handling.
5. [API tests](../../backend/tests/test_assets_api.py), [PostgreSQL tests](../../backend/tests/test_assets_database.py), and [migration test](../../backend/tests/test_asset_migration.py): first input/error contracts, then actual persistence, constraints, and preservation.

Look for `flush` versus `commit`: flush sends the INSERT and obtains generated values inside the transaction; commit makes it durable. A fresh read after commit proves persistence independently of an in-memory Python object.

The frontend remains the existing placeholder. Read-only organization selectors, form work, and user-facing detail navigation come later. This is one backend review batch, not the whole asset feature.

## Review questions

- Why does the database still need UNIQUE after API validation?
- Why can two assets have the same serial but not the same tag?
- Why is `department_id` required even when the signed-in user already has a department?
- Why do search results and their count need the same filters?
- Which tests use mock objects, and which actually use PostgreSQL?

Check the execution record before treating a planned check as passed. No migration may run against an existing application database as part of verification; use a fresh owned PostgreSQL test database.

## Work completed and checks

| Block | Small change | Check |
| --- | --- | --- |
| 5 | Three API examples, six inputs, minimal responses | JSON examples validated against the actual Pydantic schemas |
| 6 | Integrity table above; no speculative lifecycle columns | Compared schema/model/migration rules; API and direct-DB invalid inputs tested |
| 7 | One `assets` table, migration `0005` after inspected head `0004` | PostgreSQL upgrade/model parity; asset-only downgrade/reapply preserves organization, auth, and ticket rows |
| 8 | Authenticated create route and service-owned transaction | Normalization, duplicate tags, invalid references, safe failure, CSRF, simultaneous duplicate creates |
| 9 | Detail plus bounded list/tag-name search | Missing detail, empty page, tied ordering, counts, literal wildcard characters, fresh-connection persistence |

Full project checks passed: 175 backend tests and 37 frontend tests, plus lint, formatting, type checks, and production frontend build. Local integration used PostgreSQL 17.6; PostgreSQL 18 CI was not run in this task. See [exact verification details](../testing/verification.md#asset-backend-blocks-5-9-december-9-2026).

One test improved during review: a department linked to the synthetic operator could fail deletion because of the user FK instead of the asset FK. The revised test uses an asset-only department and asserts the actual constraint name. This is why a passing assertion alone is not enough; check what it proves.

Next review boundary is the frontend (Blocks 10–15). Before finishing its form, settle lookup/fixture delivery; before adding edits, introduce version checks. Assignment and retirement decisions remain later work. This walkthrough records implementation and verification evidence; review and publication happen separately.
