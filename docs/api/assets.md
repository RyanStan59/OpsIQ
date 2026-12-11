# Asset API: first create/list/detail slice

Implemented December 9, 2026 for Blocks 5–9 of the [build plan](../requirements/two-week-build-plan.md). The owner confirmed the smaller field set, deferred version, and permanent tags. The broader [asset draft](../requirements/asset-inventory.md) still contains later proposals. See [verification evidence](../testing/verification.md#asset-backend-blocks-5-9-december-9-2026); examples are synthetic, not database fixtures.

## Three operations

| Method / path | Purpose | Success |
| --- | --- | --- |
| `POST /api/v1/assets` | Save one asset | 201, asset object |
| `GET /api/v1/assets/{asset_id}` | Read one UUID | 200, same asset shape |
| `GET /api/v1/assets?q=demo&limit=50&offset=0` | Find assets by tag or name | 200, page envelope |

All require an active signed-in user. POST also requires the existing cookie, CSRF token, and trusted origin. Reuse the [authentication exchange](authentication.md); never send credentials or an actor in the asset body. Responses use `Cache-Control: no-store`. All active provisioned users share these demo capabilities; role-specific authorization is not included.

## Create example

The department UUID must identify an existing synthetic department. The example does not create it implicitly.

```json
{
  "asset_tag": " demo-lt-001 ",
  "name": "Synthetic training laptop",
  "category": "laptop",
  "department_id": "11111111-1111-4111-8111-111111111111",
  "location_id": null,
  "serial_number": "DEMO-SERIAL-001"
}
```

Response example (the server generates the actual UUID/time):

```json
{
  "id": "22222222-2222-4222-8222-222222222222",
  "asset_tag": "DEMO-LT-001",
  "name": "Synthetic training laptop",
  "category": "laptop",
  "department_id": "11111111-1111-4111-8111-111111111111",
  "location_id": null,
  "serial_number": "DEMO-SERIAL-001",
  "status": "in_stock",
  "created_at": "2026-12-09T15:00:00Z",
  "department": {
    "id": "11111111-1111-4111-8111-111111111111",
    "name": "Synthetic IT"
  },
  "location": null
}
```

Read the same object using `GET /api/v1/assets/22222222-2222-4222-8222-222222222222`. With a location, both `location_id` and `location.id` refer to the same row and `location` contains only `id` and `name`, never its address. Reference names reflect current organization names.

## Field rules

| Input | Rule |
| --- | --- |
| `asset_tag` | Required; trim, uppercase, then match `^[A-Z0-9][A-Z0-9_-]{0,49}$`. Unique inventory identity. Permanent; no correction endpoint. |
| `name` | Required; trim; 1–160 characters. |
| `category` | Required; `laptop`, `desktop`, `monitor`, `mobile_device`, `network_device`, `printer`, or `other_hardware`. |
| `department_id` | Required existing department UUID. Organizational accountability, not inferred from login. |
| `location_id` | Optional existing location UUID; omission/null means unknown. |
| `serial_number` | Optional; omission/null allowed; supplied text trims to 1–100 characters. Preserve case; duplicates allowed. |

Reject extra keys, including status, ID, timestamps, version, and user assignment. New assets are always in stock and have no custodian; no custody column is needed yet. Optional text containing only whitespace is invalid; the later form can convert an empty optional field to null before sending it.

## List example

Search is an optional, trimmed, case-insensitive literal substring over tag OR name. Blank search is absent; maximum input length 100. `%`, `_`, and backslashes are literal search characters, not SQL wildcards. No serial search or combined filters yet.

Results sort by `created_at DESC, id DESC`. `limit` is 1–100, default 50; `offset` is nonnegative, default 0. Total counts all matching records before paging. Offset beyond the end returns an empty items array but retains the matching total. Changing search should reset offset. Paging does not promise a snapshot while other requests create assets.

```json
{
  "items": [
    {
      "id": "22222222-2222-4222-8222-222222222222",
      "asset_tag": "DEMO-LT-001",
      "name": "Synthetic training laptop",
      "category": "laptop",
      "department_id": "11111111-1111-4111-8111-111111111111",
      "location_id": null,
      "serial_number": "DEMO-SERIAL-001",
      "status": "in_stock",
      "created_at": "2026-12-09T15:00:00Z",
      "department": {
        "id": "11111111-1111-4111-8111-111111111111",
        "name": "Synthetic IT"
      },
      "location": null
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

## Errors and safe retry

Use existing `ApplicationError` codes rather than parsing database messages. This refines the older draft's generic `http_409`/`http_404` suggestions without changing the shared envelope.

| HTTP / code | Meaning |
| --- | --- |
| 401 `authentication_required` | No valid active-user session |
| 403 `csrf_rejected` | Invalid origin/token on write |
| 404 `asset_not_found` | Valid UUID but no asset |
| 409 `asset_tag_exists` | Normalized tag already exists |
| 422 `validation_error` | Invalid body, UUID, or paging/search bounds |
| 422 `invalid_asset_reference` | Department or location does not exist, including deletion racing the save |
| 503 `database_unavailable` | Database operation failed |

```json
{
  "error": {
    "code": "asset_tag_exists",
    "message": "An asset with this tag already exists.",
    "request_id": "33333333-3333-4333-8333-333333333333"
  }
}
```

Responses do not echo submitted values, SQL, or constraint details. Preserve form inputs on a failed save. If a connection fails after commit, search for the tag before retrying: there is no write idempotency key or automatic write retry.

## Deliberately later

No edit, delete, assignment, state change, retirement, history, advanced filters, or frontend changes. Version is added before existing-record edits in Block 16. Department/location selectors and opt-in synthetic fixture delivery remain Block 14 work; these APIs assume reference rows already exist. No real operational data or production readiness is claimed.
