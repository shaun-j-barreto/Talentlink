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

Milestone 4 is complete. Five real portals are live — **Naukri**, **Hirist**,
**LinkedIn**, **Indeed**, and **Wellfound** — alongside the built-in **Demo
(sample data)** platform. Glassdoor, Instahyre, and Cutshort are deliberately
deferred and report `implemented: false`, so selecting them is harmless: they
are skipped with an `unavailable` note.

The interface is dark-only, uses square edges, and has no animation. Result
filtering happens on stored data: experience and salary ranges (each with its
own "include unknown" option), work mode, employment type, posted window,
posting-date confidence, company/location text, minimum match score,
has-description, new-only, portal, status, apply type, liveness, risk, and
sort. Multi-select filters accept more than one portal, status, work mode, or
employment type. The same filters drive the list, its totals, and CSV export,
so filtering never triggers a re-scrape.

Listings are deduped across portals: the same role found on Naukri and
LinkedIn becomes one result with both source links. Every run records why jobs
were dropped (location, recency, score, skills, and so on), so a thin result
list is explainable instead of mysterious. Each job also carries heuristic
risk signals and a company-confidence panel; these are evidence, never a
"fake company" verdict.

Every job you mark **Applied** becomes an entry in the global **Applied** tab,
with its own primary posting URL, stage, follow-up date, contact, notes, and a
snapshot of the JD — no re-scraping needed.

| Milestone | Scope | Status |
| --- | --- | --- |
| M0 | Repository scaffold, tooling, database, migrations | Done |
| M1 | Core pipeline, SSE progress, full UI, demo adapter | Done |
| M2 | Naukri adapter (search feed, dates, JD snippets) | Done |
| M3 | Hirist, Indeed, Wellfound adapters; Glassdoor/Instahyre/Cutshort deferred | Done |
| M4 | LinkedIn adapter, manual login/session UX, applied tracker | Done |
| M5 | Scheduling, maintenance, polish | Planned |

## Portals

| Portal | Access | Notes |
| --- | --- | --- |
| Naukri | Public search feed, no login | Opens a real Firefox window so the page can mint its own session token. |
| Hirist | Public JSON search + SSR detail | Full JDs come from Hirist's own detail API; recency/location are filtered locally. |
| LinkedIn | Guest feed; optional saved session | The guest feed is rate-limited aggressively. Requests are paced and a 429 stops the run with a clear message instead of retrying. JDs may be skipped when throttled. Sign in once for a saved session. |
| Indeed | Public search via Firefox | Parses the inline results payload, with a DOM fallback. Posted dates and full JDs are included. |
| Wellfound | Public `/role/r/<slug>` pages | Reads the `__NEXT_DATA__` listing/startup state and schema.org JD on detail pages. |
| Demo | Bundled sample data | Deterministic 24-job walkthrough; never touches the network. |

No adapter signs in on your behalf, stores credentials, solves CAPTCHAs, or
submits an application.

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
make browsers  # install the Playwright Firefox + Chromium builds (once)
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

1. Pick your portals — **Naukri** is selected by default; Hirist, LinkedIn,
   Indeed, and Wellfound can be added.
2. Enter keywords such as `devops, sre`, choose a date range (7 days works
   well), and press **Find jobs**.
3. Progress streams per portal; browser-backed portals may open a Firefox
   window and the first run can take a minute per keyword.
4. Open a result to read the JD, save the job, mark it applied, or add a
   private note.
5. Refine the list in place with **Filters** (experience, salary, work mode,
   posted window, score, and more). The **CSV** button exports exactly what the
   filters currently match.

### Search area vs selected locations

The search form has two location fields:

- **Search area** is sent to the portals (default `India`).
- **Only in these locations** is an optional local filter. Enter
  `Bangalore, Delhi, Mumbai` and only jobs matching one of those places are
  kept.

Matching is case-insensitive and token-based, with common aliases:
Bangalore/Bengaluru/BLR, Mumbai/Bombay/Navi Mumbai/Thane, Delhi/New Delhi/NCR/
Gurugram/Noida, and similar. State names such as `Karnataka` or `Maharashtra`
work when the listing includes them.

The result **Locations** filter accepts the same comma-separated list, so you can
narrow stored results without re-scraping. A remote job whose location does not
name one of the selected places is not matched; use the work-mode filter for
remote-only listings.

Because portals are queried for the whole search area, their per-portal result
caps still apply. Selecting many cities can therefore return fewer rows than
expected; the local filter is applied after the portal returns its results.

For an offline, deterministic walkthrough, select **Demo (sample data)**. It
generates 24 sample jobs with mixed dates, locations, and descriptions and
never touches the network.

### If a portal blocks the run

Each browser-backed portal fails on its own, leaving the other portals' results
intact. If you see a CAPTCHA, bot check, or rate-limit message, open that portal
in your own browser, clear the check yourself, and retry later. TalentLink never
solves or bypasses a challenge. LinkedIn in particular throttles its guest feed;
pacing helps, but waiting or signing in once is the reliable fix.

## Manual login and sessions

LinkedIn works from its public guest feed, but a saved sign-in raises the
limits and makes job descriptions reliable. The other portals work without an
account too; signing in there is optional and can improve limits or content.

The **Portal sessions** panel appears on the start screen and in Settings. It
lists every implemented portal and its current state:

- **Signed in** — a session is saved and its auth cookie has not expired.
- **Session saved · not verified** — state is saved, but the portal does not
  expose a cookie TalentLink can check.
- **Session expired** or **Sign-in failed** — sign in again.
- **Not signed in** — the public adapter still works.

Each row has **Sign in / Refresh sign-in**, **Import**, and **Clear**. While the
login window is open, the row shows **Save session** and **Cancel**:

- A normal **Chromium** window opens (configurable with `LOGIN_BROWSER`; see
  Configuration). Sign in **yourself**.
- For LinkedIn, the session saves automatically as soon as its `li_at` cookie
  appears. For portals without a known auth cookie, press **Save session** after
  you finish signing in.
- The resulting browser state is written to `data/sessions/<platform>.json`
  (plus a small `.meta.json` marker) and the window closes. Nothing else about
  the sign-in is captured.
- **Clear** deletes the saved state so the next request is anonymous again.

Saved sessions are reused automatically by every future search; the panel is
for visibility and control, not a per-run prompt. No password, OTP, or
credential ever reaches TalentLink. The window is headed by design: there is no
headless login path.

### Import a session from Brave

Some portals block automated sign-in: Google shows “This browser or app may not
be secure”, and Indeed may return a CAPTCHA followed by “Something went wrong”.
Sign in in your normal browser and import that session instead.

1. Sign in to the portal in **Brave** — Google or email/password both work
   there.
2. Open **Cookie-Editor** on the portal page, then **Export → JSON**.
3. In TalentLink, open **Portal sessions** and press **Import** on that portal.
4. Paste the JSON (or choose the exported file) and press **Import session**.

The importer accepts a Cookie-Editor JSON array or a Playwright storage-state
object. It keeps only cookies for the portal’s own domain (`indeed.com`,
`linkedin.com`, and so on), writes them atomically to
`data/sessions/<platform>.json` with owner-only permissions, and records the
import in the metadata file. Import is refused while a login window is open.

A cookie export contains live session tokens: anyone with the JSON can access
that account. It never leaves this machine, only the selected portal’s cookies
are kept, and **Clear** removes the imported session.

## Applied tracker

The **Applied** tab is global: it is not tied to a search, and it keeps working
after a search is deleted.

- Marking a search result as **Applied** creates a tracker entry automatically,
  snapping its title, company, platform, primary URL, location, salary, work
  mode, employment type, experience, and JD.
- **Add application** records a job you found elsewhere. Manual entries never
  create `Job` rows.
- Each entry has one primary posting URL (canonicalised, so tracking parameters
  collapse to the same posting). Adding a URL that already exists is rejected.
- Stages: `applied → screening → interview → offer | rejected | withdrawn`.
  Optional follow-up date, contact, and private notes.
- The summary strip counts total, active, follow-ups due, and offers; filters
  cover text, stage, platform, applied-date range, due-only, and sort.
- **CSV** exports the current tracker view. The export includes the JD, so it is
  a complete backup.
- Deleting a linked entry resets the original job's status to `saved`; the job
  itself is never deleted.

## How a search flows

1. `POST /api/searches` validates the request, stores the search plus one
   `platform_runs` row per portal, and hands it to the in-process run manager.
2. Each adapter is called with `SearchParams` and returns `RawJob` records.
   Hirist queries its public JSON API; LinkedIn pages the guest feed and paces
   itself; Indeed reads its inline results payload from headless Firefox;
   Wellfound parses `__NEXT_DATA__`; Naukri lets the real page request its own
   feed.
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

### Dedupe, sources, and diagnostics

- New jobs are matched by canonical URL, then platform/external ID, then a
  conservative cross-portal fuzzy match (same company, similar title, compatible
  location). A match does not create a second job; it adds a `job_sources` row
  and merges missing fields.
- Existing duplicates can be merged with `make dedupe --apply` (or the
  underlying `python -m app.cli dedupe --apply`). Merges are soft: the duplicate
  keeps a `merged_into_id` pointer, so they are reversible.
- Every run stores per-portal diagnostics such as `recency_window`,
  `location`, `skills_all`, `score`, `experience`, and keyword truncation.
  The run panel shows these counts.
- `make reindex` recomputes normalised fields, risk flags, company links, and
  the SQLite FTS5 search index. It is safe to run repeatedly.

### Risk signals and company confidence

Listings are scanned deterministically for common scam patterns (upfront fees,
security deposits, bank details, Aadhaar/PAN requests, free email, URL
shorteners, WhatsApp/Telegram-only contact, "no interview", and unrealistic
urgency). Staffing/consultancy names are flagged separately. These flags drive
the `risk_level` filter and the risk badge on a result.

The company panel combines local signals (how many portals list the company,
how many listings were seen, whether descriptions are present, agency/risk
flags) with optional cached domain checks (website reachability and RDAP
registration age). It shows a confidence band and reasons, plus links to
LinkedIn, AmbitionBox, Glassdoor, and MCA. You can mark a company **verified**
or **blocked**; blocked companies can be filtered out, and a verified verdict
raises the confidence score. **It never labels a company fake**: these are
heuristics and links, not proof. Review profiles and legal registries are
deliberately link-outs rather than scrapers.

## Salary and experience extraction

Portals often put experience and pay in the description instead of separate
fields. Ingest now handles both:

1. Structured portal fields are used first and marked `structured`.
2. If a range is missing, a deterministic parser reads the job description and
   marks the result `jd`.
3. Structured values are never overwritten by description guesses.
4. When nothing is confident, the job stays unknown instead of being dropped.

The parser is deliberately conservative:

- Experience must appear with real context (`experience`, `requirements`,
  `must have`, a relevant heading, and so on). Company age, team size, notice
  periods, and contract durations are ignored.
- Salary must have salary/CTC/compensation context or an explicit annual/monthly
  period. Budgets, funding, revenue, and project costs are ignored.
- LPA, lakhs, annual rupee amounts, monthly rupee amounts (`₹80,000 per month`),
  and `30k–50k per month` are converted to annual LPA ranges.

Unknown values remain visible when **Include jobs with unknown experience,
salary, or date** is ticked. Job detail shows a small “from JD” note when a value
was inferred.

For jobs stored before extraction was added, run:

```bash
make enrich
```

It only fills missing ranges, leaves structured values alone, and is safe to run
again. New searches extract automatically.

## Repository layout

```
backend/
  app/
    api/            FastAPI routers (searches, jobs, applications, platforms, sessions, settings, export)
    scrapers/       adapter protocol, registry, browser manager, common helpers,
                    Naukri + Hirist + LinkedIn + Indeed + Wellfound + demo
    services/       orchestrator, ingest, scoring, dates, canonical, query, SSE broker,
                    applications, login, JD extraction, dedupe, company, risk,
                    liveness, FTS index
    models.py       SQLAlchemy schema
    schemas.py      Pydantic API contract
  migrations/       Alembic environment + versions
  tests/            unit + integration tests
frontend/
  src/
    api/            typed client, TanStack Query hooks, SSE hook
    components/     dashboard, search form, results, job detail, applied tracker, settings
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
make enrich       # re-parse stored JDs for salary and experience
make reindex      # recompute normalised fields, risk flags, and FTS index
make dedupe       # report cross-portal duplicates (dry run)
make dedupe-apply # merge cross-portal duplicates
make companies    # refresh cached company signals (local only)
make platforms    # list supported platforms
make login P=linkedin   # open a headed browser window for manual sign-in
make browsers     # install the Playwright Firefox + Chromium builds (once)
```

Useful direct commands:

```bash
backend/.venv/bin/pytest
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
cd frontend && npm run build && npm test

# Exercise an adapter without touching the database (window opens unless
# --headless is passed).
cd backend && .venv/bin/python -m app.cli scrape linkedin devops \
  --location India --days 7 --max-jobs 20 --exp-min 3 --exp-max 6 --headless
```

## Configuration

Copy `.env.example` to `.env` at the repository root to override defaults.
Notable settings: `DATA_DIR`, `TIMEZONE`, `HEADLESS` (default `false`),
`LOGIN_BROWSER` (`chromium` by default; `chrome` uses system Google Chrome and
falls back to Chromium; `firefox` keeps the old automation build),
`MAX_PLATFORM_CONCURRENCY`, navigation/JD delays, `LOG_LEVEL`,
`DEMO_PLATFORM`, and `ENABLE_BROWSER_ADAPTERS` (set `false` for offline tests
with no Playwright browser).

The scraping adapters keep using the Playwright Firefox build. Only the
interactive sign-in window uses Chromium, because the Firefox automation build
identifies itself as Nightly and portals are more likely to distrust it.

## Privacy and safety

- Bind address defaults to `127.0.0.1`; CORS allows only the local Vite dev
  origins.
- Session/profile data stays in `data/` (gitignored). Saved sessions are plain
  Playwright storage-state files — treat `data/sessions/` like a cookie jar.
- Nothing signs in automatically. Manual login watches for the platform's
  session cookie; passwords and OTPs stay in the sign-in window and are never
  read or stored. There is no CAPTCHA bypass.
- External job links open with `rel="noopener noreferrer"`; scraped HTML is
  sanitised with DOMPurify before rendering.
- Every outbound link goes to the canonical posting. TalentLink never submits
  an application.
- Posting liveness checks and company-domain checks make an outbound request
  only when you ask for them. They send the posting/company URL, never your
  notes, saved session, or other personal data. Results are cached locally.

## Tests

- Backend: 230+ pytest cases covering date parsing, canonicalisation,
  normalisation, cross-portal dedupe, scoring, ingest/dedupe, salary/experience
  extraction from JDs, FTS search, new result filters, risk flags, company
  signals, adapter parsing, the run manager, the applied-tracker API, manual
  login and sessions, cookie-export import, and an end-to-end API + SSE test
  using the demo adapter.
- Frontend: Vitest suite for form parameter building/validation,
  comma-separated list parsing/typing, and formatting helpers.

## License

Private, local-use project. Add a license before distributing.
