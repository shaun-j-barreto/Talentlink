from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import unicodedata
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Protocol

from bs4 import BeautifulSoup
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from ..schemas import SearchParams
from .base import RawJob
from .browser import BrowserManager
from .common import (
    blocked_reason,
    clean,
    experience_text,
    parse_epoch_seconds,
    parse_next_data,
    pause,
)
from .errors import Blocked, NetworkError
from .protocol import AdapterContext, ProgressCallback

logger = logging.getLogger(__name__)

WELLFOUND_BASE = "https://wellfound.com"
MAX_KEYWORDS = 5


def role_slug(keyword: str) -> str:
    text = unicodedata.normalize("NFKD", keyword or "")
    text = text.encode("ascii", "ignore").decode("ascii").casefold()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:80] or "software-engineer"


def wellfound_role_url(keyword: str) -> str:
    return f"{WELLFOUND_BASE}/role/r/{role_slug(keyword)}"


def wellfound_detail_url(job_id: str, slug: str | None) -> str:
    suffix = f"-{slug}" if slug else ""
    return f"{WELLFOUND_BASE}/jobs/{job_id}{suffix}"


def _startup_map(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    for key, value in state.items():
        if not key.startswith("StartupResult:") or not isinstance(value, dict):
            continue
        for ref in value.get("highlightedJobListings") or []:
            if isinstance(ref, dict) and ref.get("__ref"):
                mapping[ref["__ref"]] = value
    return mapping


def parse_wellfound_role(html: str) -> list[RawJob]:
    data = parse_next_data(html)
    state = (
        data.get("props", {})
        .get("pageProps", {})
        .get("apolloState", {})
        .get("data", {})
    )
    if not isinstance(state, dict):
        return []
    startups = _startup_map(state)
    jobs: list[RawJob] = []
    for key, item in state.items():
        if not key.startswith("JobListingSearchResult:"):
            continue
        if not isinstance(item, dict):
            continue
        job_id = clean(item.get("id"))
        title = clean(item.get("title"))
        if not job_id or not title:
            continue
        startup = startups.get(key) or {}
        locations = [
            clean(name) for name in item.get("locationNames") or [] if clean(name)
        ]
        remote = bool(item.get("remote"))
        location = ", ".join(dict.fromkeys(locations)) or None
        if remote:
            location = f"{location} (Remote)" if location else "Remote"
        slug = clean(item.get("slug"))
        jobs.append(
            RawJob(
                platform="wellfound",
                external_id=job_id,
                title=title,
                company=clean(startup.get("name")),
                location=location,
                salary=clean(item.get("compensation")),
                employment_type=clean(item.get("jobType")),
                experience_text=experience_text(
                    item.get("yearsExperienceMin"), item.get("yearsExperienceMax")
                ),
                remote=1 if remote else 0,
                posted_at=parse_epoch_seconds(item.get("liveStartAt")),
                source_url=wellfound_detail_url(job_id, slug),
                apply_type="external"
                if item.get("atsSource")
                else "unknown",
                raw={
                    "job_id": job_id,
                    "ats_source": item.get("atsSource"),
                    "startup_id": startup.get("id"),
                },
            )
        )
    return jobs


def _job_posting_ld(html: str) -> dict[str, Any] | None:
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(node.string or "{}")
        except (TypeError, ValueError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for candidate in candidates:
            if (
                isinstance(candidate, dict)
                and candidate.get("@type") == "JobPosting"
            ):
                return candidate
    return None


def _salary(value: Any) -> str | None:
    if isinstance(value, dict):
        amount = value.get("value")
        if isinstance(amount, dict):
            text = clean(amount.get("value"))
            if text:
                return text
        text = clean(amount)
        if text:
            return text
        return clean(value.get("currency"))
    if isinstance(value, list):
        for entry in value:
            text = _salary(entry)
            if text:
                return text
        return None
    return clean(value)


def parse_wellfound_detail(html: str) -> dict[str, str | None]:
    posting = _job_posting_ld(html)
    description = None
    salary = None
    employment_type = None
    if posting:
        description = clean(posting.get("description"))
        raw_type = posting.get("employmentType")
        if isinstance(raw_type, list):
            raw_type = next((item for item in raw_type if clean(item)), None)
        employment_type = clean(raw_type)
        salary = _salary(posting.get("baseSalary"))
    if not description:
        soup = BeautifulSoup(html, "html.parser")
        node = soup.select_one("#job-description")
        if node is not None:
            description = str(node).strip() or None
    return {
        "description": description,
        "employment_type": employment_type.lower().replace("_", "-")
        if employment_type
        else None,
        "salary": salary,
    }


class WellfoundSession(Protocol):
    async def fetch(self, url: str) -> tuple[int, str]: ...


class PlaywrightWellfoundSession:
    def __init__(self, page: Any):
        self._page = page

    async def fetch(self, url: str) -> tuple[int, str]:
        try:
            response = await self._page.goto(
                url, wait_until="domcontentloaded", timeout=60_000
            )
        except PlaywrightTimeoutError as exc:
            raise NetworkError("Wellfound took too long to respond.") from exc
        except PlaywrightError as exc:
            raise NetworkError(f"Could not reach Wellfound: {exc}") from exc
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
async def open_wellfound_session(
    browser: BrowserManager,
) -> AsyncIterator[PlaywrightWellfoundSession]:
    async with browser.page("wellfound") as page:
        yield PlaywrightWellfoundSession(page)


class WellfoundAdapter:
    name = "wellfound"

    def __init__(
        self,
        browser: BrowserManager | None = None,
        *,
        session_factory: Callable[[], Any] | None = None,
    ):
        if session_factory is None:
            if browser is None:
                raise ValueError(
                    "WellfoundAdapter needs a browser or session factory"
                )
            session_factory = lambda: open_wellfound_session(browser)
        self._session_factory = session_factory

    async def _check(
        self, session: WellfoundSession, status: int, html: str, what: str
    ) -> None:
        if status == 200 and html:
            return
        reason = blocked_reason(await session.title(), html[:8000])
        if reason:
            raise Blocked(reason)
        if status in (403, 429):
            raise Blocked(
                "Wellfound is blocking automated requests from this browser. "
                "Wait a few minutes and try again. TalentLink does not bypass "
                "bot checks."
            )
        if status == 0:
            raise NetworkError(f"Wellfound did not respond ({what}).")
        if status >= 400:
            raise NetworkError(f"Wellfound {what} returned HTTP {status}.")

    async def search(
        self,
        params: SearchParams,
        ctx: AdapterContext,
        progress: ProgressCallback | None = None,
    ) -> list[RawJob]:
        keywords = list(dict.fromkeys(params.keywords[:MAX_KEYWORDS]))
        ctx.note_keywords(len(params.keywords), len(keywords))
        if not keywords:
            return []
        share = max(1, math.ceil(params.max_per_platform / len(keywords)))
        jobs: list[RawJob] = []
        seen: set[str] = set()

        logger.info("wellfound: %d role page(s)", len(keywords))

        async with self._session_factory() as session:
            pages_fetched = 0
            for index, keyword in enumerate(keywords):
                if ctx.cancelled:
                    raise asyncio.CancelledError
                if index:
                    await pause(ctx)
                status, html = await session.fetch(wellfound_role_url(keyword))
                if status == 404:
                    logger.info("wellfound: no role page for %r", keyword)
                    continue
                await self._check(session, status, html, "role page")
                parsed = parse_wellfound_role(html)
                pages_fetched += 1
                share = max(
                    1,
                    math.ceil(
                        (params.max_per_platform - len(jobs))
                        / max(1, len(keywords) - index)
                    ),
                )
                keyword_added = 0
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

            if params.jd != "none" and jobs:
                logger.info("wellfound: fetching %d JD page(s)", len(jobs))
                for job in jobs:
                    if ctx.cancelled:
                        raise asyncio.CancelledError
                    await pause(ctx)
                    try:
                        status, html = await session.fetch(job.source_url)
                    except NetworkError as exc:
                        logger.warning(
                            "wellfound: skipped JD for %s: %s",
                            job.external_id,
                            exc,
                        )
                        continue
                    if status in (403, 429):
                        logger.warning(
                            "wellfound: blocked while fetching JDs; keeping "
                            "results without descriptions"
                        )
                        break
                    if status != 200:
                        continue
                    detail = parse_wellfound_detail(html)
                    description = detail.get("description")
                    if description:
                        job.description_html = description
                    if not job.employment_type and detail.get("employment_type"):
                        job.employment_type = detail["employment_type"]
                    if not job.salary and detail.get("salary"):
                        job.salary = detail["salary"]

        logger.info("wellfound: returning %d unique job(s)", len(jobs))
        return jobs
