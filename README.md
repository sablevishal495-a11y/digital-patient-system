# Digital Patient Record System

One permanent ID and QR code for each patient, and a short, checked summary built from old papers.

**Status: Phase 1 of 7 (foundation).** Use made-up data only. Do not enter details of real patients.

## Start it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/). Nothing else.

1. Create `.env` with random secrets. This is needed only once.

   Windows:
   ```powershell
   powershell -ExecutionPolicy Bypass -File infra/scripts/setup.ps1
   ```
   Mac or Linux:
   ```sh
   bash infra/scripts/setup.sh
   ```
2. Start everything. The first start takes a few minutes, because it downloads and builds.
   ```powershell
   docker compose up --build -d --wait
   ```
3. Open <http://localhost:8080>.

Sample logins are in `.local/demo-credentials.txt`. The file is created on the first start and is never committed.

- **Doctors and administrators** also need a 6-digit code:
  ```powershell
  docker compose exec api python -m app.cli code doctor.sample
  ```
- **Patients** get a one-time code. It is written to `.local/otp-outbox.txt`, because no SMS service is connected.

| To do this | Run |
|---|---|
| Stop | `docker compose down` |
| Delete all sample data and start fresh | `docker compose down -v`, delete `.local/demo-credentials.*`, then start again |
| See what went wrong | `docker compose logs api` |
| Run every check | `bash infra/scripts/check.sh` (on Windows, in Git Bash) |
| Read the API docs | <http://localhost:8080/api/v1/docs> (development only) |
| Add the first real administrator | `docker compose run --rm migrate python -m app.cli create-user NAME --name "Full Name" --role admin` |

## Where things are

```
apps/api         FastAPI. app/core holds the shared rules, app/modules one folder per subject
apps/web         Next.js. src/app holds pages, src/features each screen, src/components shared parts
packages/i18n    All interface text in English, Hindi and Marathi
infra            Database roles, reverse proxy, setup and check scripts
tests/e2e        Browser tests
docs             Architecture, threat model, go-live checklist
```

Read next: [docs/SPECIFICATION.md](docs/SPECIFICATION.md), [DECISIONS.md](DECISIONS.md), [docs/architecture.md](docs/architecture.md), [docs/threat-model.md](docs/threat-model.md).

## When you change something

- **An API endpoint:** give it one access rule (`require("...")`, `SignedIn` or `public`), or the app will not start. Add it to the table in `apps/api/tests/test_permissions.py`. Then update the API description and the web types (the second command needs Node 24 and `npm ci`):
  ```sh
  docker compose --profile test run --rm --no-deps -v ./apps/api:/app -e APP_ENV=development api-tests python -m app.cli openapi openapi.json
  npm run types --workspace apps/web
  ```
- **A table:** add a migration, turn on row-level security, and grant `dprs_app` only what it needs. Tests fail if a table with a `hospital_id` has no policy.
- **Text on a screen:** add it to all three files in `packages/i18n`.
