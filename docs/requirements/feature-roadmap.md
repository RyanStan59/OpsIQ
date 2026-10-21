# Feature roadmap

This roadmap is a sequence of development phases, not a delivery-date commitment. The foundation, ticket intake/listing, and approved assignment/lifecycle slices are implemented.

| Phase | Scope | Completion evidence |
| --- | --- | --- |
| 1 — Foundation | Workspace shell, configuration, health API, organization schema, migrations, CI, documentation | Full local checks; healthy Compose stack; migration round trip on disposable PostgreSQL |
| 2 — Core operations | Ticket intake/listing, assignment, status transitions, and unattributed change history implemented; asset inventory and organization reference-data management remain | Approved lifecycle rules, API contracts, validated controls, PostgreSQL persistence/constraint/concurrency tests |
| 3 — Trusted data | CSV import validation, data dictionaries, SQL analysis, reports | Invalid-row feedback, reconciliation tests, documented metric definitions |
| 4 — Insight and automation | Executive KPIs, SLA calculations, workflow execution, Power BI | Reproducible calculations, observable executions, retry/idempotency tests, BI refresh documentation |
| 5 — Shared-use readiness | Authentication, authorization, authenticated audit attribution, backups, deployment | Permission tests, restore drill, deployment runbook, security review |

Phase 5 is a release gate: implement access controls earlier if any Phase 2–4 work will be used by multiple people or contain non-synthetic data.

## First vertical slice: ticket intake and listing

1. Define requester fields, intake categories, priorities, initial status, and validation rules.
2. Add a focused ticket migration and transaction-aware create/list service.
3. Expose validated, paginated endpoints under `/api/v1/tickets`.
4. Connect the tickets route; handle loading, failure, empty, and success states.
5. Test with synthetic records, then document the implemented flow.

This slice creates tickets as **open** and initially unassigned.

## Second vertical slice: assignment and lifecycle

The project owner confirmed the transition table, assignment rules, and null actor representation on October 21, 2026. Implemented behavior lives in [ticket-lifecycle.md](ticket-lifecycle.md); endpoint contracts live in [ticket API](../api/tickets.md).

Tickets can be assigned to active users, unassigned, and moved through the approved transitions. Closed tickets reject changes. Each actual assignment/status change appends history atomically, with `actor_user_id: null` because authentication does not exist. UI controls use minimal assignee data and server-provided allowed transitions.

This slice does not complete Phase 2. Asset inventory, user administration, authentication, SLA calculations, and metrics are not included.

## Portfolio deliverables

Add an as-is/to-be process map, requirements traceability, entity/data dictionary, KPI specification, test evidence, deployment notes, and an honest case study as their corresponding implementation phases mature. Avoid unsupported claims about time or cost savings.
