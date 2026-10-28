# Ticket API

Base path: `/api/v1/tickets`. Interactive schema: `/docs`. All examples use synthetic data. Authentication and authorization are not implemented.

## Endpoints

| Method / suffix | Request | Success |
| --- | --- | --- |
| `POST /` (without trailing slash) | Intake fields from [requirements](../requirements/ticket-lifecycle.md) | 201, open/unassigned ticket |
| `GET /` (without trailing slash) | `limit=50`, `offset=0` | 200, paginated tickets, newest first |
| `GET /{ticket_id}` | UUID path | 200, ticket |
| `GET /assignees` | `search=""`, `limit=50`, `offset=0` | 200, active users matching name |
| `PATCH /{ticket_id}/assignment` | `{"assignee_id": "11111111-1111-4111-8111-111111111111"}` or `{"assignee_id": null}` | 200, updated ticket |
| `PATCH /{ticket_id}/status` | `{"status": "resolved"}` | 200, updated ticket |
| `GET /{ticket_id}/history` | `limit=50`, `offset=0` | 200, history, newest sequence first |

All pages use `{"items": [...], "total": 0, "limit": 50, "offset": 0}`. Limits must be 1–100; offsets must be nonnegative. User search trims outer whitespace, matches names case-insensitively as literal substrings, accepts up to 100 characters, and orders by full name then UUID. No user creation endpoint is part of this slice.

## Ticket and assignee responses

Existing ticket fields remain: `id`, `ticket_number`, `requester_name`, `requester_email`, `title`, `description`, `category`, `priority`, `status`, and `created_at`. Three fields are added:

```json
{
  "assignee_id": "11111111-1111-4111-8111-111111111111",
  "assignee": {
    "id": "11111111-1111-4111-8111-111111111111",
    "full_name": "Avery Synthetic",
    "active": true
  },
  "allowed_statuses": ["in_progress", "waiting", "resolved"]
}
```

Both assignee fields are null when unassigned. User data is restricted to `id`, `full_name`, and `active` in both ticket responses and assignee search. An existing assignee who later becomes inactive remains visible on the ticket but is excluded from active-user choices.

Both PATCH bodies reject extra keys, including actor fields. `assignee_id` is required even when null; `status` must be a valid status string. Mutation responses contain the committed ticket state. Clients should refresh detail, list, and history after success; refresh ticket data and history after conflicts. The UI also refreshes active-user choices after failed changes and supports 50-user pages, with search changes resetting the page and unsaved selection.

## Mutation semantics

The [approved lifecycle table](../requirements/ticket-lifecycle.md#approved-status-transitions) is authoritative. `allowed_statuses` is derived from it. A non-closed ticket can be assigned or unassigned regardless of status. Assignment never moves status, and status changes do not require assignment.

Repeating a valid current assignment returns 200 without history. An inactive assignee remains invalid even when already assigned. Closed tickets reject all assignment requests. Same-status requests are disallowed transitions (409).

Each actual change and its history record commit together under a ticket row lock. Concurrent updates are evaluated against the state after acquiring that lock. Database failure returns 503 and rolls back uncommitted writes; a transport failure after commit can leave the client uncertain, so refresh the ticket before retrying.

## History response

```json
{
  "items": [{
    "id": "22222222-2222-4222-8222-222222222222",
    "sequence": 1,
    "ticket_id": "33333333-3333-4333-8333-333333333333",
    "change_type": "status",
    "old_value": "open",
    "new_value": "resolved",
    "actor_user_id": null,
    "created_at": "2026-10-20T14:30:00Z"
  }],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

`change_type` is `assignment` or `status`. Assignment values contain UUID strings or null; status values contain status strings. Sequence provides deterministic ordering; gaps are expected after rolled-back transactions. `created_at` is a timezone-aware PostgreSQL transaction timestamp.

Legacy events can have `actor_user_id: null`; new assignment/status events carry the authenticated user's ID. The API has no actor input or history modification endpoint. A database trigger rejects null actors on new inserts while leaving prior rows readable; other constraints enforce distinct previous/new values and valid status snapshots, and a trigger blocks history updates/deletes/truncation. Assignment IDs remain historical snapshots. No history is backfilled for pre-migration tickets or emitted for ticket creation. See [authentication API](authentication.md).

## Errors

```json
{
  "error": {
    "code": "transition_not_allowed",
    "message": "This status transition is not allowed.",
    "request_id": "request-correlation-id"
  }
}
```

`X-Request-ID` matches the body. Validation failures do not echo submitted values; database errors do not expose SQL or connection details.

| HTTP | Code | Meaning |
| --- | --- | --- |
| 404 | `ticket_not_found` | Valid UUID identifies no ticket, including history lookup |
| 422 | `validation_error` | Malformed UUID, missing/extra fields, invalid enum, or invalid pagination/search |
| 422 | `invalid_assignee` | Assignee UUID is unknown or inactive |
| 409 | `ticket_closed` | Assignment request targets a closed ticket |
| 409 | `transition_not_allowed` | Status pair is absent from the approved table, including same-status requests |
| 503 | `database_unavailable` | Database operation failed; uncommitted writes rolled back |

For valid request bodies, ticket existence is checked before assignment/transition rules; closed-ticket assignment is rejected before looking up the proposed user. Other standard route errors retain the existing `http_<status>` envelope.
