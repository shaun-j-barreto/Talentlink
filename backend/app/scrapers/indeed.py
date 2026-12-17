from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Protocol
from urllib.parse import urlencode

from bs4 import BeautifulSoup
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
from .common import (
    blocked_reason,
    clean,
    epoch_ms,
    experience_text,
    extract_json_value,
    pause,
)
from .errors import Blocked, NetworkError
from .protocol import AdapterContext, ProgressCallback

logger = logging.getLogger(__name__)

INDEED_BASE = "https://in.indeed.com"
SEARCH_PATH = f"{INDEED_BASE}/jobs"
DETAIL_PATH = f"{INDEED_BASE}/viewjob"
PAGE_SIZE = 15
MAX_KEYWORDS = 5
MAX_PAGES_PER_KEYWORD = 10


def indeed_fromage(recency: Recency) -> int:
    """Indeed only supports 1/3/7/14-day freshness buckets."""

    if isinstance(recency, TodayRecency):
        days = 1
    elif isinstance(recency, HoursRecency):
        days = max(1, math.ceil(recency.value / 24))
    elif isinstance(recency, DaysRecency):
        days = max(1, recency.value)
    elif isinstance(recency, CustomRecency):
        days = max(1, (recency.to - recency.from_).days + 1)
    else:
        days = 14
    for bucket in (1, 3, 7, 14):
        if days <= bucket:
            return bucket
    return 14


def indeed_search_url(
    keyword: str, location: str | None, start: int, recency: Recency
) -> str:
    params: list[tuple[str, str]] = [
        ("q", keyword),
        ("start", str(start)),
        ("sort", "date"),
        ("fromage", str(indeed_fromage(recency))),
    ]
    if location:
        params.append(("l", location))
    return f"{SEARCH_PATH}?{urlencode(params)}"


def indeed_detail_url(job_key: str) -> str:
    return f"{DETAIL_PATH}?{urlencode({'jk': job_key})}"


def _salary(item: dict[str, Any]) -> str | None:
    snippet = item.get("salarySnippet")
    if isinstance(snippet, dict):
        text = clean(snippet.get("text"))
        if text:
            return text
    return clean(item.get("salarySnippetText"))


def parse_indeed_results(results: Any) -> list[RawJob]:
    if not isinstance(results, list):
        return []
    jobs: list[RawJob] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        job_key = clean(item.get("jobkey") or item.get("jobKey"))
        title = clean(item.get("displayTitle") or item.get("title"))
        if not job_key or not title:
            continue
        location = clean(item.get("formattedLocation"))
        remote = 1 if item.get("remoteLocation") else 0
        if remote == 0 and location and "remote" in location.casefold():
            remote = 1
        jobs.append(
            RawJob(
                platform="indeed",
                external_id=job_key,
                title=title,
                company=clean(item.get("company")),
                location=location,
                salary=_salary(item),
                experience_text=experience_text(
                    item.get("yearsExperienceMin"), item.get("yearsExperienceMax")
                ),
                remote=remote,
                posted_text=clean(item.get("formattedRelativeTime")),
                posted_at=epoch_ms(item.get("pubDate") or item.get("createDate")),
                source_url=indeed_detail_url(job_key),
                apply_type="easy" if item.get("indeedApplyable") else "unknown",
                raw={"job_key": job_key, "feed_id": item.get("feedId")},
            )
        )
    return jobs


def parse_indeed_cards(html: str) -> list[RawJob]:
    """DOM fallback for when the inline results payload is missing."""

    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    seen: set[str] = set()
    for card in soup.select("div.job_seen_beacon, li.css-1ac2h1w"):
        link = card.select_one("a.jcs-JobTitle[data-jk]") or card.select_one(
            "a[data-jk]"
        )
        if link is None:
            continue
        job_key = clean(link.get("data-jk"))
        title = clean(link.get_text(" ", strip=True))
        if not job_key or not title or job_key in seen:
            continue
        seen.add(job_key)
        company = clean(
            card.select_one('[data-testid="company-name"]').get_text(
                " ", strip=True
            )
            if card.select_one('[data-testid="company-name"]')
            else None
        )
        location = clean(
            card.select_one('[data-testid="text-location"]').get_text(
                " ", strip=True
            )
            if card.select_one('[data-testid="text-location"]')
            else None
        )
        jobs.append(
            RawJob(
                platform="indeed",
                external_id=job_key,
                title=title,
                company=company,
                location=location,
                remote=1
                if location and "remote" in location.casefold()
                else 0,
                source_url=indeed_detail_url(job_key),
                apply_type="unknown",
                raw={"job_key": job_key},
            )
        )
    return jobs


def parse_indeed_jd(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    node = (
        soup.select_one(".simple-job-description-html")
        or soup.select_one("#jobDescriptionText")
        or soup.select_one(".jobsearch-JobComponent-description")
    )
    if node is None:
        return None
    return str(node).strip() or None


def pages_per_keyword(max_per_platform: int, keyword_count: int) -> int:
    budget = max(1, math.ceil(max_per_platform / PAGE_SIZE))
    split = max(1, keyword_count)
    return min(MAX_PAGES_PER_KEYWORD, max(1, math.ceil(budget / split)))


class IndeedSession(Protocol):
    async def fetch(self, url: str) -> tuple[int, str]: ...


class PlaywrightIndeedSession:
    def __init__(self, page: Any):
        self._page = page

    async def fetch(self, url: str) -> tuple[int, str]:
        try:
            response = await self._page.goto(
                url, wait_until="domcontentloaded", timeout=60_000
            )
        except PlaywrightTimeoutError as exc:
            raise NetworkError("Indeed took too long to respond.") from exc
        except PlaywrightError as exc:
            raise NetworkError(f"Could not reach Indeed: {exc}") from exc
        status = response.status if response is not None else 0
        try:
            html = await self._page.content()
        except PlaywrightError:
            html = ""
        return status, html

    async def title(self) -> str | None:
        try:
            return await self._page.title()
        except PlaywrightError:
            return None


@asynccontextmanager
async def open_indeed_session(
    browser: BrowserManager,
) -> AsyncIterator[PlaywrightIndeedSession]:
    async with browser.page("indeed") as page:
        yield PlaywrightIndeedSession(page)


class IndeedAdapter:
    name = "indeed"

    def __init__(
        self,
        browser: BrowserManager | None = None,
        *,
        session_factory: Callable[[], Any] | None = None,
    ):
        if session_factory is None:
            if browser is None:
                raise ValueError(
                    "IndeedAdapter needs a browser or session factory"
                )
            session_factory = lambda: open_indeed_session(browser)
        self._session_factory = session_factory

    async def _check(
        self, session: IndeedSession, status: int, html: str, what: str
    ) -> None:
        if status == 200 and html:
            return
        reason = blocked_reason(await session.title(), html[:8000])
        if reason:
            raise Blocked(reason)
        if status in (403, 429):
            raise Blocked(
                "Indeed is blocking automated requests from this browser. "
                "Open indeed.com in a normal window, clear any check, and try "
                "again later. TalentLink does not bypass bot checks."
            )
        if status == 0:
            raise NetworkError(f"Indeed did not respond ({what}).")
        if status >= 400:
            raise NetworkError(f"Indeed {what} returned HTTP {status}.")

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
        pages = pages_per_keyword(params.max_per_platform, len(keywords))
        share = max(1, math.ceil(params.max_per_platform / len(keywords)))
        jobs: list[RawJob] = []
        seen: set[str] = set()

        logger.info(
            "indeed: %d keyword(s), up to %d page(s) each",
            len(keywords),
            pages,
        )

        async with self._session_factory() as session:
            pages_fetched = 0
            for index, keyword in enumerate(keywords):
                if ctx.cancelled:
                    raise asyncio.CancelledError
                if index:
                    await pause(ctx)
                share = max(
                    1,
                    math.ceil(
                        (params.max_per_platform - len(jobs))
                        / max(1, len(keywords) - index)
                    ),
                )
                keyword_added = 0
                for page_no in range(pages):
                    if page_no:
                        await pause(ctx)
                    url = indeed_search_url(
                        keyword,
                        params.location,
                        page_no * PAGE_SIZE,
                        params.recency,
                    )
                    status, html = await session.fetch(url)
                    await self._check(session, status, html, "search")
                    payload = extract_json_value(html, '"results":')
                    parsed = (
                        parse_indeed_results(payload)
                        if isinstance(payload, list)
                        else []
                    )
                    if not parsed:
                        parsed = parse_indeed_cards(html)
                    pages_fetched += 1

                    for job in parsed:
                        key = job.external_id or job.source_url
                        if key in seen:
                            continue
                        seen.add(key)
                        jobs.append(job)
                        keyword_added += 1
                        if (
                            len(jobs) >= params.max_per_platform
                            or keyword_added >= share
                        ):
                            break

                    if progress:
                        await progress(pages_fetched, len(jobs))

                    if len(jobs) >= params.max_per_platform:
                        break
                    if keyword_added >= share:
                        break
                    if not parsed:
                        break
                if len(jobs) >= params.max_per_platform:
                    break

            if params.jd != "none" and jobs:
                logger.info("indeed: fetching %d JD page(s)", len(jobs))
                for job in jobs:
                    if ctx.cancelled:
                        raise asyncio.CancelledError
                    if not job.external_id:
                        continue
                    await pause(ctx)
                    try:
                        status, html = await session.fetch(
                            indeed_detail_url(job.external_id)
                        )
                    except NetworkError as exc:
                        logger.warning(
                            "indeed: skipped JD for %s: %s",
                            job.external_id,
                            exc,
                        )
                        continue
                    if status in (403, 429):
                        logger.warning(
                            "indeed: blocked while fetching JDs; keeping "
                            "results without descriptions"
                        )
                        break
                    if status != 200:
                        continue
                    description = parse_indeed_jd(html)
                    if description:
                        job.description_html = description

        logger.info("indeed: returning %d unique job(s)", len(jobs))
        return jobs
