# Authentication API

Implemented October 27, 2026. All examples and local account data must remain synthetic. Authentication identifies a signed-in user; **all provisioned active users have the same ticket capabilities**. Organization role names grant no permissions. No role/department/tenant isolation, MFA, public signup, email reset, or production release approval is included.

Base: `/api/v1`. Health endpoints stay public. All ticket routes require authentication, including creation, reads, assignee search, assignments, status, and history. Requests cannot supply history actors.

## Routes

| Method / path | Input | Success |
| --- | --- | --- |
| `GET /auth/csrf` | Trusted `Origin`, or trusted `Referer` when Origin is absent; optional existing cookie | 200 `{ "csrf_token": "<session-bound-token>" }`; creates 10-minute anonymous session if necessary |
| `POST /auth/login` | Cookie, CSRF header, trusted origin, JSON `{ "email": "avery@example.test", "password": "<entered password>" }` | 200 `{ "id": "<user UUID>", "full_name": "Avery Demo" }`, fresh session cookie; old session revoked |
| `GET /auth/me` | Session cookie | 200 same safe user shape; active user required |
| `POST /auth/logout` | Cookie, CSRF header, trusted origin | 204, current server session revoked and cookie deleted |

No endpoint returns a password hash, session credential, email, role, or department. `/auth/csrf` returns a CSRF token, which is **not** a session credential and cannot authenticate alone. Responses for auth and tickets use `Cache-Control: no-store`; errors retain `{error:{code,message,request_id}}` and matching `X-Request-ID`.

## Browser exchange

Use `credentials: 'include'` for API fetches. Retrieve `/auth/csrf` before login and store its response only in memory. Send `X-CSRF-Token` on every POST/PATCH, including login/logout. Successful login rotates the session cookie, so discard the previous token and obtain a new token before the next write. Concurrent tabs can retrieve the same session-bound token without invalidating one another. Do not automatically retry failed writes.

Every unsafe request verifies a valid session, trusted source origin, and constant-time CSRF-token match. Origin takes precedence over Referer; explicit `Origin: null` fails. When Origin is absent, the origin extracted from Referer must match an exact configured frontend origin. Requests with neither source header fail. This supports same-origin GET bootstrap requests, which browsers may send without Origin. Command-line examples must supply Origin explicitly.

The token is standard HMAC-SHA-256 of a fixed, purpose-specific label, keyed by the random session credential supplied in the HttpOnly cookie. The server first validates that credential's stored SHA-256 digest and expiry. It then derives the session-bound CSRF value; no raw credential or CSRF token is persisted. A CSRF value cannot recover the random session secret. SameSite cookies and CORS provide additional browser restrictions, not substitutes for these checks. XSS remains capable of making requests as the user; arbitrary HTML is not rendered.

## Cookie and expiry

| Setting | Local development/test | Production |
| --- | --- | --- |
| Name | `opsiq_session` | `__Host-opsiq_session` |
| Flags | HttpOnly, SameSite=Lax, Path=/, no Domain | Same flags plus mandatory Secure |
| Lifetime | 8 hours absolute; 30 minutes idle by default | Same defaults; server-enforced |
| Transport | Loopback HTTP for development | HTTPS required for configured frontend origins and deployment |

Cookie Max-Age is absolute lifetime. Successful protected requests advance server-side `last_seen_at`, never absolute expiry. Pre-login sessions last 10 minutes and cannot access tickets. Unknown, expired, revoked, and inactive-user sessions fail closed. Password reset revokes every session for that user. Expired session rows are cleaned up during session creation; revoked rows remain until their absolute expiry. Throttle windows older than a day are cleaned during throttle checks.

Settings: `SESSION_IDLE_SECONDS` (1800), `SESSION_ABSOLUTE_SECONDS` (28800), `LOGIN_IP_LIMIT` (30), `LOGIN_ACCOUNT_LIMIT` (10), and exact `CORS_ORIGINS`. Use the same site/host spelling for local frontend and API, such as `127.0.0.1` for both; mixing it with `localhost` can prevent SameSite cookies from working. Production supports same-site frontend/API; unrelated cross-site hosting is outside this Lax-cookie design.

## Abuse controls and errors

PostgreSQL atomically counts login attempts across processes: default 30 per client IP and 10 per normalized email per five-minute fixed window; successful attempts also count. Bootstrap is limited to 60 per client IP per five minutes. Keys store digests, not plaintext email/IP. Failed login transactions cannot reset the counters. The application uses the ASGI client address; configure trusted reverse proxies explicitly, never trust arbitrary forwarded headers. Fixed windows permit boundary bursts and targeted account throttling; distributed attack mitigation still requires deployment controls.

| HTTP / code | Meaning |
| --- | --- |
| 401 `authentication_required` | No valid active-user session; expired bootstrap/login session also requires a fresh bootstrap |
| 401 `invalid_credentials` | Same response for wrong password, unknown email, inactive account, or unprovisioned profile |
| 403 `csrf_rejected` | Missing/invalid token or untrusted/missing source origin |
| 422 `validation_error` | Invalid shape, unknown fields, malformed email, empty password, or input bounds; submitted values never echoed |
| 429 `auth_rate_limited` | Too many attempts; wait for five-minute window to expire |
| 503 `database_unavailable` | Authentication could not be verified; access denied safely |

Passwords preserve whitespace and case. Provisioning/reset requires 15–128 characters; login permits 1–128 to return generic 401 for incorrect short passwords. Passwords use salted Argon2id (64 MiB, three iterations, one lane); successful login refreshes hashes when configured parameters change. Missing credentials run a dummy hash verification to reduce obvious timing differences. No claim of perfect timing indistinguishability or complete distributed abuse protection is made.

## Provisioning and migrations

From `backend`, after migrating: `uv run --frozen python -m app.manage_auth provision`. The interactive command asks for email, profile/department/reference role if needed, and hidden password confirmation. No default password or password argument exists; redirected input is refused. Existing credentials cannot be silently replaced. `uv run --frozen python -m app.manage_auth reset` requires typing `RESET <email>`, prompts securely, and revokes sessions. These commands require trusted local administrator/database access; no public administration API is exposed.

Migration `0004` adds credentials, sessions, and throttle tables; removes the legacy null-only actor constraint; and requires non-null actors for **new** history inserts through a trigger. Existing anonymous rows remain untouched. Append-only protections and actor FK remain. Downgrade to `0003` is allowed only before any attributed history exists; otherwise it fails transactionally. It never clears actor IDs to force rollback. Even an allowed downgrade deletes credential/session/throttle tables, so back up first and use migration round trips only on disposable databases.

See [beginner walkthrough](../learning/authentication-walkthrough.md), [ticket API](tickets.md), and [verification evidence](../testing/verification.md).
