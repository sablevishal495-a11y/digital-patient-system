# Architecture

One API with a clear module for each subject, and one web app. A background worker joins in Phase 4. There are no microservices.

```mermaid
flowchart LR
  B[Browser] -->|one address| P[Caddy proxy]
  P -->|pages| W[Next.js web app]
  P -->|/api| A[FastAPI]
  W -->|who is logged in?| A
  A -->|dprs_app role, row-level security| D[(PostgreSQL)]
  A -->|login steps, rate limits| R[(Redis)]
  M[migrate: runs once per start] -->|dprs_owner role| D
```

Only the proxy can be reached from outside, and only from this computer. The API, web app, database and Redis share a private network without internet access.

## How a request is checked

1. **Origin.** A change (`POST` and similar) must come from this website.
2. **Session.** The cookie holds a random token. The database holds only its hash.
3. **Hospital.** The token names the hospital. From then on, PostgreSQL shows only that hospital's rows, even if a query forgets its filter.
4. **CSRF token**, for changes.
5. **Idle time.** An unused staff screen locks. An unused patient session ends.
6. **Permission.** The *active* role must hold the permission. Everything not listed is refused, and refusals are recorded.
7. **Record.** From Phase 2, a second check decides whether this person may open this one patient.

Steps 2 to 6 are in `app/core/access.py`. Every endpoint must name its rule, or the app does not start. The table of permissions is `app/core/permissions.py`.

The web app also checks the role before it sends a page. That only makes the screens friendlier: the API is what protects the data.

## Rules for the code

- Each role gets its own response model. A forbidden field is never sent, not just hidden.
- An action and its audit record are saved in one transaction. If one fails, both fail.
- Data is saved before the answer is sent, so "saved" is always true.
- Errors have a code, a safe message and a request ID. The web app translates the code.
- Logs hold the route pattern, status and time. Never addresses, form contents or error texts.
- Nothing personal is kept in browser storage. Query results live in memory and are thrown away when a screen locks.
