# Small-step plan: first asset inventory slice

**Goal:** add a useful, persistent asset register while learning how each layer works. Plan for roughly 16–20 focused sessions of 30–75 minutes; stretch schedule as needed. This is a sequence, not a deadline.

The existing [asset requirements](asset-inventory.md) are still a draft. Its proposed defaults are starting points, not approved decisions. Use the first blocks to understand and settle scope. Build with synthetic data only. Do not add real records or share the app until permission and deployment work is done.

## Working rhythm

For each block:

1. State one goal and name the files likely involved.
2. Explain the concept before changing code.
3. Make one small change that can be reviewed on its own.
4. Run the narrow check for that change and explain the result.
5. Pause for questions before moving to the next block.

Keep a short learning note: what changed, which layer owns it, what failed, and how you checked it. Avoid generating the whole feature in one pass.

## Blocks 1–4: understand the problem and agree on behavior

| Block | Goal | Checkpoint |
| --- | --- | --- |
| 1. Trace an existing ticket | Follow one read or write from React page → API client → FastAPI route → service → SQLAlchemy model/database. Inspect only; write a small map. | You can explain where validation, business rules, and persistence live. |
| 2. Explore the asset placeholder | Find `/assets` route, navigation entry, existing shared UI states, and ticket patterns. List what can be reused. | Short file map; no code changes. |
| 3. Choose the first user workflow | Define one synthetic story: add laptop → find it → view its details. Choose required fields and what “done” means. | One short workflow and field list. Defer advanced filters and reports. |
| 4. Resolve draft decisions | Review D1–D8 in `asset-inventory.md`. Start with proposed defaults for hardware categories, tag rules, owner/custodian meaning, lifecycle, lookup source, and deferring history. Adjust only where product needs differ. | Record decisions in the requirements draft. No unresolved choice blocks the first create/list/view slice. |

## Blocks 5–9: shape and build the smallest backend slice

| Block | Goal | Checkpoint |
| --- | --- | --- |
| 5. Sketch API examples | Write example create, read, and list JSON. Choose only fields needed for first workflow. | Example requests/responses agree with field rules. |
| 6. Design data integrity | Decide which rules belong in Pydantic/API validation and which must also be database constraints: canonical unique tag, valid category/state, required department, references. | Constraint list reviewed before migration. |
| 7. Add model and migration | Add one Asset model and next Alembic migration after current head. Add only the agreed columns, indexes, and constraints. | Migration upgrades on disposable PostgreSQL; model parity check passes. |
| 8. Add create service and endpoint | Implement one service operation and one `POST /api/v1/assets` route. Keep transaction ownership in service layer. | API test covers valid create and invalid/duplicate tag. |
| 9. Add list/detail reads | Implement paginated list and detail. Add simple tag/name search only if first workflow needs it. | Tests cover ordering, bounds, empty result, and missing asset. |

## Blocks 10–15: connect a complete UI workflow

| Block | Goal | Checkpoint |
| --- | --- | --- |
| 10. Add typed frontend contracts | Add TypeScript types and small API helpers for asset create/list/detail. | Types mirror backend responses; no `any` added. |
| 11. Replace placeholder with list | Render persisted assets using existing loading, error, retry, and empty states. | Refresh page; data still comes from API and no fake rows appear. |
| 12. Add create form | Add labeled fields for the agreed minimum. Handle pending, validation, and duplicate-tag errors. | Successful submit creates one record; failed submit preserves user input. |
| 13. Add detail view | Show persisted fields for one asset at `/assets/:assetId`. | Direct navigation and refresh load correct asset. |
| 14. Add reference selectors | Add only department/user/location lookups chosen in Block 4. Explain where options come from. | Empty or failed lookups show clear state; no fake choices or UUID typing. |
| 15. Review first slice | Walk create → list → detail; check keyboard labels, narrow layout, and errors. | First asset workflow is complete and understandable before lifecycle scope grows. |

## Blocks 16–20: add operations safely

| Block | Goal | Checkpoint |
| --- | --- | --- |
| 16. Add version field | Add version to asset and require expected version on existing-record changes. | Two writes from same version cannot both succeed in PostgreSQL. |
| 17. Add assignment | Add one assignment operation for owner department, optional custodian, and location. Check user is active inside transaction. | Tests cover valid, inactive, missing, and stale assignment. |
| 18. Add state transitions | Add only approved transitions one at a time; make custody-clearing effects explicit. | Backend rejects invalid transitions; valid updates commit atomically. |
| 19. Add retirement | Require confirmation and reason; retired asset remains readable and rejects writes. | Tests cover missing reason, success, and immutable retired record. |
| 20. Verify and document | Run backend/frontend checks, PostgreSQL integration tests, and synthetic browser smoke flow. Update API docs, roadmap, and verification notes. | Tests pass; migration/model parity is clean; no unsupported benefit claims. |

Blocks 16–20 can become later work if first create/list/detail takes the full two weeks. Ship a complete small workflow before expanding it.

## Files likely involved

- Backend: `backend/app/models/asset.py`, `backend/app/schemas/assets.py`, `backend/app/services/assets.py`, `backend/app/api/v1/assets.py`, and next Alembic migration.
- Frontend: asset types/API helpers, `frontend/src/pages/assets.tsx`, focused asset components and tests, route wiring only if existing route does not cover it.
- Docs/tests: `docs/api/assets.md`, requirements, focused API/service tests, and PostgreSQL tests for constraints and concurrency.

Follow repository conventions and inspect nearby files before choosing exact names. Keep each commit small and explain its behavior.

## Later gates

Role names currently grant no different permissions. Define and test role-specific authorization before shared use or real data. NAS deployment, backups, recovery, TLS, and external access are separate deployment work; do not mix them into the first asset workflow. Analytics, CSV import, SLA automation, and Power BI come after reliable operational data exists.
