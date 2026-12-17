from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Protocol
from urllib.parse import urlencode

from playwright.async_api import Error as PlaywrightError

from ..schemas import SearchParams
from .base import RawJob
from .browser import BrowserManager
from .common import (
    clean,
    epoch_ms,
    experience_text,
    pause,
    salary_text,
)
from .errors import Blocked, NetworkError, ParseFailed
from .protocol import AdapterContext, ProgressCallback

logger = logging.getLogger(__name__)

HIRIST_API = "https://gladiator.hirist.com"
SEARCH_SIZE = 20
MAX_KEYWORDS = 5
MAX_PAGES_PER_KEYWORD = 10

_SEARCH_HEADERS = {"Accept": "application/json"}


def hirist_search_url(keyword: str, page: int = 0, size: int = SEARCH_SIZE) -> str:
    query = urlencode(
        {
            "query": keyword,
            "page": page,
            "posting": 0,
            "industry": "",
            "size": size,
        }
    )
    return f"{HIRIST_API}/job/search?{query}"


def hirist_detail_url(job_id: str | int) -> str:
    return f"{HIRIST_API}/job/detail?{urlencode({'jobcode': job_id})}"


def _location(item: dict[str, Any]) -> str | None:
    names = [
        clean(entry.get("name"))
        for entry in (item.get("locations") or item.get("location") or [])
        if isinstance(entry, dict)
    ]
    names = [name for name in names if name]
    other = clean(item.get("otherLocation"))
    if other:
        names.append(other)
    return ", ".join(dict.fromkeys(names)) or None


def _company(item: dict[str, Any]) -> str | None:
    data = item.get("companyData") or {}
    if isinstance(data, dict):
        return clean(data.get("companyNameNotAnalyzed") or data.get("companyName"))
    return clean(data)


def parse_hirist_job(item: dict[str, Any]) -> RawJob | None:
    job_id = clean(item.get("id"))
    title = clean(item.get("jobdesignation") or item.get("title"))
    detail_url = clean(item.get("jobDetailUrl"))
    if not job_id or not title or not detail_url:
        return None

    remote = 1 if item.get("workFromHome") in {1, True} else 0
    if remote == 0 and "remote" in (title + " " + (_location(item) or "")).casefold():
        remote = 1

    salary = None
    if not item.get("hideSal"):
        salary = salary_text(item.get("minSal"), item.get("maxSal"))

    return RawJob(
        platform="hirist",
        external_id=job_id,
        title=title,
        company=_company(item),
        location=_location(item),
        salary=salary,
        employment_type=None,
        experience_text=experience_text(item.get("min"), item.get("max")),
        remote=remote,
        posted_at=epoch_ms(item.get("createdTimeMs") or item.get("createdTime")),
        source_url=detail_url,
        apply_type="external" if item.get("applyUrl") else "unknown",
        raw={
            "job_id": job_id,
            "tags": [
                clean(tag.get("name"))
                for tag in item.get("tags") or []
                if isinstance(tag, dict)
            ],
        },
    )


def parse_hirist_search(data: dict[str, Any]) -> list[RawJob]:
    rows = data.get("data")
    if not isinstance(rows, list):
        return []
    jobs: list[RawJob] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        parsed = parse_hirist_job(item)
        if parsed is not None:
            jobs.append(parsed)
    return jobs


def parse_hirist_detail(data: dict[str, Any]) -> str | None:
    detail = data.get("data")
    if not isinstance(detail, dict):
        return None
    return clean(detail.get("introText")) or clean(detail.get("jobJdContent"))


def pages_per_keyword(max_per_platform: int, keyword_count: int) -> int:
    budget = max(1, math.ceil(max_per_platform / SEARCH_SIZE))
    split = max(1, keyword_count)
    return min(MAX_PAGES_PER_KEYWORD, max(1, math.ceil(budget / split)))


class HiristSession(Protocol):
    async def fetch_search(
        self, keyword: str, page: int, size: int
    ) -> dict[str, Any]: ...

    async def fetch_detail(self, job_id: str | int) -> dict[str, Any]: ...


class PlaywrightHiristSession:
    def __init__(self, page: Any):
        self._page = page

    async def _json(self, url: str, *, what: str) -> dict[str, Any]:
        try:
            response = await self._page.request.get(
                url, headers=_SEARCH_HEADERS
            )
            status = response.status
            text = await response.text()
        except PlaywrightError as exc:
            raise NetworkError(f"Could not reach Hirist ({what}): {exc}") from exc
        if status in (403, 429):
            raise Blocked(
                "Hirist is rate-limiting this browser. Wait a few minutes and "
                "try again. TalentLink does not bypass bot checks."
            )
        if status != 200:
            raise NetworkError(f"Hirist {what} returned HTTP {status}.")
        try:
            data = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise ParseFailed(f"Hirist {what} returned unreadable JSON.") from exc
        if not isinstance(data, dict):
            raise ParseFailed(f"Hirist {what} returned an unexpected payload.")
        if data.get("error"):
            error = data["error"]
            message = error.get("message") if isinstance(error, dict) else error
            raise ParseFailed(f"Hirist {what} failed: {message}")
        return data

    async def fetch_search(
        self, keyword: str, page: int, size: int
    ) -> dict[str, Any]:
        return await self._json(
            hirist_search_url(keyword, page, size), what="search"
        )

    async def fetch_detail(self, job_id: str | int) -> dict[str, Any]:
        return await self._json(hirist_detail_url(job_id), what="job detail")


@asynccontextmanager
async def open_hirist_session(
    browser: BrowserManager,
) -> AsyncIterator[PlaywrightHiristSession]:
    async with browser.page("hirist") as page:
        yield PlaywrightHiristSession(page)


class HiristAdapter:
    name = "hirist"

    def __init__(
        self,
        browser: BrowserManager | None = None,
        *,
        session_factory: Callable[[], Any] | None = None,
    ):
        if session_factory is None:
            if browser is None:
                raise ValueError(
                    "HiristAdapter needs a browser or session factory"
                )
            session_factory = lambda: open_hirist_session(browser)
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
        pages = pages_per_keyword(params.max_per_platform, len(keywords))
        share = max(1, math.ceil(params.max_per_platform / len(keywords)))
        want_jd = params.jd != "none"
        jobs: list[RawJob] = []
        seen: set[str] = set()

        logger.info(
            "hirist: %d keyword(s), up to %d page(s) each", len(keywords), pages
        )

        async with self._session_factory() as session:
            pages_fetched = 0
            stop_jd = False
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
                    data = await session.fetch_search(
                        keyword, page_no, SEARCH_SIZE
                    )
                    parsed = parse_hirist_search(data)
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
                    if not parsed or not data.get("hasMore"):
                        break

                if len(jobs) >= params.max_per_platform:
                    break

            if want_jd:
                for job in jobs:
                    if stop_jd:
                        break
                    if ctx.cancelled:
                        raise asyncio.CancelledError
                    await pause(ctx)
                    try:
                        detail = await session.fetch_detail(job.external_id or "")
                    except Blocked as exc:
                        logger.warning("hirist: stopping JD fetch: %s", exc)
                        stop_jd = True
                        continue
                    except (NetworkError, ParseFailed) as exc:
                        logger.warning(
                            "hirist: skipped JD for %s: %s",
                            job.external_id,
                            exc,
                        )
                        continue
                    html = parse_hirist_detail(detail)
                    if html:
                        job.description_html = html

        logger.info("hirist: returning %d unique job(s)", len(jobs))
        return jobs
