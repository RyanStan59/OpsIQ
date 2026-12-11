# Asset inventory — proposed requirements

**Status: BROADER DRAFT / PARTIAL IMPLEMENTATION.** Originally prepared 2026-10-20. The detailed lifecycle/assignment/history scope below remains proposed. The smaller create/list/detail slice now follows the December 9 owner answers recorded in the review worksheet and the [current API contract](../api/assets.md). Do not treat the broader draft as fully approved or implemented.

**Review update — December 9, 2026:** Blocks 1–4 of the [small-step plan](two-week-build-plan.md) have a [code-reading guide](../learning/asset-inventory-blocks-1-4.md). The owner then authorized continuing from Block 5, confirmed the smaller slice/deferred version and permanent tags, and asked that uncertain decisions be reported. Blocks 5–9 add only the backend register; the frontend remains a placeholder. See the [backend walkthrough](../learning/asset-inventory-blocks-5-9.md) and [verification record](../testing/verification.md) for exact scope and evidence.

## Purpose and boundaries

Propose a small Phase 2 asset register: record individual physical technology assets, find them, identify accountable department and optional user custodian, track location and operational state, and retire records without deleting them.

Current evidence inspected:

- [Feature roadmap](feature-roadmap.md): asset inventory and organization reference data remain Phase 2 work.
- [Project overview](project-overview.md): synthetic company and records; eventual asset assignment history is an objective.
- [System architecture](../architecture/system-architecture.md) and [technical decisions](../architecture/technical-decisions.md): React/TypeScript, TanStack Query, FastAPI modular monolith, synchronous SQLAlchemy/Psycopg, PostgreSQL, Alembic, UUIDs, UTC timestamps, explicit service commits.
- `backend/app/models/organization.py`: users have required role and department links plus `active`; departments and locations have names; location address is optional. No user-location relationship exists.
- Existing ticket API/schema/service, shared errors, frontend client/routes, and [test strategy](../testing/test-strategy.md): versioned routes, bounded offset pagination, safe error envelopes, request-scoped sessions, reusable UI states, PostgreSQL integration tests.
- At inspection, no asset model or organization lookup endpoints existed; `/assets` was a placeholder. Organization roles are reference data, not authorization.
- No on-disk `AGENTS.md` was found in the checkout or inspected ancestor directories. Session-supplied instruction: Caveman Full.

The original October draft created only this document while ticket work proceeded independently. The first December review added documentation only; the subsequent authorized Blocks 5–9 implement the smaller backend slice. Historical inspection notes above describe the original baseline.

Proposed exclusions: SLA, analytics, automation, Power BI, dashboards/KPIs, purchasing, depreciation, warranty tracking, software licenses, consumable quantities, discovery agents, imports/exports, attachments, barcode scanning, ticket-asset links, organization administration, and authenticated audit trails. Assignment history is explicitly deferred for approval in D7; current-state inventory alone does not fulfill the overview's eventual history objective.

## Categories and data dictionary

One row represents one individually tagged physical item. Fixed categories initially; no category administration:

| API value | Included examples |
| --- | --- |
| `laptop` | Portable computer |
| `desktop` | Desktop or workstation |
| `monitor` | Separately tracked display |
| `mobile_device` | Phone or tablet |
| `network_device` | Router, switch, access point |
| `printer` | Printer or multifunction device |
| `other_hardware` | Individually tracked server, dock, or other hardware |

All examples and identifiers must be synthetic. Proposed `assets` dictionary:

| Field | API / PostgreSQL type | Required/default | Meaning and validation |
| --- | --- | --- | --- |
| `id` | UUID / UUID PK | Server generated | Stable identity; reuse existing Python/DB UUID defaults; read-only |
| `asset_tag` | string / varchar(50) | Required on create | Inventory identifier; trim, uppercase, then match `^[A-Z0-9][A-Z0-9_-]{0,49}$`; globally unique, including retired records; immutable |
| `name` | string / varchar(160) | Required | Human-readable label; trimmed length 1–160 |
| `category` | enum string / varchar(20) | Required | One category above; editable before retirement |
| `manufacturer` | string or null / varchar(100) | Null | Optional maker; trimmed length 1–100 if supplied |
| `model` | string or null / varchar(100) | Null | Optional model; trimmed length 1–100 if supplied |
| `serial_number` | string or null / varchar(100) | Null | Optional synthetic serial; trimmed length 1–100; preserve case; not unique in this slice |
| `status` | enum string / varchar(20) | Server sets `in_stock` | Lifecycle state below; never accepted in create or metadata patch |
| `assigned_user_id` | UUID or null / UUID FK | Server sets null | Optional current custodian, referencing `users.id`; not an authenticated actor |
| `department_id` | UUID / UUID FK | Required | Accountable owning department, referencing `departments.id`; independent of custodian's department |
| `location_id` | UUID or null / UUID FK | Null | Last recorded physical location, referencing `locations.id`; null means unknown/not recorded |
| `notes` | string or null / text | Null | Optional synthetic operational notes; trimmed length 1–2,000 |
| `retired_at` | RFC 3339 datetime or null / timestamptz | Server sets null | Set to server UTC time on retirement; read-only |
| `retirement_reason` | string or null / varchar(500) | Null until retirement | Required trimmed length 1–500 when retiring; no disposal/compliance attestation |
| `created_at` | RFC 3339 datetime / timestamptz | DB creation time | Existing identity/timestamp convention; read-only |
| `updated_at` | RFC 3339 datetime / timestamptz | Creation time initially | Server UTC time of successful mutation; asset-specific, not a shared mixin change |
| `version` | integer / integer | 1 initially | Positive concurrency token; increments once per successful mutation; read-only except request precondition |

Optional text accepts null or omission; reject blank strings after trimming rather than storing empty strings. Required fields reject null. Lengths count characters. Unknown body fields are forbidden, matching existing Pydantic conventions.

Proposed persistence constraints:

- Enforce tag uniqueness and canonical form in PostgreSQL as well as API validation. Asset tag remains reserved after retirement; serial number is descriptive, not identity.
- Use indexed organization FKs with `ON DELETE RESTRICT`; never cascade-delete assets when reference data changes. Do not add fields or relationships to existing organization models.
- Check category/status membership and positive version. Require `assigned_user_id IS NULL` unless status is `in_use`.
- Require both retirement fields when `retired`; require both null otherwise. State transition rules remain service logic; a row check cannot validate previous state.
- Use database checks for required nonblank text and documented text bounds where not already enforced by column type. User activity is a cross-table service check.
- Index status, category, organization FKs, and `(created_at, id)` for proposed filtering/order. Plain parameterized substring search is sufficient for portfolio data; no search service or speculative performance target.
- Future migration must follow the repository's then-current Alembic head after coordinating with ticket work. **No revision identifier or `down_revision` is reserved here.** No startup `create_all()` or edits to old applied migrations.

## Lifecycle and assignment rules

| State | Meaning | Custodian rule |
| --- | --- | --- |
| `in_stock` | Available inventory, not deployed | Must be null |
| `in_use` | Deployed to a person or shared departmental use | Optional active user when newly assigned; null means shared use |
| `in_repair` | Unavailable pending repair | Must be null |
| `retired` | Permanently removed from active inventory | Must be null; record retained and immutable |

Proposed permitted transitions:

| From | To | Preconditions and atomic effects |
| --- | --- | --- |
| Creation | `in_stock` | Valid owning department; optional valid location; no custodian |
| `in_stock` | `in_use` | Explicit deploy action for shared use, or assignment action supplying active user |
| `in_stock` | `in_repair` | Explicit status action; custodian remains null |
| `in_use` | `in_stock` | Explicit return action; clear custodian |
| `in_use` | `in_repair` | Explicit repair action; clear custodian |
| `in_repair` | `in_stock` | Explicit repair-complete action; remains unassigned |
| Any non-retired state | `retired` | Explicit confirmation plus reason; clear custodian; set retirement time/reason |

All other transitions are rejected, including `in_repair → in_use`, same-state status requests, and any transition out of `retired`. Repair completion returns to stock before deployment. Retirement is not evidence that equipment was physically destroyed or securely erased.

Assignment/ownership proposals:

1. One owning department per asset, at most one user custodian, at most one recorded location. A user may hold several assets. No ownership percentages or many-to-many assignments.
2. Owning department expresses organizational accountability; user assignment expresses custody. Cross-department custody is allowed. Never infer or overwrite asset department/location from a user's department.
3. Assign/reassign requires an existing active user. An already assigned user later becoming inactive remains visible and flagged; no automatic unassignment. Reassignment or explicit unassignment resolves that condition. Metadata edits may retain the existing inactive link, but assignment requests selecting an inactive user fail.
4. Assignment replaces the complete ownership tuple: `assigned_user_id`, `department_id`, `location_id`. All three keys are required in that request; null clears user/location. Department cannot be cleared.
5. Assigning a user to `in_stock` also moves it to `in_use`, atomically. Reassigning an `in_use` asset leaves state unchanged. Unassigning an `in_use` asset leaves it in shared use; use the status action to return it to stock.
6. A stock asset with null user remains in stock. While in repair, department/location may change only with null user; assigning a user fails. Retired assets reject all writes.
7. Status changes preserve department and last recorded location; return/repair/retirement do not infer a destination. Forms must make retained location visible; operators can update location through assignment before retirement.
8. Reference labels reflect current organization names, not historical snapshots. Authentication identifies the operator, but asset history and role-specific asset permissions remain unimplemented. Custody must never be used to infer who performed a change.

All mutation checks and effects form one service-owned transaction with explicit commit; failures roll back all fields. Require `expected_version` for every mutation of an existing asset. Atomically compare version and apply change, using a conditional write or locked row followed by version validation. A stale request returns 409 without changes. Two requests using the same version cannot both succeed.

Validate reference existence and new-assignee activity within the transaction; prevent a concurrent user deactivation from bypassing assignment validation through appropriate locking/recheck. Later deactivation is allowed to leave the visible inactive assignment described above.

## Core workflows

| Workflow | Proposed interaction and outcome |
| --- | --- |
| Add | Open form from `/assets`; enter tag, name, category, department, optional details/location. Valid save creates unassigned stock asset and opens persisted detail. Duplicate tag preserves form and shows conflict. No organization records created implicitly. |
| View | List shows tag, name, category, state, owning department, custodian or unassigned/shared-use label, and location or unknown. Detail shows dictionary fields and current version-backed actions; retired records stay readable. |
| Search/filter | Search tag/name/serial; combine category, state, department, user, location, and assigned/unassigned filters. Reset offset when filters change. Distinguish empty register from no matching results. |
| Assign/reassign | Select existing department, optional active user and location; show resulting state and complete replacement tuple. Save atomically, refresh list/detail, preserve input on failure. Null user is an explicit clear action. |
| Update details/status | Separate metadata edit from lifecycle actions. Offer only permitted next states, show custody-clearing effects, and submit current version. Backend independently enforces rules. |
| Retire | Show asset identity, retained department/location, and custody-clearing effect; require reason and explicit confirmation. On success, show immutable retired record. No delete or restore action. |

Use existing React Router shell, typed HTTP client, TanStack Query, and shared loading/error/empty components. Proposed detail route: `/assets/:assetId`. Forms need accessible labels, keyboard operation, visible focus, pending-submit protection, and recoverable errors. Invalidate affected asset list/detail queries only after confirmed success.

A 409 prompts reload/review before resubmission; never silently overwrite or automatically retry a write. A timeout may follow a committed write: refresh detail (or find the tag after create) before retrying. Idempotency keys are outside this slice.

Reference-data dependency: usable selectors require read-only organization lookups plus synthetic reference rows. An empty department lookup blocks creation with a clear explanation; lookup failure gets retry UI, not fake choices or free-text UUID entry. No organization CRUD is included. Resolve D6 before implementation.

## API contract outline

All routes below are proposed under `/api/v1`; JSON field names use snake_case. FastAPI routes own HTTP concerns, Pydantic schemas own shape validation, and asset services own business rules/transactions. Extend the current modular monolith; no new service process.

### Routes and request shapes

| Method/path | Body/query | Success |
| --- | --- | --- |
| `POST /assets` | `AssetCreate` | 201 `AssetRead` |
| `GET /assets` | Search/filter/pagination below | 200 `AssetPage` |
| `GET /assets/{asset_id}` | UUID path | 200 `AssetRead` |
| `PATCH /assets/{asset_id}` | `AssetPatch` | 200 updated `AssetRead` |
| `POST /assets/{asset_id}/assignment` | `AssetAssignment` | 200 updated `AssetRead` |
| `POST /assets/{asset_id}/status` | `AssetStatusChange` | 200 updated `AssetRead` |

No delete, restore, bulk mutation, or generic status bypass. Retirement uses the status route.

```typescript
type AssetCategory =
  | 'laptop' | 'desktop' | 'monitor' | 'mobile_device'
  | 'network_device' | 'printer' | 'other_hardware';
type AssetStatus = 'in_stock' | 'in_use' | 'in_repair' | 'retired';
type UUID = string; // Runtime UUID validation remains required.

interface AssetCreate {
  asset_tag: string;
  name: string;
  category: AssetCategory;
  department_id: UUID;
  location_id?: UUID | null;
  manufacturer?: string | null;
  model?: string | null;
  serial_number?: string | null;
  notes?: string | null;
}
interface AssetPatch {
  expected_version: number;
  name?: string;
  category?: AssetCategory;
  manufacturer?: string | null;
  model?: string | null;
  serial_number?: string | null;
  notes?: string | null;
}
interface AssetAssignment {
  expected_version: number;
  assigned_user_id: UUID | null;
  department_id: UUID;
  location_id: UUID | null;
}
interface AssetStatusChange {
  expected_version: number;
  status: AssetStatus;
  retirement_reason?: string; // Required only when target is retired.
}
interface AssetRead {
  id: UUID;
  asset_tag: string;
  name: string;
  category: AssetCategory;
  manufacturer: string | null;
  model: string | null;
  serial_number: string | null;
  notes: string | null;
  status: AssetStatus;
  assigned_user_id: UUID | null;
  department_id: UUID;
  location_id: UUID | null;
  assigned_user: { id: UUID; full_name: string; active: boolean } | null;
  department: { id: UUID; name: string };
  location: { id: UUID; name: string } | null;
  retired_at: string | null; // RFC 3339 UTC.
  retirement_reason: string | null;
  created_at: string; // RFC 3339 UTC.
  updated_at: string; // RFC 3339 UTC.
  version: number;
}
interface AssetPage {
  items: AssetRead[];
  total: number;
  limit: number;
  offset: number;
}
```

`AssetRead` is shared by detail, list, and write responses for this bounded slice. Reference summaries must agree with FK IDs and omit user email, role, and location address. Avoid a query per result row.

Metadata patch requires at least one editable field beyond `expected_version`. Omitted fields remain unchanged; explicit null clears only nullable fields. Status/assignment/tag/system fields cannot be patched. Version must be a strict positive integer, not a numeric string, fraction, or boolean. A valid metadata or assignment submission increments version even when submitted values equal stored values; same-state status submission remains a conflict.

`retirement_reason` is required for target `retired` and forbidden for all other targets. Reject malformed UUIDs, invalid enum values, unknown body fields, blanks, length violations, and malformed conditional bodies with 422. A valid but nonexistent asset UUID returns 404.

Synthetic creation example:

```json
{
  "asset_tag": "DEMO-LT-001",
  "name": "Synthetic training laptop",
  "category": "laptop",
  "department_id": "8bb86294-29cb-4452-a8f1-fc8db6050050",
  "location_id": null
}
```

Example department UUID is illustrative only; it must reference a seeded synthetic row before the request can succeed.

### Search and pagination

- `limit`: integer 1–100, default 50. `offset`: integer >= 0, default 0. Match existing ticket pagination envelope.
- `q`: optional trimmed string, max 100 characters; blank behaves as absent. Case-insensitive literal substring across `asset_tag`, `name`, `serial_number` with OR between those fields. Escape `%`, `_`, and escape characters; never interpolate SQL.
- Optional single-value filters: `category`, `status`, `department_id`, `assigned_user_id`, `location_id`, `assignment=assigned|unassigned`. All supplied filters combine with AND. `assignment=unassigned` plus `assigned_user_id` is contradictory and returns 422.
- `assigned` means non-null user, not merely `in_use`; shared assets count as unassigned. No separate unknown-location filter in this slice.
- No default status filter: retired records appear unless caller filters them out.
- Sort fixed at `created_at DESC, id DESC`; no arbitrary client sort expression. Count uses identical filters before pagination. Return matching `total` even beyond last page, with `items: []`.
- Valid UUID filters with no matching records return an empty page, not 404. Malformed filters/bounds return 422.
- Offset pagination has deterministic tie ordering but no snapshot guarantee across requests while records change; portfolio scope does not promise cursor pagination.

### Proposed reference lookup contract — dependency, not existing capability

Prefer reuse of compatible organization lookup endpoints if concurrent work introduces them. Otherwise propose asset-scoped read-only routes below, subject to D6, to avoid requiring organization administration:

| Route | Item shape | Behavior |
| --- | --- | --- |
| `GET /assets/options/users` | `{id, full_name, department_id, active}` | `active` optional boolean; selectors send `active=true`, historical-user filters may request all |
| `GET /assets/options/departments` | `{id, name}` | Existing departments only |
| `GET /assets/options/locations` | `{id, name}` | Existing locations only |

Use `{items,total,limit,offset}`; same pagination bounds as assets. Optional `q` applies literal case-insensitive name substring, max 100 characters; blank absent. Order by name/full_name ascending, then UUID ascending. Selectors support search/paging rather than treating first page as complete. Current selected labels come from `AssetRead`, including inactive users. No email/address fields, role filters, writes, or fabricated options.

### Errors and HTTP integration

Preserve existing envelope and `X-Request-ID` response header:

```json
{
  "error": {
    "code": "http_409",
    "message": "Asset changed. Reload before retrying.",
    "request_id": "server-generated-request-id"
  }
}
```

| HTTP / existing code convention | Proposed meaning |
| --- | --- |
| 404 / `http_404` | Asset UUID not found |
| 409 / `http_409` | Duplicate tag, stale version, forbidden lifecycle transition, assignment inconsistent with state, inactive assignee, or mutation of retired asset |
| 422 / `validation_error` | Malformed request/filter or well-formed organization ID absent from reference data |
| 503 / `database_unavailable` | Database operation unavailable; rollback and safe message |
| 500 / `internal_error` | Unexpected application failure; safe existing handler |

Use fixed safe messages for conflicts; no submitted values, SQL, constraints, stack traces, connection details, or existence-sensitive real data in responses/logs. Validation remains generic, consistent with current handlers; frontend can show local field checks without assuming server field-error arrays.

Classify known uniqueness/FK conflicts before the generic database-failure path. A reference removed during a request must fail atomically and return a safe validation/conflict result, not partial success. When several errors coexist, no ordering guarantee beyond rejecting malformed bodies first.

The December checkout already supports typed GET/POST/PATCH, credentialed requests, and a CSRF header; CORS allows those methods for configured origins. Reuse that client and protection for future assets rather than adding a parallel fetch implementation. New asset routes must explicitly require the existing current-user dependency, and asset responses must be included in the existing `no-store` policy, which currently names auth/ticket paths. Do not widen allowed origins or alter ticket contracts.

## Security and privacy constraints

- Synthetic data only: asset identities, serials, notes, departments, users, and locations. No real employee data, devices, addresses, credentials, license keys, or customer records.
- Authentication is implemented in the December checkout: server-backed sessions, active-user checks, and CSRF/origin checks protect current ticket APIs. Future asset APIs must reuse these protections. Role names still do not enforce different permissions; asset-specific authorization is not implemented.
- Keep the demo synthetic and privately accessible. NAS hosting is the target; do not publish a public HTTPS site or expose services directly. Before away-from-home access, choose and verify a private access path, firewall behavior, TLS termination if needed, persistent storage, and backup/recovery. Before shared use or non-synthetic data, separately approve and implement role-specific authorization, retention, and audit requirements.
- Do not accept client-supplied `actor_id` or infer operator from asset custodian. The server can identify the signed-in user, but deferred asset history means this slice must not claim a stored “changed by” audit trail.
- Minimize reference responses; render notes/names as plain text; no raw HTML. Parameterize queries and bound input/pagination. CORS and hidden UI actions are not authorization.
- Retired records persist with last department/location and reason; no retention period or erasure process is approved. Do not claim compliance, secure disposal, or production readiness.

## Proposed acceptance criteria

| ID | Verifiable result |
| --- | --- |
| AI-01 | Minimal valid synthetic create persists required fields, canonical unique tag, UUID/UTC defaults, `in_stock`, null user, and version 1; GET returns the same record after a new request/session. |
| AI-02 | Invalid fields, extra fields, malformed UUIDs, missing department, and unknown references fail safely without persistence. Duplicate normalized tag returns 409, including after retirement. |
| AI-03 | List/detail show persisted fields and correct reference labels without email/address exposure; missing asset gives 404; empty/filter/loading/failure states are distinct and accessible. |
| AI-04 | Search is literal and case-insensitive; combined filters, default inclusion of retired records, stable ordering, counts, pagination boundaries, and contradictory-filter rejection match contract. |
| AI-05 | Assign/reassign/unassign obey all state/activity rules; cross-department custody is allowed; department/location never change implicitly; ownership tuple and any state change commit together. |
| AI-06 | Each allowed transition succeeds with documented clearing/preservation effects. Every forbidden transition fails without changing asset or version. Repair must return to stock before deployment. |
| AI-07 | Retirement requires reason/confirmation, clears user, records UTC retirement time, retains department/location and tag, and makes record immutable but searchable. |
| AI-08 | Metadata edits honor omitted-versus-null rules. Stale/concurrent writes return 409; only one mutation per expected version succeeds; failed transactions leave fields and version unchanged. |
| AI-09 | Selectors use actual synthetic reference rows with search/paging; inactive current assignee remains visible; new inactive assignment fails; empty/failed lookup never creates fake options. |
| AI-10 | UI refreshes affected queries after success, preserves recoverable input on failure, blocks duplicate pending submit, handles 409 reload/review, and offers permitted keyboard-accessible actions. |
| AI-11 | Error/log contracts avoid submitted values and infrastructure details; browser PATCH preflight works only for configured origins; asset-specific permissions and asset history are not presented as implemented. |
| AI-12 | Proposed asset migration/model constraints pass on disposable PostgreSQL with current coordinated migration chain; existing ticket and organization checks still pass without contract changes. |

## Focused test plan — future implementation, not executed here

| Layer | Focus and acceptance coverage |
| --- | --- |
| Backend schemas/API | Pytest + FastAPI TestClient; explicit dependency overrides at DB/service boundary. Test create/read/list/write shapes and status codes; trim/case/bounds/null/extra-field rules; strict version; query validation; retirement body; missing assets/references; safe error envelope and request ID; OpenAPI and PATCH CORS. Covers AI-01–04, AI-07–08, AI-11. |
| Backend service rules | Table-driven matrix of all four states against all four targets, creation separately; assignment for active/inactive/missing users, cross-department custody, shared use, repair, and retirement. Verify clearing/preservation, rejection without commit, rollback, version increment, and metadata null semantics. Mocks prove branches, not actual constraints or concurrency. Covers AI-05–08. |
| PostgreSQL integration | Migrated disposable PostgreSQL only, never SQLite. Verify UUID/time defaults, canonical-tag uniqueness, serial duplicates allowed, FK restrictions, enum/state/retirement checks, bounds, positive version, service persistence and rollback, filtered counts/order/literal wildcard search. Covers AI-01–08, AI-12. |
| PostgreSQL concurrency | Two real sessions submit same expected version: exactly one mutation succeeds, other conflicts. Also race duplicate tag creation, assignment against retirement, and assignment against user deactivation/reference deletion; assert no invalid final record or partial update. Use committed synthetic setup plus explicit cleanup on isolated test DB; ordinary savepoint fixtures alone cannot demonstrate cross-session behavior. Covers AI-02, AI-05, AI-07–08. |
| Frontend components | Vitest + React Testing Library, mock fetch at HTTP boundary, fresh QueryClient with retries disabled. Cover list/detail and all forms, labeled controls, state-aware actions, paged lookups, missing/inactive references, search/filter offset reset, error/retry/409 behavior, retirement cancel/confirm, submitted payload/version, and cache refresh after success. Covers AI-03–10. |
| Browser smoke / quality | Local synthetic create → find → assign → reassign → repair → stock → shared use → retire; reload to verify persistence. Check narrow viewport, keyboard/focus, network failure, and PATCH preflight. Run existing lint/typecheck/build suites and ticket regression tests; no ticket test rewrites as part of this requirements task. Covers AI-01, AI-03, AI-05–12. |

Use `TEST_DATABASE_URL` and existing integration marker/savepoint conventions for ordinary tests. Without disposable PostgreSQL, record integration tests as **skipped**, never passed. Future migration verification includes upgrade, model-drift check, and downgrade/upgrade round trip only on disposable database, preserving organization/ticket data through the asset-only round trip. Resolve current Alembic head during implementation; do not copy stale hard-coded revision expectations from existing docs/tests.

## Open decisions — owner approval required

No answers are assumed. Proposed defaults below make the draft reviewable; they are not approved implementation instructions.

| ID | Decision requiring approval | Proposed default and consequence |
| --- | --- | --- |
| D1 | Physical inventory scope and categories | Individually tagged hardware only; seven fixed categories. No software, bulk stock, or category administration. |
| D2 | Required fields and identifier policy | Require tag/name/category/department; location/serial optional. Uppercase immutable tag unique forever; serial duplicates allowed. Approve limits and whether tag correction is needed before implementation. |
| D3 | Meaning of ownership/custody | Required owning department, optional user, independent location; cross-department custody allowed; shared deployment allowed. No inferred department/location or automatic unassignment. |
| D4 | Lifecycle and retirement | Four states and transition table above; repair clears custody; retirement terminal and read-only, with required reason. Confirm whether correction/reactivation is necessary; currently excluded. |
| D5 | Concurrency and API shape | Required integer version on mutations; dedicated assignment/status actions and metadata PATCH; stale conflicts need reload. Approve pagination/search/error outline and lack of write idempotency keys. |
| D6 | Organization lookup delivery and synthetic fixtures | Reuse compatible concurrent lookup work if present; otherwise bounded asset-scoped GET options plus synthetic reference fixtures. No organization CRUD/model changes. Coordinate route ownership before implementation. |
| D7 | Assignment/status history versus first-slice size | Defer history; store current state, update time, retirement reason/time only. Overview's history objective remains unmet until later approved slice. If history is required now, define event fields, read API, retention, and transaction tests before implementation; never invent authenticated actor identity. |
| D8 | NAS demo boundary and retained records | Synthetic-only Docker demo on the owner's NAS; keep access private to the owner's devices and do not publish a public HTTPS site. Confirm private remote-access method, persistent storage, and backup/recovery before relying on it away from home. No shared-use permission matrix or real-data retention policy exists. |

Approval of this draft would authorize requirements direction only; this document does not itself authorize implementation, migration allocation, deployment, commit, or push.

## First four blocks review worksheet

Prepared December 9, 2026.

**Owner answers updated December 9, 2026:** The owner authorized continuing from Block 5 in small checked steps, selected “Use smaller slice; defer version,” and selected “Permanent tag; defer corrections.” These answers approve the six-field first slice and its staging, not the broader lifecycle or all D1–D8 proposals. Blocks 5–9 use the existing draft's seven categories and stock creation as minimal implementation defaults. Full assignment/retirement semantics remain deferred. See the [first-slice API](../api/assets.md) and [integrity walkthrough](../learning/asset-inventory-blocks-5-9.md).

| Decision | Recommended first create/list/detail slice | Later scope / tradeoff | Owner answer |
| --- | --- | --- | --- |
| D1 — scope | Individually tagged hardware; keep the seven draft categories. Walk through one laptop example. | No software, quantities, or category administration. | Pending |
| D2 — fields and tag | Required tag/name/category/department. Optional location/serial only. Keep draft text limits, uppercase immutable unique tag, and non-unique serial. | Defer manufacturer/model/notes and tag correction. | Smaller fields and permanent tags confirmed December 9; other rules use draft defaults. |
| D3 — ownership | Department means organizational accountability; optional location is independent. New records are unassigned. | Custodian assignment, cross-department custody, shared deployment, and assignment changes wait for Block 17. No inferred department/location. | Pending |
| D4 — lifecycle | Server creates `in_stock`; no state selector or lifecycle action yet. | Full four-state transition table, custody clearing, and terminal retirement remain pending for Blocks 18–19. | Pending |
| D5 — API/concurrency | Create, bounded list, detail, and simple literal tag/name search. Keep `limit` 1–100/default 50, nonnegative `offset`, and deterministic `created_at DESC, id DESC` order. | No edit/assignment/status endpoints yet. Add version before the first existing-record mutation in Block 16; no unguarded update interval. Serial search, combined filters, and broader API decisions stay deferred. | Smaller slice and deferred version confirmed December 9; later mutation contract pending. |
| D6 — lookup source | No general organization lookups exist now. Propose authenticated asset-scoped department/location GET options, returning minimal `id`/`name` summaries with bounded paging/search. Use explicitly prepared synthetic reference rows. | No implicit department creation or UUID entry. Do not reuse the ticket user endpoint as a department source. User lookup waits for assignment. Prepare a small opt-in fixture path when implementing lookups; never automatic production seeding. | Pending |
| D7 — history | Defer asset change history for the first slice. | Authentication already exists, but that does not create an asset audit log. Define events and actor storage only if later approved. | Pending |
| D8 — boundary | Synthetic demo hosted in Docker on the owner's always-on UGREEN DXP4800 Pro; private laptop access from away, no public website. | Keep synthetic records only. Private access method, NAS runtime, persistent storage, and backup/recovery need implementation/review. Shared use and real data remain out of scope. Retired-record retention stays part of the later retirement decision. | UGREEN DXP4800 Pro and Docker target confirmed; private-only access approved. Installed UGOS version and private access method pending. |

### Proposed first-slice boundary

Only the six form fields above plus server-managed `id`, `created_at`, and initial `status` are needed for the first record. The broader dictionary is a future target, not an instruction to add every column at Block 7. Custody, update/version, retirement fields, and their related constraints arrive with their owning later blocks; `assigned_user_id` need not exist to keep first records unassigned. Adding each later field still requires a reviewed migration following the then-current head. No revision number is reserved.

This is a proposed staging adjustment to the original dictionary and AI-01, which described version 1 from creation. Under this smaller plan, version is introduced in Block 16 before any existing-record update API, with existing rows initialized safely then. Full AI-01–12 remain future criteria; do not claim them all complete when create/list/detail works.

The first-slice done checks are: valid create persists and survives a new request/reload; tag normalization and duplicate rejection work in PostgreSQL; invalid fields/references fail without a partial record; list/search/detail return real data and safe minimal reference labels; missing detail returns 404; paging is bounded; auth/CSRF and usable loading/empty/error states work. A timeout after create requires checking for the tag before retrying. PostgreSQL integration will verify persistence and constraints; SQLite is not a substitute.

Department selection is required, so D6 and synthetic reference availability are dependencies of a usable form. Block 14 wires selectors, but Blocks 12–13 must not be called a complete workflow while those controls are absent. Empty department results block creation with an explanation; lookup failure offers retry, never fabricated choices.

**Gate status:** The December 9 follow-up authorizes the small backend create/list/detail implementation. The two concrete field/tag/staging questions were answered before migration work. Full lifecycle, assignment semantics, retirement, advanced filters, and lookup/fixture delivery remain later decisions; no broad draft approval is claimed.
