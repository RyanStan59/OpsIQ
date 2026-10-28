# How OpsIQ sign-in works

OpsIQ now asks the API who is signed in before displaying the workspace. A login form alone would only hide buttons: anyone could still call unprotected API routes directly. The API independently checks every ticket request.

This slice grants the same ticket abilities to every provisioned active user. It does not derive permissions from role names. Keep the portfolio workspace synthetic and local while production access policy, operational security, and retention remain unfinished.

## Follow one login

```mermaid
sequenceDiagram
    participant Browser
    participant API as FastAPI
    participant DB as PostgreSQL
    Browser->>API: GET /auth/csrf (trusted origin)
    API->>DB: Save digest of anonymous session secret
    API-->>Browser: HttpOnly cookie + CSRF token JSON
    Browser->>API: POST /auth/login (email/password, cookie, CSRF header)
    API->>DB: Count attempt; find user and credential
    Note over API: Check origin/token and verify Argon2id password hash
    API->>DB: Revoke old session; create fresh authenticated session
    API-->>Browser: New HttpOnly cookie + safe user profile
    Browser->>API: GET /auth/me on refresh (cookie)
    API->>DB: Validate session expiry/revocation and active user
    API-->>Browser: User UUID and display name
    Browser->>API: GET /auth/csrf (new session)
    API-->>Browser: Session-bound CSRF token
    Browser->>API: PATCH /tickets/id/status (cookie + CSRF)
    API->>DB: Commit ticket change + authenticated actor history
    API-->>Browser: Updated ticket
    Browser->>API: POST /auth/logout (cookie + CSRF)
    API->>DB: Revoke session
    API-->>Browser: 204 + clear cookie
    Note over Browser: Remove cached user and business data
```

The browser first gets a CSRF token and an anonymous session cookie. That anonymous session cannot read tickets. The form submits JSON to `/api/v1/auth/login`; FastAPI validates its shape, verifies the source origin and token, then the service checks the stored password hash. A hash is a one-way password verifier with a random salt; the database does not hold the original password. Argon2id deliberately costs memory and time, making guesses more expensive.

Successful login replaces the anonymous cookie with a fresh, unpredictable session credential. PostgreSQL stores only its SHA-256 digest, user ID, creation/activity times, absolute expiry, and optional revocation time. The browser stores the raw credential in an HttpOnly cookie: JavaScript cannot read it, but the browser sends it with credentialed requests. It is never returned in JSON or put in localStorage/sessionStorage.

The response contains only a safe profile, for example `{"id":"<UUID>","full_name":"Avery Demo"}`. The page can now show the workspace. On reload, `/auth/me` restores that state from the cookie. A failed session check shows login; a network/database failure shows retry instead of pretending the user is authenticated.

## API requests in plain language

All paths below include the `/api/v1` prefix. Examples contain placeholders, not reusable credentials. Browser code supplies cookies through `credentials: 'include'`; it must not manually construct a Cookie header.

| Request | Purpose | Result |
| --- | --- | --- |
| `GET /auth/csrf` | Obtain token for browser writes; create anonymous session when needed | Token JSON and possibly HttpOnly cookie |
| `POST /auth/login` | Exchange email/password for server session | Safe profile and fresh cookie |
| `GET /auth/me` | Restore signed-in identity | UUID/name, or 401 |
| `POST /auth/logout` | Revoke current session | 204 and cookie deletion |
| `PATCH /tickets/<UUID>/status` | Apply a permitted status transition | Updated ticket; actor recorded atomically |

```http
GET /api/v1/auth/csrf
Origin: http://127.0.0.1:5173

HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: opsiq_session=<opaque secret>; HttpOnly; SameSite=Lax; Path=/; Max-Age=600

{"csrf_token":"<token held only in memory>"}
```

```http
POST /api/v1/auth/login
Origin: http://127.0.0.1:5173
Content-Type: application/json
Cookie: opsiq_session=<browser-managed anonymous secret>
X-CSRF-Token: <bootstrap token>

{"email":"avery@example.test","password":"<securely entered password>"}
```

Login returns a new cookie and `{"id":"<UUID>","full_name":"Avery Demo"}`. Wrong password, unknown email, inactive account, and missing credentials all return the same safe 401 message. A 429 means the attempt window is exhausted; a 503 means authentication could not be checked. No raw database error is shown.

```http
GET /api/v1/auth/me
Cookie: opsiq_session=<browser-managed authenticated secret>

HTTP/1.1 200 OK
Cache-Control: no-store

{"id":"<UUID>","full_name":"Avery Demo"}
```

After login, discard the old CSRF token and retrieve `/auth/csrf` again. The new token belongs to the new session.

```http
PATCH /api/v1/tickets/<ticket UUID>/status
Origin: http://127.0.0.1:5173
Content-Type: application/json
Cookie: opsiq_session=<browser-managed authenticated secret>
X-CSRF-Token: <current session token>

{"status":"resolved"}
```

For this ticket write, the route dependency resolves the current active user. The service locks the ticket, validates the transition, changes its status, and inserts a history row using the dependency's user UUID. Both writes commit together. A client-provided actor is rejected. A disallowed transition returns 409 without a change/history row. Earlier anonymous history stays null; the API never guesses who made it.

```http
POST /api/v1/auth/logout
Origin: http://127.0.0.1:5173
Cookie: opsiq_session=<browser-managed authenticated secret>
X-CSRF-Token: <current session token>

HTTP/1.1 204 No Content
Set-Cookie: opsiq_session=...; Max-Age=0; HttpOnly; SameSite=Lax; Path=/
```

Logout revokes the server record before clearing the browser cookie. Merely deleting a cookie would leave a copied credential usable. React cancels pending queries and removes business caches, then returns to login. Session expiry follows the same cache-clearing path. A failed logout shows an error rather than claiming revocation succeeded.

## What each layer does

| File | Responsibility |
| --- | --- |
| `frontend/src/pages/login.tsx` | Accessible form, show/hide password, pending/error states |
| `frontend/src/auth/auth-provider.tsx` | Restore user, sign in/out, reconcile identity changes and clear caches |
| `frontend/src/auth/protected-route.tsx` | Keep workspace unmounted until auth is known |
| `frontend/src/auth/return-to.ts` | Accept only safe internal return destinations |
| `frontend/src/api/client.ts` | Send cookies, bootstrap CSRF, attach header, handle protected-route 401 |
| `backend/app/api/v1/auth.py` | Login/me/logout/CSRF HTTP contracts and cookie handling |
| `backend/app/api/auth_dependencies.py` | Validate active session, source origin and CSRF for protected writes |
| `backend/app/services/auth.py` | Session creation/rotation, throttle counters, password verification |
| `backend/app/core/passwords.py` | Argon2id hashing and verification |
| `backend/app/models/auth.py` | Credential, session, and throttle schema |
| `backend/app/manage_auth.py` | Trusted local provisioning/reset without password arguments |
| `backend/alembic/versions/0004_authentication.py` | New tables and actor rule; no historical rewrite |
| `backend/app/services/tickets.py` | Ticket rules and atomic authenticated history |

The three new tables have distinct jobs. `auth_credentials` links one password verifier to one organization user. `auth_sessions` lets the server expire or revoke individual browser sessions. `auth_throttles` counts recent attempts by hashed source-IP and account keys across API processes. Existing users are not automatically assigned passwords.

## CSRF, CORS, and cookie settings

CSRF is when another site tricks a browser into sending an unwanted request with its cookies. OpsIQ requires a session-bound token in a custom header and checks the request's Origin (or Referer origin when Origin is absent). The token is derived with standard HMAC-SHA-256 from the validated random cookie credential and a purpose-specific label. JavaScript learns only the derived value, not the HttpOnly credential. It remains stable across tabs within the same session and changes at login rotation.

CORS controls which browser origins may read API responses. OpsIQ permits credentialed requests only from exact configured origins; wildcard origins are rejected. CORS does not stop scripts outside browsers from calling an API, so server session validation is still essential.

Production cookies use the `__Host-` prefix, Secure, HttpOnly, SameSite=Lax, Path=/, and no Domain. Secure requires HTTPS; local development explicitly uses an unprefixed cookie over loopback HTTP. Both enforce idle (30-minute default) and absolute (8-hour default) timeouts on the server. The deployment must use same-site frontend/API hosting and correctly configured TLS/proxy boundaries.

## Create or reset a local account

Run in a normal interactive terminal, not this chat, and use synthetic profile data for the portfolio:

```powershell
Set-Location backend
uv sync --frozen
uv run --frozen alembic upgrade head
uv run --frozen python -m app.manage_auth provision
```

Enter email, and if creating a profile, name/department/reference role. Enter a unique password twice at the hidden prompts. Minimum 15 characters, maximum 128; spaces are preserved. No default password exists. The reference role is a label, not a grant of special permissions. Provisioning existing credentials fails to prevent accidental replacement.

For an intentional reset:

```powershell
uv run --frozen python -m app.manage_auth reset
```

Type the requested `RESET <email>` confirmation, then enter a new password securely. Reset revokes that user's sessions. Inactive profiles must be activated by the trusted organization administrator before provisioning; this slice adds no public user-management endpoint. Never send a password in chat, a command argument, environment file, or Git.

Start backend/frontend using README commands, with identical host spelling (`127.0.0.1` or `localhost`) for both URLs. Open `/login`, or open `/tickets` and let the route guard preserve that intended destination. No signup or forgotten-password link is shown because those workflows do not exist.

## Verification and limits

Run `powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1 check` from repository root. Supply `TEST_DATABASE_URL` for a migrated disposable PostgreSQL database. Integration tests never use SQLite. Migration tests create and drop their own random test databases, so the test role needs CREATEDB; use a dedicated disposable cluster, never a shared database. CI's PostgreSQL service is disposable and provides this capability.

Coverage includes anonymous access denial, cookie flags, wrong/inactive credentials, CSRF/origin failures, session rotation/expiry/revocation, rate limits, reset revocation, actor attribution, append-only history, preservation of old rows, guarded downgrade, login/restore/expiry UI, safe return paths, and cache clearing. [Verification evidence](../testing/verification.md) reports exactly which checks ran and which environment was used.

Downgrade is intentionally blocked after attributed history exists, because old code cannot represent authenticated actors. Even before then, downgrade removes credential/session tables. Use backups and disposable migration databases; do not rewrite audit history to make an old release run.

Remaining release work includes role-specific authorization, MFA, recovery/account lifecycle, trusted TLS/proxy deployment, broader abuse protection, security review, backups, and retention rules. Authentication alone does not make this application suitable for real employee/customer data or public production use.

## Glossary and references

- **Authentication:** proving who is signed in.
- **Authorization:** deciding what that identity may do; currently all active provisioned users share ticket access.
- **Password hash:** salted, deliberately costly verifier; not an encrypted recoverable password.
- **Session:** revocable server record associating a random browser credential with a user.
- **HttpOnly:** JavaScript cannot read the cookie; browser can still send it.
- **CSRF:** forged browser requests abusing automatically sent cookies.
- **CORS:** browser rules controlling cross-origin response access.
- **Migration:** reviewed change to database schema; it does not provision passwords automatically.

Security design references: [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), and [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). Argon2id follows password-storage guidance; opaque revocable cookies follow session guidance; token plus source-origin checks address forged requests. These choices still need deployment-specific security review.
