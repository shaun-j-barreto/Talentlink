from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import re
import unicodedata
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from ..schemas import (
    CustomRecency,
    DaysRecency,
    HoursRecency,
    Recency,
    SearchParams,
    TodayRecency,
)
from .base import RawJob
from .browser import BrowserManager
from .errors import (
    Blocked,
    NavigationTimeout,
    NetworkError,
    ParseFailed,
)
from .protocol import AdapterContext, ProgressCallback

logger = logging.getLogger(__name__)

NAUKRI_BASE = "https://www.naukri.com"
PAGE_SIZE = 20
MAX_KEYWORDS = 5
MAX_PAGES_PER_KEYWORD = 25

# Headers that the browser must calculate itself.
_UNSAFE_FETCH_HEADERS = {
    "host",
    "cookie",
    "content-length",
    "connection",
    "accept-encoding",
}

_LOCATION_ALIASES = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "gurgaon": "gurugram",
    "new delhi": "delhi-ncr",
    "delhi": "delhi-ncr",
    "ncr": "delhi-ncr",
    "trivandrum": "thiruvananthapuram",
}

_SPECIAL_KEYWORDS = (
    ("c++", "c-plus-plus"),
    ("c#", "c-sharp"),
    (".net", "dot-net"),
)

_REMOTE_RE = re.compile(r"\bremote\b|work\s*from\s*home|\bwfh\b", re.IGNORECASE)

_FETCH_JS = """
async ({url, headers}) => {
  try {
    const response = await fetch(url, {
      headers,
      credentials: 'include',
      cache: 'no-store',
    });
    return { status: response.status, text: await response.text() };
  } catch (error) {
    return { status: 0, text: '', error: String(error) };
  }
}
"""


# ---------------------------------------------------------------------------
# Pure helpers (easy to unit test)
# ---------------------------------------------------------------------------


def _slug(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = text.encode("ascii", "ignore").decode("ascii").casefold()
    for special, replacement in _SPECIAL_KEYWORDS:
        text = text.replace(special, replacement)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:80]


def naukri_search_url(
    keyword: str,
    location: str | None,
    *,
    job_age: int | None = None,
    experience_min: int | None = None,
    experience_max: int | None = None,
    remote: bool | None = None,
) -> str:
    """Build a Naukri SEO search URL.

    The SEO path is important: ``?jobAge=`` and ``?experience=`` are only
    honoured by Naukri's server-rendered search pages when they sit on a
    ``/<keyword>-jobs-in-<location>`` path. The plain ``?k=`` variant ignores
    them.
    """

    keyword_slug = _slug(keyword) or "jobs"
    location_slug = _location_slug(location)
    path = f"/{keyword_slug}-jobs-in-{location_slug}"
    query: list[tuple[str, str]] = []
    if job_age is not None:
        query.append(("jobAge", str(job_age)))
    if experience_min is not None and remote is not True:
        # Naukri's remote cluster misbehaves when combined with the
        # minimum-experience parameter (it returns unrelated listings). Keep
        # the max bound and enforce the minimum locally instead.
        query.append(("experience", str(max(0, experience_min))))
    if experience_max is not None:
        query.append(("expmax", str(max(0, experience_max))))
    if remote is True:
        # Naukri's work-mode cluster: 2 = Remote. On-site/hybrid searches are
        # left unfiltered so the local scoring can rank the mix.
        query.append(("wfhType", "2"))
    suffix = f"?{urlencode(query)}" if query else ""
    return f"{NAUKRI_BASE}{path}{suffix}"


def _augment_location(
    location: str | None, requested: str | None
) -> str | None:
    """Add the country for country-wide searches.

    Naukri labels India jobs with the city only (``Bengaluru`` or
    ``Hybrid - Pune``). A search for ``India`` would otherwise score every job
    as a location miss even though Naukri already filtered to India.
    """

    if not location or not requested:
        return location
    requested_key = requested.strip().casefold()
    if requested_key not in {"india", "all india", "anywhere"}:
        return location
    if "india" in location.casefold():
        return location
    return f"{location}, India"


def _location_slug(location: str | None) -> str:
    if not location:
        return "india"
    text = location.split(",")[0].strip().casefold()
    if not text:
        return "india"
    if "remote" in text or "work from home" in text or "wfh" in text:
        return "remote"
    if text in {"india", "all india", "anywhere"}:
        return "india"
    text = _LOCATION_ALIASES.get(text, text)
    return _slug(text) or "india"


def naukri_job_age(recency: Recency) -> int | None:
    """Map a recency window to Naukri's 1/3/7/15/30-day buckets.

    Naukri only supports those five freshness buckets. The precise window is
    still enforced client-side by ingest/scoring, so picking the smallest
    bucket that covers the requested window never hides wanted jobs.
    """

    if isinstance(recency, TodayRecency):
        days = 1
    elif isinstance(recency, HoursRecency):
        days = max(1, math.ceil(recency.value / 24))
    elif isinstance(recency, DaysRecency):
        days = max(1, recency.value)
    elif isinstance(recency, CustomRecency):
        days = max(1, (recency.to - recency.from_).days + 1)
    else:  # pragma: no cover - exhaustive union
        return None

    for bucket in (1, 3, 7, 15, 30):
        if days <= bucket:
            return bucket
    return None


def with_page_number(api_url: str, page_no: int) -> str:
    """Return the API URL for a page, newest-first.

    Naukri's API accepts ``sort=dd`` (date descending) even though its search
    pages don't expose it in the URL. Sorting by date makes truncation at
    ``max_per_platform`` keep the freshest listings instead of a relevance
    slice that may lean old.
    """

    parts = urlsplit(api_url)
    pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key not in {"pageNo", "sort", "noOfResults"}
    ]
    pairs.append(("noOfResults", str(PAGE_SIZE)))
    pairs.append(("pageNo", str(page_no)))
    pairs.append(("sort", "dd"))
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(pairs), "")
    )


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\u00a0", " ").strip()
    return text or None


def _posted_at(value: Any) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if number <= 0:
            return None
        if number > 10_000_000_000:
            number /= 1000.0
        try:
            parsed = datetime.fromtimestamp(number, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
        if not 2000 <= parsed.year <= 2100:
            return None
        return parsed.isoformat()
    if isinstance(value, str):
        return _clean(value)
    return None


def _salary(value: str | None) -> str | None:
    if not value:
        return None
    if value.casefold() in {"not disclosed", "not listed", "n/a", "-"}:
        return None
    return value


def _remote(location: str | None, mode: str | None) -> int | None:
    if mode and mode.casefold() in {"wfh", "remote", "work-from-home"}:
        return 1
    if location:
        return 1 if _REMOTE_RE.search(location) else 0
    return None


def parse_naukri_job(
    item: dict[str, Any], *, include_description: bool = True
) -> RawJob | None:
    job_id = _clean(item.get("jobId"))
    title = _clean(item.get("title"))
    jd_url = _clean(item.get("jdURL"))
    if not job_id or not title or not jd_url:
        return None

    placeholders: dict[str, str] = {}
    for placeholder in item.get("placeholders") or []:
        if not isinstance(placeholder, dict):
            continue
        label = _clean(placeholder.get("label"))
        kind = _clean(placeholder.get("type"))
        if kind and label:
            placeholders[kind] = label

    location = placeholders.get("location")
    experience = placeholders.get("experience") or _clean(
        item.get("experienceText")
    )
    posted_text = _clean(item.get("footerPlaceholderLabel"))
    if not posted_text and item.get("todaysJob"):
        posted_text = "Today"

    description_html = (
        _clean(item.get("jobDescription")) if include_description else None
    )
    source_url = urljoin(f"{NAUKRI_BASE}/", jd_url.lstrip("/"))

    return RawJob(
        platform="naukri",
        external_id=job_id,
        title=title,
        company=_clean(item.get("companyName")),
        location=location,
        salary=_salary(placeholders.get("salary")),
        employment_type=None,
        experience_text=experience,
        remote=_remote(location, _clean(item.get("mode"))),
        posted_text=posted_text,
        posted_at=_posted_at(item.get("createdDate")),
        description_html=description_html,
        apply_type="external" if item.get("companyApplyJob") else "easy",
        source_url=source_url,
        raw={
            "job_id": job_id,
            "created_date": item.get("createdDate"),
            "placeholders": placeholders,
            "skills": _clean(item.get("tagsAndSkills")),
            "company_apply": bool(item.get("companyApplyJob")),
            "mode": item.get("mode"),
        },
    )


def parse_naukri_response(
    data: dict[str, Any], *, include_description: bool = True
) -> list[RawJob]:
    details = data.get("jobDetails")
    if not isinstance(details, list):
        return []
    jobs: list[RawJob] = []
    for item in details:
        if isinstance(item, dict):
            job = parse_naukri_job(
                item, include_description=include_description
            )
            if job is not None:
                jobs.append(job)
    return jobs


def pages_per_keyword(max_per_platform: int, keyword_count: int) -> int:
    budget = max(1, math.ceil(max_per_platform / PAGE_SIZE))
    split = max(1, keyword_count)
    return min(MAX_PAGES_PER_KEYWORD, max(1, math.ceil(budget / split)))


# ---------------------------------------------------------------------------
# Browser session
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class SearchPage:
    api_url: str
    headers: dict[str, str]
    data: dict[str, Any]


class NaukriSession(Protocol):
    async def load_search(self, url: str) -> SearchPage: ...

    async def fetch_page(
        self, api_url: str, headers: dict[str, str], page_no: int
    ) -> dict[str, Any]: ...


class PlaywrightNaukriSession:
    def __init__(self, page):
        self._page = page

    async def load_search(self, url: str) -> SearchPage:
        try:
            async with self._page.expect_response(
                lambda response: "/jobapi/v3/search" in response.url,
                timeout=45_000,
            ) as response_info:
                await self._page.goto(
                    url, wait_until="domcontentloaded", timeout=60_000
                )
            response = await response_info.value
        except PlaywrightTimeoutError as exc:
            reason = await self._block_reason()
            if reason:
                raise Blocked(reason) from exc
            raise NavigationTimeout(
                "Naukri loaded but never returned its job feed. The portal may "
                "be slow, or it may be showing an anti-bot page."
            ) from exc
        except PlaywrightError as exc:
            raise NetworkError(f"Could not reach Naukri: {exc}") from exc

        if response.status == 406:
            raise Blocked(
                "Naukri returned 'recaptcha required'. Open naukri.com in a "
                "browser, clear the challenge yourself, and try again. "
                "TalentLink does not bypass CAPTCHAs."
            )
        if response.status >= 400:
            raise NetworkError(
                f"Naukri's job feed returned HTTP {response.status}."
            )
        try:
            data = await response.json()
        except Exception as exc:
            raise ParseFailed(
                "Naukri returned a job feed that could not be parsed."
            ) from exc
        headers = await response.request.all_headers()
        return SearchPage(response.url, headers, data)

    async def fetch_page(
        self, api_url: str, headers: dict[str, str], page_no: int
    ) -> dict[str, Any]:
        safe_headers = {
            key: value
            for key, value in headers.items()
            if key.casefold() not in _UNSAFE_FETCH_HEADERS
        }
        url = with_page_number(api_url, page_no)
        try:
            result = await self._page.evaluate(
                _FETCH_JS, {"url": url, "headers": safe_headers}
            )
        except PlaywrightError as exc:
            raise NetworkError(
                f"Could not load Naukri page {page_no}: {exc}"
            ) from exc

        status = int(result.get("status") or 0)
        text = result.get("text") or ""
        if status == 406:
            raise Blocked(
                "Naukri asked for a CAPTCHA while paging results. "
                "TalentLink does not bypass CAPTCHAs; try again later."
            )
        if status != 200:
            raise NetworkError(
                f"Naukri page {page_no} returned HTTP {status or 'error'}."
            )
        try:
            data = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise ParseFailed(
                f"Naukri page {page_no} returned unreadable JSON."
            ) from exc
        if not isinstance(data, dict) or "jobDetails" not in data:
            raise ParseFailed(
                f"Naukri page {page_no} did not contain a job list."
            )
        return data

    async def _block_reason(self) -> str | None:
        try:
            title = await self._page.title()
            body = await self._page.inner_text("body")
        except Exception:
            return None
        haystack = f"{title}\n{body}".casefold()[:6000]
        if any(
            marker in haystack
            for marker in (
                "captcha",
                "are you a robot",
                "verify you are human",
                "unusual traffic",
                "access denied",
            )
        ):
            return (
                "Naukri is showing a CAPTCHA or bot-check page. Open "
                "naukri.com in a normal browser window, complete the check "
                "yourself, then try again. TalentLink does not bypass "
                "CAPTCHAs."
            )
        return None


@asynccontextmanager
async def open_naukri_session(
    browser: BrowserManager,
) -> AsyncIterator[PlaywrightNaukriSession]:
    async with browser.page("naukri") as page:
        yield PlaywrightNaukriSession(page)


# ---------------------------------------------------------------------------
# Adapter
# ---------------------------------------------------------------------------


class NaukriAdapter:
    name = "naukri"

    def __init__(
        self,
        browser: BrowserManager | None = None,
        *,
        session_factory: Callable[[], Any] | None = None,
    ):
        if session_factory is None:
            if browser is None:
                raise ValueError("NaukriAdapter needs a browser or session factory")
            session_factory = lambda: open_naukri_session(browser)
        self._session_factory = session_factory

    async def search(
        self,
        params: SearchParams,
        ctx: AdapterContext,
        progress: ProgressCallback | None = None,
    ) -> list[RawJob]:
        keywords = params.keywords[:MAX_KEYWORDS]
        ctx.note_keywords(len(params.keywords), len(keywords))
        if not keywords:
            return []
        job_age = naukri_job_age(params.recency)
        pages = pages_per_keyword(params.max_per_platform, len(keywords))
        share = max(1, math.ceil(params.max_per_platform / len(keywords)))
        include_description = params.jd != "none"
        jobs: list[RawJob] = []
        seen: set[str] = set()

        logger.info(
            "naukri: %d keyword(s), up to %d page(s) each, jobAge=%s",
            len(keywords),
            pages,
            job_age,
        )

        async with self._session_factory() as session:
            pages_fetched = 0
            for index, keyword in enumerate(keywords):
                if ctx.cancelled:
                    raise asyncio.CancelledError
                if index:
                    await _pause(ctx)

                url = naukri_search_url(
                    keyword,
                    params.location,
                    job_age=job_age,
                    experience_min=params.experience_min,
                    experience_max=params.experience_max,
                    remote=params.remote,
                )
                page = await session.load_search(url)
                if ctx.cancelled:
                    raise asyncio.CancelledError
                data = await session.fetch_page(
                    page.api_url, page.headers, 1
                )
                if ctx.cancelled:
                    raise asyncio.CancelledError

                keyword_ids: set[str] = set()
                share = max(
                    1,
                    math.ceil(
                        (params.max_per_platform - len(jobs))
                        / max(1, len(keywords) - index)
                    ),
                )
                keyword_added = 0
                for page_no in range(1, pages + 1):
                    if page_no > 1:
                        await _pause(ctx)
                        data = await session.fetch_page(
                            page.api_url, page.headers, page_no
                        )
                        if ctx.cancelled:
                            raise asyncio.CancelledError

                    parsed = parse_naukri_response(
                        data, include_description=include_description
                    )
                    page_ids = {
                        job.external_id
                        for job in parsed
                        if job.external_id
                    }
                    pages_fetched += 1

                    for job in parsed:
                        if keyword_added >= share:
                            break
                        key = job.external_id or job.source_url
                        if key in seen:
                            continue
                        seen.add(key)
                        job.location = _augment_location(
                            job.location, params.location
                        )
                        jobs.append(job)
                        keyword_added += 1
                        if len(jobs) >= params.max_per_platform:
                            break

                    if progress:
                        await progress(pages_fetched, len(jobs))

                    if len(jobs) >= params.max_per_platform:
                        break
                    if keyword_added >= share:
                        break
                    if not parsed or len(parsed) < PAGE_SIZE:
                        break
                    if page_ids and page_ids <= keyword_ids:
                        # Naukri repeated the previous page; stop this keyword.
                        break
                    keyword_ids |= page_ids

                if len(jobs) >= params.max_per_platform:
                    break

        logger.info("naukri: returning %d unique job(s)", len(jobs))
        return jobs


async def _pause(ctx: AdapterContext) -> None:
    low = ctx.settings.nav_delay_min_ms / 1000.0
    high = max(low, ctx.settings.nav_delay_max_ms / 1000.0)
    await ctx.pause(random.uniform(low, high))
