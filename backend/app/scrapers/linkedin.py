from __future__ import annotations

import asyncio
import logging
import math
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Protocol
from urllib.parse import urlencode

from bs4 import BeautifulSoup
from playwright.async_api import Error as PlaywrightError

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
from .common import blocked_reason, clean, pause
from .errors import Blocked, NetworkError
from .protocol import AdapterContext, ProgressCallback

logger = logging.getLogger(__name__)

LINKEDIN_BASE = "https://www.linkedin.com"
GUEST_SEARCH = f"{LINKEDIN_BASE}/jobs-guest/jobs/api/seeMoreJobPostings/search"
GUEST_DETAIL = f"{LINKEDIN_BASE}/jobs-guest/jobs/api/jobPosting"
PAGE_SIZE = 10
MAX_KEYWORDS = 5
MAX_PAGES_PER_KEYWORD = 20


def linkedin_recency_seconds(recency: Recency) -> int | None:
    if isinstance(recency, TodayRecency):
        return 86_400
    if isinstance(recency, HoursRecency):
        return max(3_600, recency.value * 3_600)
    if isinstance(recency, DaysRecency):
        return max(86_400, recency.value * 86_400)
    if isinstance(recency, CustomRecency):
        days = max(1, (recency.to - recency.from_).days + 1)
        return days * 86_400
    return None


def linkedin_search_url(
    keyword: str, location: str | None, start: int, recency: Recency
) -> str:
    params: list[tuple[str, str]] = [
        ("keywords", keyword),
        ("start", str(start)),
    ]
    if location:
        params.append(("location", location))
    seconds = linkedin_recency_seconds(recency)
    if seconds:
        params.append(("f_TPR", f"r{seconds}"))
    return f"{GUEST_SEARCH}?{urlencode(params)}"


def linkedin_detail_url(job_id: str) -> str:
    return f"{GUEST_DETAIL}/{job_id}"


def _text(node: Any) -> str | None:
    if node is None:
        return None
    return clean(node.get_text(" ", strip=True))


def parse_linkedin_cards(html: str) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    seen: set[str] = set()
    nodes = soup.select("[data-entity-urn]")
    if not nodes:
        # Older markup wraps cards in list items without the entity URN.
        nodes = soup.select("li")
    for node in nodes:
        link = node.select_one("a.base-card__full-link") or node.find(
            "a", href=True
        )
        title = _text(node.select_one(".base-search-card__title"))
        if not title:
            title = _text(node.select_one("h3"))
        if not link or not title:
            continue
        href = link.get("href") or ""
        urn = node.get("data-entity-urn") or ""
        external_id = None
        if urn:
            match = re.search(r"(\d{5,})", urn)
            external_id = match.group(1) if match else None
        if not external_id:
            found = re.search(r"/jobs/view/(?:[^/?#]*-)?(\d{5,})", href)
            external_id = found.group(1) if found else None
        key = external_id or href
        if key in seen:
            continue
        seen.add(key)

        time_node = node.find("time")
        posted = None
        if time_node is not None:
            posted = clean(time_node.get("datetime")) or _text(time_node)

        company = _text(node.select_one(".base-search-card__subtitle")) or _text(
            node.select_one("h4")
        )
        location = _text(node.select_one(".job-search-card__location"))
        jobs.append(
            RawJob(
                platform="linkedin",
                external_id=external_id,
                title=title,
                company=company,
                location=location,
                remote=1
                if location and "remote" in location.casefold()
                else 0,
                posted_at=posted,
                source_url=href,
                apply_type="unknown",
                raw={"urn": urn},
            )
        )
    return jobs


def parse_linkedin_detail(html: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one(".show-more-less-html__markup") or soup.select_one(
        ".description__text"
    )
    if node is None:
        return None
    return str(node).strip() or None


def pages_per_keyword(max_per_platform: int, keyword_count: int) -> int:
    budget = max(1, math.ceil(max_per_platform / PAGE_SIZE))
    split = max(1, keyword_count)
    return min(MAX_PAGES_PER_KEYWORD, max(1, math.ceil(budget / split)))


class LinkedInSession(Protocol):
    async def fetch(self, url: str) -> tuple[int, str]: ...


class PlaywrightLinkedInSession:
    def __init__(self, page: Any):
        self._page = page

    async def fetch(self, url: str) -> tuple[int, str]:
        try:
            response = await self._page.request.get(
                url, headers={"Accept": "text/html,application/xhtml+xml"}
            )
            return response.status, await response.text()
        except PlaywrightError as exc:
            raise NetworkError(f"Could not reach LinkedIn: {exc}") from exc

    async def title(self) -> str | None:
        return None


@asynccontextmanager
async def open_linkedin_session(
    browser: BrowserManager,
) -> AsyncIterator[PlaywrightLinkedInSession]:
    async with browser.page("linkedin") as page:
        yield PlaywrightLinkedInSession(page)


class LinkedInAdapter:
    """Public guest feed, with a saved session used when one exists.

    LinkedIn rate-limits unauthenticated feeds aggressively. Requests are
    paced, and a rate-limit response stops the run with a clear message
    instead of hammering the portal.
    """

    name = "linkedin"

    def __init__(
        self,
        browser: BrowserManager | None = None,
        *,
        session_factory: Callable[[], Any] | None = None,
    ):
        if session_factory is None:
            if browser is None:
                raise ValueError(
                    "LinkedInAdapter needs a browser or session factory"
                )
            session_factory = lambda: open_linkedin_session(browser)
        self._session_factory = session_factory

    async def _check(
        self, session: LinkedInSession, status: int, html: str, what: str
    ) -> None:
        if status == 200 and html:
            return
        if status in (429, 999):
            raise Blocked(
                "LinkedIn is rate-limiting this browser. Wait a few minutes, "
                "or sign in once from the header so requests use your saved "
                "session. TalentLink does not bypass bot checks."
            )
        if status in (401, 403):
            raise Blocked(
                "LinkedIn refused the request. Sign in once from the header "
                "to refresh your saved session."
            )
        if status == 0:
            raise NetworkError(f"LinkedIn did not respond ({what}).")
        reason = blocked_reason(await session.title(), html[:8000])
        if reason:
            raise Blocked(reason)
        if status >= 400:
            raise NetworkError(f"LinkedIn {what} returned HTTP {status}.")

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
            "linkedin: %d keyword(s), up to %d page(s) each",
            len(keywords),
            pages,
        )

        async with self._session_factory() as session:
            pages_fetched = 0
            for index, keyword in enumerate(keywords):
                if ctx.cancelled:
                    raise asyncio.CancelledError
                if index:
                    await pause(ctx, extra=1.0)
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
                        await pause(ctx, extra=1.0)
                    url = linkedin_search_url(
                        keyword,
                        params.location,
                        page_no * PAGE_SIZE,
                        params.recency,
                    )
                    status, html = await session.fetch(url)
                    if status in (429, 999):
                        await ctx.pause(10.0)
                        status, html = await session.fetch(url)
                    await self._check(session, status, html, "search")
                    parsed = parse_linkedin_cards(html)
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
                    if len(parsed) < PAGE_SIZE:
                        break
                if len(jobs) >= params.max_per_platform:
                    break

            if params.jd != "none" and jobs:
                logger.info("linkedin: fetching %d JD page(s)", len(jobs))
                for job in jobs:
                    if ctx.cancelled:
                        raise asyncio.CancelledError
                    if not job.external_id:
                        continue
                    await pause(ctx, extra=1.0)
                    try:
                        status, html = await session.fetch(
                            linkedin_detail_url(job.external_id)
                        )
                    except NetworkError as exc:
                        logger.warning(
                            "linkedin: skipped JD for %s: %s",
                            job.external_id,
                            exc,
                        )
                        continue
                    if status in (429, 999):
                        await ctx.pause(10.0)
                        status, html = await session.fetch(
                            linkedin_detail_url(job.external_id)
                        )
                    if status in (429, 999):
                        logger.warning(
                            "linkedin: rate-limited while fetching JDs; "
                            "keeping results without descriptions"
                        )
                        break
                    if status != 200:
                        logger.info(
                            "linkedin: JD for %s returned HTTP %s",
                            job.external_id,
                            status,
                        )
                        continue
                    description = parse_linkedin_detail(html)
                    if description:
                        job.description_html = description

        logger.info("linkedin: returning %d unique job(s)", len(jobs))
        return jobs


# Re-export for tests that build fixtures.
__all__ = [
    "LinkedInAdapter",
    "linkedin_detail_url",
    "linkedin_recency_seconds",
    "linkedin_search_url",
    "parse_linkedin_cards",
    "parse_linkedin_detail",
    "pages_per_keyword",
]
