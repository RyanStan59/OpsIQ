# Feature roadmap

This roadmap is a sequence of development phases, not a delivery-date commitment. The foundation and first ticket intake/list slice are implemented.

| Phase | Scope | Completion evidence |
| --- | --- | --- |
| 1 — Foundation | Workspace shell, configuration, health API, organization schema, migrations, CI, documentation | Full local checks; healthy Compose stack; migration round trip on disposable PostgreSQL |
| 2 — Core operations | Ticket creation/listing implemented; assignment, lifecycle updates, asset inventory, and organization reference data remain | Approved process maps, API contracts, validated forms, persistence and constraint tests |
| 3 — Trusted data | CSV import validation, data dictionaries, SQL analysis, reports | Invalid-row feedback, reconciliation tests, documented metric definitions |
| 4 — Insight and automation | Executive KPIs, SLA calculations, workflow execution, Power BI | Reproducible calculations, observable executions, retry/idempotency tests, BI refresh documentation |
| 5 — Shared-use readiness | Authentication, authorization, audit history, backups, deployment | Permission tests, restore drill, deployment runbook, security review |

Phase 5 is a release gate: implement access controls earlier if any Phase 2–4 work will be used by multiple people or contain non-synthetic data.

## First vertical slice: ticket intake and listing

1. Define requester fields, intake categories, priorities, initial status, and validation rules.
2. Add a focused ticket migration and transaction-aware create/list service.
3. Expose validated, paginated endpoints under `/api/v1/tickets`.
4. Connect the tickets route; handle loading, failure, empty, and success states.
5. Test with synthetic records, then document the implemented flow.

This slice creates tickets as **open** and initially unassigned. Assignment, status changes, and transition history need their own permission and workflow requirements before implementation. Proposed lifecycle rules live in [ticket-lifecycle.md](ticket-lifecycle.md).

## Portfolio deliverables

Add an as-is/to-be process map, requirements traceability, entity/data dictionary, KPI specification, test evidence, deployment notes, and an honest case study as their corresponding implementation phases mature. Avoid unsupported claims about time or cost savings.
