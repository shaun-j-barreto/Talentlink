# TalentLink — local job finder

TalentLink is a **local-only** job discovery app. It scans the portals you pick,
normalises and dedupes the listings, ranks them against your search, and shows
them in a fast single-page UI with the original job description and a link to
the canonical posting.

**It never applies to jobs, fills forms, or uploads a resume.** There is no
apply/autofill code anywhere in this repository, by design.

Everything runs on your machine:

- API binds to `127.0.0.1` only.
- SQLite database and browser profiles live under `data/`.
- No telemetry, no hosted service, no accounts.

## Status

Milestone 1 is complete: the full vertical slice runs end to end against a
built-in **Demo (sample data)** platform.

| Milestone | Scope | Status |
| --- | --- | --- |
| M0 | Repository scaffold, tooling, database, migrations | Done |
| M1 | Core pipeline, SSE progress, full UI, demo adapter | Done |
| M2 | Naukri adapter | Next |
| M3 | Indeed, Wellfound, Hirist, Glassdoor, Instahyre, Cutshort | Planned |
| M4 | LinkedIn adapter + manual login/session UX | Planned |
| M5 | Scheduling, maintenance, polish | Planned |

Real portals currently report `implemented: false` and are skipped cleanly
with an `unavailable` note, so selecting them is harmless.

## Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query +
  Virtual, Zustand, DOMPurify.
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, SQLite in
  WAL mode.
- **Scraping (M2+):** Playwright with Firefox, headed by default.

## Quick start

Requirements: Python 3.12+, Node 20+, SQLite 3.35+.

```bash
make setup     # create backend/.venv, install Python + Node deps
make db        # apply Alembic migrations to data/jobs.db
make build     # build the frontend into frontend/dist
make run       # serve API + built UI on http://127.0.0.1:8000
```

During development, run the API and Vite separately (Vite proxies `/api`):

```bash
make dev-api      # uvicorn --reload on 127.0.0.1:8000
make dev-web      # vite on 127.0.0.1:5173
```

Open <http://127.0.0.1:8000> (production build) or
<http://127.0.0.1:5173> (dev server). API docs are at `/api/docs`.

## Try the demo

1. Leave the default **Demo** portal selected.
2. Enter keywords such as `devops, sre`.
3. Pick a date range (7 days works well) and press **Find jobs**.
4. Watch per-portal progress stream in, then open a result to read the JD,
   save it, or add a private note.
5. Export the filtered list with the **CSV** button.

The demo adapter generates 24 deterministic sample jobs with mixed dates,
locations, and descriptions.

## How a search flows

1. `POST /api/searches` validates the request, stores the search plus one
   `platform_runs` row per portal, and hands it to the in-process run manager.
2. Each adapter is called with `SearchParams` and returns `RawJob` records.
3. Ingest normalises fields, canonicalises URLs, parses relative dates with a
   confidence level, applies title/company/skill/recency filters, scores each
   job, and upserts it. Jobs are deduped by canonical URL and a stable
   `dedupe_key`.
4. Results are written to SQLite. The SSE endpoint
   (`/api/searches/{id}/events`) sends a snapshot first, then spec-shaped
   events, with a 15-second heartbeat; the UI also polls as a fallback.
5. The UI lists ranked results, lazily loading descriptions on demand.

Run lifecycle statuses: `queued → running → done | partial | failed | cancelled`.
Interrupted runs are reconciled to `failed` on startup.

## Repository layout

```
backend/
  app/
    api/            FastAPI routers (searches, jobs, platforms, sessions, settings, export)
    scrapers/       adapter protocol + registry + demo adapter
    services/       orchestrator, ingest, scoring, dates, canonical, query, SSE broker
    models.py       SQLAlchemy schema
    schemas.py      Pydantic API contract
  migrations/       Alembic environment + versions
  tests/            unit + integration tests
frontend/
  src/
    api/            typed client, TanStack Query hooks, SSE hook
    components/     dashboard, search form, results, job detail, settings
    lib/            formatting + platform styling
data/               SQLite DB, logs, browser profiles/sessions (gitignored)
```

## Commands

```bash
make setup        # install dependencies
make db           # run migrations
make build        # type-check + build frontend
make test         # pytest + vitest
make run          # serve production build
make dev-api      # API with reload
make dev-web      # Vite dev server
make check        # print DB path, tables, row counts
make platforms    # list supported platforms
make login P=linkedin   # manual login (arrives with M4)
make browsers     # install the Playwright Firefox build (M2+)
```

Useful direct commands:

```bash
backend/.venv/bin/pytest
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
cd frontend && npm run build && npm test
```

## Configuration

Copy `.env.example` to `.env` at the repository root to override defaults.
Notable settings: `DATA_DIR`, `TIMEZONE`, `HEADLESS` (default `false`),
`MAX_PLATFORM_CONCURRENCY`, navigation/JD delays, `LOG_LEVEL`, and
`DEMO_PLATFORM`.

## Privacy and safety

- Bind address defaults to `127.0.0.1`; CORS allows only the local Vite dev
  origins.
- Session/profile data stays in `data/` (gitignored).
- Only manual logins are supported; there is no CAPTCHA bypass and no
  credential storage. Passwords are typed by you into a real browser window.
- External job links open with `rel="noopener noreferrer"`; scraped HTML is
  sanitised with DOMPurify before rendering.
- Every outbound link goes to the canonical posting. TalentLink never submits
  an application.

## Tests

- Backend: 44 pytest cases covering date parsing, canonicalisation, scoring,
  ingest/dedupe, the run manager, and an end-to-end API + SSE test using the
  demo adapter.
- Frontend: Vitest suite for form parameter building/validation and
  formatting helpers.

## License

Private, local-use project. Add a license before distributing.
