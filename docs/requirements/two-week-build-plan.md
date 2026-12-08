# Two-week build plan: asset inventory

**Target:** deliver a small, persistent asset register in ten working days, using synthetic data only. Authentication and ticket workflows are already implemented. Keep this work local/demo-ready; role-specific permissions and production release work are separate gates.

The detailed asset requirements in [asset-inventory.md](asset-inventory.md) are still a draft. This plan assumes its proposed defaults. Confirm or adjust the open decisions there before building the migration, especially D1–D6. D7 proposes deferring asset history; D8 keeps the demo synthetic and local.

## Week 1 — settle contract, then build backend

| Day | Work | Done when |
| --- | --- | --- |
| 1 | Confirm categories, required fields, tag rules, department/user/location meanings, lifecycle transitions, version conflicts, lookup source, and history scope. Update the requirements draft with decisions. | No unresolved decision blocks the first slice. Lookup source and migration ownership are clear. |
| 2 | Add `Asset` model and Alembic migration after current head `0004`. Add database constraints and indexes for canonical unique tags, valid category/state, references, custody, retirement fields, and positive version. | Fresh upgrade works; existing ticket/auth tables remain unchanged; Alembic model check is clean. |
| 3 | Add API schemas and service for create, list, detail, and bounded search/filter. Validate and normalize tags in both API and database. | Real PostgreSQL tests cover valid create/read, duplicate tags, bad fields, filters, ordering, and reference FKs. |
| 4 | Add assignment, status, and retirement actions. Apply state transitions and `expected_version` checks atomically. Lock/recheck user activity when assigning. | Tests prove valid transitions, invalid transitions, stale-version conflicts, retirement rules, and rollback behavior. |
| 5 | Add `/api/v1/assets` routes and API docs. Add only the organization lookup endpoint(s) chosen on Day 1; do not add broad organization CRUD. | Endpoint contracts match schemas; errors use shared envelope; routes are authenticated; backend checks pass. |

## Week 2 — build usable UI and verify full flow

| Day | Work | Done when |
| --- | --- | --- |
| 6 | Replace `/assets` placeholder with persisted list and search/filter controls. Add typed API calls and TanStack Query keys. | Page distinguishes empty inventory from no matches and handles loading, error, retry, and paging. |
| 7 | Add create form and asset detail route. Show tag, category, department, custodian, location, status, and update time. | Create persists through API; duplicate tag preserves form and explains conflict; refresh retains data. |
| 8 | Add assignment and lifecycle actions for stock, in-use, repair, and retirement. Make custody-clearing effects visible before save. | UI offers valid actions only; retired assets are read-only; stale version prompts reload/review. |
| 9 | Add frontend/backend regression coverage; check keyboard use, labels, narrow layout, request errors, and session behavior. Fix issues found. | Frontend tests and all existing ticket/auth checks pass; PostgreSQL tests run against disposable DB. |
| 10 | Walk synthetic asset through create → assign → repair → stock → shared use → retire. Refresh between steps. Update API/architecture/roadmap docs and verification record. | End-to-end local smoke passes; migration/model parity is clean; no demo data or fake metrics presented as real. |

## Suggested implementation files

- Backend: `backend/app/models/asset.py`, `schemas/assets.py`, `services/assets.py`, `api/v1/assets.py`, plus migration `0005_assets.py` (confirm actual Alembic head first).
- Tests: focused API/service tests and PostgreSQL integration tests for constraints, transactions, and two-session version conflicts.
- Frontend: asset API types/client helpers, `frontend/src/pages/assets.tsx`, and focused list/form/detail components and tests. Reuse existing loading/error/empty UI and route shell.
- Docs: `docs/api/assets.md`, then update the roadmap and verification record when implementation is complete.

## Keep scope under control

Build one complete asset path before adding breadth: create and find an asset, then assign/change state, then retire. Defer dashboards, KPIs, CSV import/export, warranties, purchasing, attachments, barcode scanning, ticket links, organization administration, and asset history unless a decision explicitly brings one into scope.

If schedule slips, cut advanced filters and visual polish first. Keep database constraints, transaction/concurrency handling, authenticated routes, and tests; they protect asset integrity.

## Before shared use or real data

Authentication currently identifies users but gives every provisioned active user the same ticket capabilities. Before adding real records or sharing this app, define and enforce a role/permission matrix, test authorization on every business route, and complete deployment, backup, recovery, and data-retention review. Do not treat sign-in alone as permission enforcement.
