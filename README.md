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

Milestone 2 is complete: **Naukri** is live, alongside the built-in **Demo
(sample data)** platform. Remaining portals report `implemented: false` and are
skipped cleanly with an `unavailable` note, so selecting them is harmless.

The interface is dark-only, uses square edges, and has no animation. Result
filtering happens on stored data: experience and salary ranges (with an
"include unknown values" option), work mode, employment type, posted window,
company/location text, minimum match score, has-description, new-only, portal,
status, and sort. The same filters drive the list, its totals, and CSV export,
so filtering never triggers a re-scrape.

| Milestone | Scope | Status |
| --- | --- | --- |
| M0 | Repository scaffold, tooling, database, migrations | Done |
| M1 | Core pipeline, SSE progress, full UI, demo adapter | Done |
| M2 | Naukri adapter (search feed, dates, JD snippets) | Done |
| M3 | Indeed, Wellfound, Hirist, Glassdoor, Instahyre, Cutshort | Next |
| M4 | LinkedIn adapter + manual login/session UX | Planned |
| M5 | Scheduling, maintenance, polish | Planned |

Naukri needs no login. The adapter opens a real Firefox window (headed by
default), lets the Naukri page generate its own session token, and reads the
public search feed the page requests. It does not sign in, store credentials,
or bypass CAPTCHAs.

## Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query +
  Virtual, Zustand, DOMPurify.
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, SQLite in
  WAL mode.
- **Scraping:** Playwright with Firefox, headed by default.

## Quick start

Requirements: Python 3.12+, Node 20+, SQLite 3.35+.

```bash
make setup     # create backend/.venv, install Python + Node deps
make browsers  # install the Playwright Firefox build (once)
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

## Run a search

1. **Naukri** is selected by default. Enter keywords such as `devops, sre`.
2. Pick a date range (7 days works well) and press **Find jobs**.
3. A Firefox window opens and Naukri loads the public search page. Progress
   streams per portal; the first run may take a minute for three keywords.
4. Open a result to read the JD snippet, save the job, mark it applied, or add
   a private note.
5. Refine the list in place with **Filters** (experience, salary, work mode,
   posted window, score, and more). The **CSV** button exports exactly what the
   filters currently match.

For an offline, deterministic walkthrough, select **Demo (sample data)**. It
generates 24 sample jobs with mixed dates, locations, and descriptions and
never touches the network.

If Naukri shows a CAPTCHA, open naukri.com in your own browser, complete the
check yourself, then retry the search. TalentLink does not solve or bypass
CAPTCHAs.

## How a search flows

1. `POST /api/searches` validates the request, stores the search plus one
   `platform_runs` row per portal, and hands it to the in-process run manager.
2. Each adapter is called with `SearchParams` and returns `RawJob` records.
   Naukri builds one SEO search URL per keyword (with its freshness bucket),
   lets the real page request its own JSON feed, then pages that feed through
   the page's session.
3. Ingest normalises fields, canonicalises URLs, parses relative dates with a
   confidence level, applies title/company/skill/recency filters, scores each
   job, and upserts it. Jobs are deduped by canonical URL and a stable
   `dedupe_key`.
4. Results are written to SQLite. The SSE endpoint
   (`/api/searches/{id}/events`) sends a snapshot first, then spec-shaped
   events, with a 15-second heartbeat; the UI also polls as a fallback.
5. The UI lists ranked results and shows the description included in the
   listing; the full posting opens on the portal.

Run lifecycle statuses: `queued → running → done | partial | failed | cancelled`.
Interrupted runs are reconciled to `failed` on startup.

## Repository layout

```
backend/
  app/
    api/            FastAPI routers (searches, jobs, platforms, sessions, settings, export)
    scrapers/       adapter protocol, registry, browser manager, Naukri + demo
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
make browsers     # install the Playwright Firefox build (once)
```

Useful direct commands:

```bash
backend/.venv/bin/pytest
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
cd frontend && npm run build && npm test

# Exercise an adapter without touching the database (window opens unless
# --headless is passed).
cd backend && .venv/bin/python -m app.cli scrape naukri devops sre \
  --location India --days 7 --max-jobs 20 --exp-min 3 --exp-max 6 --headless
```

## Configuration

Copy `.env.example` to `.env` at the repository root to override defaults.
Notable settings: `DATA_DIR`, `TIMEZONE`, `HEADLESS` (default `false`),
`MAX_PLATFORM_CONCURRENCY`, navigation/JD delays, `LOG_LEVEL`,
`DEMO_PLATFORM`, and `ENABLE_BROWSER_ADAPTERS` (set `false` for offline tests
with no Playwright browser).

## Privacy and safety

- Bind address defaults to `127.0.0.1`; CORS allows only the local Vite dev
  origins.
- Session/profile data stays in `data/` (gitignored).
- Naukri is scraped from its public search feed without an account. There is
  no CAPTCHA bypass and no credential storage. If a challenge appears, clear it
  yourself at naukri.com and retry.
- External job links open with `rel="noopener noreferrer"`; scraped HTML is
  sanitised with DOMPurify before rendering.
- Every outbound link goes to the canonical posting. TalentLink never submits
  an application.

## Tests

- Backend: 71 pytest cases covering date parsing, canonicalisation, scoring,
  ingest/dedupe, Naukri URL/response parsing, adapter pagination/dedupe/caps,
  the run manager, and an end-to-end API + SSE test using the demo adapter.
- Frontend: Vitest suite for form parameter building/validation and
  formatting helpers.

## License

Private, local-use project. Add a license before distributing.
