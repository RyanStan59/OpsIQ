# Astra Prompt: OpsIQ Login and Authentication

Copy the prompt below into Astra with the OpsIQ repository open. It asks Astra to implement a real authentication slice, not only draw a login form, and to teach the API and request flow as it works.

---

## Prompt for Astra

You are a senior full-stack engineer and patient teacher. Implement a secure first-party login experience for OpsIQ in the existing repository. Explain the work in plain language as you go so I understand the design, the code, and how each API request works. Keep the repository's existing architecture and conventions. Do not replace working features with a new scaffold.

### Goal

Add a login page and server-backed authentication for the existing React application and FastAPI API. Protect business-data endpoints on the server. A React-only route guard is not security. Explain clearly that authentication answers "who is signed in?" and authorization answers "what may this person do?" Do not claim role-based permissions are complete unless you implement and test an explicit permission policy.

### Inspect first

Read the current code and relevant docs before editing. The following describes the current foundation; verify it before relying on it:

- Frontend: React, TypeScript, React Router, TanStack Query. `frontend/src/routes/app-routes.tsx` nests workspace pages under `AppLayout`. `frontend/src/api/client.ts` currently makes fetch requests without cookies or CSRF handling.
- Backend: FastAPI routes under `/api/v1`; `backend/app/api/v1/router.py` includes health and ticket routes. Ticket routes currently have no authentication dependency. Health endpoints should remain public for liveness/readiness.
- `User` in `backend/app/models/organization.py` is an organization/person record with email, role, department, and active status. It has no password or login fields. `Role` is reference data only; it does not currently enforce permissions.
- Ticket history in `backend/app/models/ticket.py` currently has a database constraint requiring `actor_user_id` to be null. Ticket services explicitly write null actors. A migration must change that contract for new authenticated changes while preserving old history rows whose actor is null.
- `backend/app/main.py` currently disables credentialed CORS and allows only a small set of request headers/methods. Cookie authentication requires careful, exact-origin CORS and CSRF handling.
- `docs/architecture/system-architecture.md`, `docs/requirements/feature-roadmap.md`, and the API/requirements docs describe authentication as future work. `docs/requirements/project-overview.md` contains older statements that ticket assignment/lifecycle are not implemented; reconcile stale statements when documenting the new state.
- Tests use pytest and PostgreSQL integration tests. GitHub Actions runs the frontend checks and backend PostgreSQL/migration checks. Follow the current scripts and lockfiles.

First give me a short baseline explanation and a phased plan: what is missing, what files and database tables you expect to touch, the proposed API, security choices, and how we will test it. Then proceed through the work in small milestones and report what changed after each. If code inspection reveals a conflict with these assumptions, explain it and adapt instead of forcing this plan onto the code.

### Security and scope

1. Use a browser-appropriate, server-managed session design. Prefer opaque random session credentials in an HttpOnly cookie and server-side session records over bearer tokens in `localStorage`. Do not invent custom cryptography. Use a maintained password-hashing implementation with Argon2id (or explain a justified, current alternative). Never store or log plaintext passwords, session secrets, or CSRF tokens.
2. Store authentication credentials separately from the organization profile unless code inspection demonstrates a better existing pattern. Link credentials to `User`; never return password hashes or session identifiers in JSON. Store only a one-way digest of random session secrets in the database.
3. Set production session cookies with `Secure`, `HttpOnly`, `SameSite=Lax` or stricter, `Path=/`, and no broad `Domain`. Use server-enforced idle and absolute expirations, rotate the session on successful login, and revoke it on logout. Make development behavior explicit; do not weaken production settings to make local HTTP work.
4. Protect cookie-authenticated state changes from CSRF. Use a well-understood CSRF-token pattern and origin checks, and explain the exact browser/API exchange. `SameSite` and CORS alone are not authorization or complete CSRF protection. Permit credentials only for the exact configured frontend origins; never combine credentialed CORS with wildcard origins.
5. Require a valid session and active user for every ticket/business-data endpoint, including list, detail, assignee lookup, ticket creation, assignment, status, and history. Keep health endpoints public. Fail closed if authentication state cannot be validated. An inactive user must not log in or continue using existing sessions.
6. For this first slice, either implement a small explicit authorization matrix or document that all provisioned active users share the current ticket capabilities. Never infer permissions from arbitrary role names. Do not claim complete multi-user access control if role-specific checks are deferred.
7. Do not add public signup, social login, email-based password reset, or "remember me" unless the repository already has the supporting product/security infrastructure. Do not show dead links. Provide a documented, secure administrator/bootstrap path instead: no default password, no password in command-line arguments, prompt securely, and make accidental credential replacement difficult.
8. Apply sensible login abuse controls and return a generic invalid-credentials response that does not reveal whether an email exists or an account is inactive. Log useful authentication events without credentials, tokens, or sensitive request bodies.
9. Do not deploy, publish, change repository visibility, commit, or push. Work only in this checkout and report any production-readiness gaps honestly.

### Data and API design

Inspect current models and migrations, then propose the smallest compatible schema. A likely design is a one-to-one credential record linked to `users`, plus a server-side session table containing a session-token digest, user ID, creation/last-activity/expiry timestamps, and revocation state. Adjust names/fields to fit local patterns. Keep migrations reversible where practical and do not delete or rewrite existing organization, ticket, or history data.

Document and implement a small API contract under `/api/v1/auth`. Expected operations:

| Method and path | Purpose | Expected behavior |
| --- | --- | --- |
| `POST /auth/login` | Verify email and password | Set the session cookie; return only safe current-user fields; generic `401` on bad credentials |
| `GET /auth/me` | Restore browser auth state | Return safe current-user fields for a valid session; `401` otherwise |
| `POST /auth/logout` | End the current session | Verify CSRF protection, revoke the server session, clear the cookie, return no secrets |
| CSRF bootstrap/read operation, if needed by the chosen pattern | Let the browser send a CSRF token on unsafe requests | Explain where token is held and how it is checked; never put the session secret in this response |

Use the project's existing safe error envelope and document status codes, request/response examples, cookie behavior, and CSRF behavior. Keep `/api/v1/health` and `/api/v1/health/db` available without login. Add a FastAPI dependency for the current active user and use it on every protected ticket route; do not rely on hiding links in React.

For ticket changes, pass the authenticated user's ID into the service layer and write it as `actor_user_id`. Change the database constraint that currently forces null actors. Historical rows must stay null; never backfill an invented person. Keep the FK and append-only history protections. Test migration upgrade/downgrade behavior with synthetic PostgreSQL data.

### Login page and browser behavior

- Add `/login` outside the authenticated `AppLayout`. Keep existing workspace routes behind an auth-loading/protected route boundary.
- Match OpsIQ's existing restrained visual system: green brand mark, clear "Sign in to OpsIQ" heading, accessible work-email and password fields, password show/hide control, one primary submit button, and compact error/loading states. Responsive desktop/mobile layout; no marketing claims, gradient blobs, public signup, or nonfunctional forgot-password link.
- Use appropriate browser autocomplete values, visible labels, keyboard support, focus states, and screen-reader announcements. Keep invalid-credential copy generic. Distinguish a rejected login from an unavailable API without displaying raw server errors.
- On startup, call `/auth/me` before rendering protected pages. Show a stable loading state; do not flash protected content or fire ticket requests before auth resolves.
- After login, return to the intended internal route only. Validate any `returnTo` value to prevent open redirects. Without one, navigate to the dashboard.
- Add an actual sign-out action in the workspace header/user menu. On logout or session expiry, clear TanStack Query user/business caches so one user's data cannot remain visible after another signs in.
- Configure the shared API client to send cookies and the chosen CSRF header. Centralize `401` handling without creating redirect loops on login or health routes. Never put credentials/session tokens in `localStorage` or `sessionStorage`.
- Preserve the fictional Northstar workspace label. Add a separate current-user menu/button showing the signed-in user's safe display name or initials. Do not expose unnecessary email, role, or department fields.

### Teach me while building

Before editing, show this request journey in simple words and update it to match the design you choose:

```text
Browser login form
  -> POST /api/v1/auth/login with email and password
  -> FastAPI validates input and verifies the stored password hash
  -> API creates a server-side session and sends an HttpOnly session cookie
  -> Browser calls GET /api/v1/auth/me with that cookie
  -> FastAPI validates the session and active user before returning safe profile data
  -> Browser opens the workspace
  -> Each ticket API request sends the cookie; protected FastAPI routes resolve the user
  -> Ticket writes put that user's ID in new history records
  -> POST /api/v1/auth/logout revokes the DB session and clears the cookie
```

At each milestone, explain:

- What changed, in which files, and why.
- One real request from browser to route to dependency/service/database and back, including an example request and sanitized response.
- What each new table, migration, dependency, cookie, CORS setting, and CSRF check does.
- The difference between authentication, authorization, a password hash, a session cookie, CSRF, and CORS. Define each term the first time you use it.
- Which tests prove the behavior and any test/environment limitations.

At the end, create `docs/learning/authentication-walkthrough.md` for a beginner. Include a request-sequence diagram, API table, example login/me/ticket-write/logout requests, file map, database explanation, how React route protection differs from API protection, how the session cookie and CSRF check work, how ticket history gets its actor, how to create/reset a local account safely, how to run tests, and what remains unsafe or unimplemented. Include a short glossary. Do not merely paste code; explain why each layer exists.

### Milestones

1. **Baseline and design:** inspect the repo; present flow, API table, schema proposal, authorization scope, and test plan.
2. **Backend foundation:** password hashing, credential/session models and Alembic migration, settings, login/me/logout services and routes, secure cookie handling, CSRF/Origin checks, abuse controls, and secure local bootstrap. Keep health routes public.
3. **Protect current business APIs:** add current-user dependencies to all ticket routes; set actor IDs on assignment/status history; migrate the null-only constraint without changing old rows; update OpenAPI docs.
4. **Frontend experience:** auth state/provider, `/login`, protected routes, credentialed API client, CSRF header, return path, sign out, expired-session behavior, and cache clearing.
5. **Verification and teaching docs:** run formatting, lint, type checks, frontend tests, backend unit/integration tests, Alembic parity and round-trip checks, then production frontend build. Update README, architecture, roadmap, project overview, test strategy, and API docs so they describe actual behavior. Finish the walkthrough and explain remaining release gates.

### Acceptance checks

- Anonymous requests to all ticket endpoints return a safe `401`; public health endpoints still work.
- Correct credentials create a fresh session; wrong email/password and inactive account return indistinguishable safe errors.
- Password hashes are salted and verified with the selected adaptive password hasher; no plaintext credential is persisted or logged.
- Session cookie has the intended attributes; server rejects expired, revoked, unknown, and inactive-user sessions. Logout revokes server state, not only the browser cookie.
- CSRF-protected writes reject missing/invalid tokens and disallowed origins; valid authenticated ticket writes succeed.
- React restores auth on refresh, protects deep links, returns to safe internal `returnTo`, handles network/401 states, and clears cached data on logout.
- New assignment/status history has the authenticated actor. Existing null-actor rows remain null and readable. Append-only database protections continue to pass.
- No credentials or tokens in application logs, errors, frontend storage, screenshots, fixtures, or committed environment files.
- CI runs the full PostgreSQL integration suite and migration checks. If local Docker/PostgreSQL is unavailable, report skipped local integration tests separately; do not imply they passed locally.
- No commit, push, deployment, repository visibility change, or fabricated business metric.

### Reference material

Use these primary references for security choices; explain how each applies to this repo instead of copying examples blindly:

- OWASP [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- OWASP [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- OWASP [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- FastAPI [Security documentation](https://fastapi.tiangolo.com/tutorial/security/)

When finished, report the exact checks run, results, migration head, changed files, local account setup command, and any remaining limitations. Then walk me through one login request and one protected ticket update from the browser to PostgreSQL in plain English.

---
