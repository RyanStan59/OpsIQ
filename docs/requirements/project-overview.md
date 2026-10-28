# Project overview

## Company and operating context

Northstar Technology Services is a fictional organization used to study internal business operations. Its service desk, IT operations staff, department managers, and leadership need a common view of requests, assets, and service performance. All examples and future seed data must be synthetic.

## Operational challenges

- Requests arrive through inconsistent channels, making ownership and status difficult to explain.
- Asset spreadsheets diverge, obscuring who owns equipment and where it is located.
- Service-level reporting depends on manual calculations and unclear definitions.
- Repeated handoffs consume analyst time and make missed actions difficult to trace.
- Executive reporting lacks a validated connection to underlying operational records.

These are scenario assumptions, not findings about a real company. The project will document baseline assumptions and validate workflow requirements before calculating benefits.

## Objectives and evidence

| Objective | Future evidence of success |
| --- | --- |
| Make service ownership explicit | Lifecycle rules, assigned records, acceptance tests |
| Establish a reliable asset register | Data dictionary, unique identifiers, assignment history |
| Improve data trust | Validation reports, rejected-row explanations, import reconciliation |
| Make service performance explainable | Agreed KPI definitions and reproducible SQL |
| Reduce repetitive manual steps | Versioned rules, execution logs, failure recovery |
| Communicate implementation tradeoffs | Architecture decisions, process maps, case study |

## Stakeholders

| Stakeholder | Need | Role in requirements |
| --- | --- | --- |
| Executive sponsor | Understand cost, risk, service performance | Prioritize outcomes and approve KPI definitions |
| IT operations manager | See workload and asset accountability | Define workflow ownership and escalation rules |
| Service desk analyst | Capture, triage, and resolve requests | Validate daily usability and lifecycle transitions |
| Department lead | Understand team requests and assignments | Validate department reporting requirements |
| Business/data analyst | Trace reports to trustworthy records | Define data quality and metric contracts |
| System administrator | Manage access and operational reliability | Define permission, retention, and recovery needs |

## Scope of this release

Implemented: application navigation and themes, versioned health and authentication APIs, organization and ticket models with migrations, ticket creation/list/assignment/lifecycle APIs, responsive ticket workflow, first-party login with server-side sessions, protected ticket endpoints, authenticated attribution for new history, local account provisioning, local configuration, container definitions, automated checks, and documentation.

Not implemented: role-specific permission enforcement, organization CRUD, assets, imports, reports, automation, or BI. Organization roles remain reference data and do not grant permissions; provisioned active users share ticket capabilities. The development-only status indicator reports API liveness; it does not claim the database or business services are ready.

## Nonfunctional requirements

- Readable typed code with small modules and explicit ownership of transactions.
- Reproducible dependencies and consistent local/CI checks.
- Accessible navigation, visible keyboard focus, responsive layouts, reduced-motion support.
- UTC-based timestamps, relational constraints, versioned schema migrations.
- Structured logs and safe error contracts without exposing connection details.
- Secrets outside source control; no real operational data in fixtures.
- Windows PowerShell as a first-class development environment.

## Decisions still needed

Ticket intake fields and initial priorities are defined in [ticket lifecycle](ticket-lifecycle.md). Assignment rules, transition permissions, business hours, SLA clocks, asset lifecycle rules, permission matrix, import reconciliation behavior, retention policies, and KPI formulas still require requirements work. No SLA results or operational benefits are claimed.
