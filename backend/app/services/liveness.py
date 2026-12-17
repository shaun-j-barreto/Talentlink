from __future__ import annotations

import logging

import httpx

from ..utils import utc_now_iso

logger = logging.getLogger(__name__)

CLOSED_MARKERS = (
    "no longer accepting applications",
    "job has expired",
    "position has been filled",
    "this job is no longer available",
    "job posting has closed",
    "applications are closed",
)

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
)


def looks_closed(text: str | None) -> bool:
    if not text:
        return False
    haystack = text.casefold()
    return any(marker in haystack for marker in CLOSED_MARKERS)


async def check_url(url: str, *, timeout: float = 8.0) -> tuple[str, str | None]:
    """Return ``(status, detail)`` for a posting URL.

    ``status`` is ``open``, ``closed`` or ``unknown``. Network failures are
    reported as unknown rather than closed so a temporary outage never hides a
    live job.
    """

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=timeout,
            headers={"User-Agent": _USER_AGENT},
        ) as client:
            response = await client.get(url)
    except httpx.TimeoutException:
        return "unknown", "timeout"
    except httpx.HTTPError as exc:
        return "unknown", f"{type(exc).__name__}: {exc}"

    if response.status_code in (404, 410):
        return "closed", f"HTTP {response.status_code}"
    if response.status_code >= 400:
        return "unknown", f"HTTP {response.status_code}"

    if looks_closed(response.text[:50_000]):
        return "closed", "closed marker in page"
    return "open", None


async def check_job_liveness(job, *, timeout: float = 8.0) -> tuple[str, str | None]:
    status, detail = await check_url(job.canonical_url, timeout=timeout)
    job.liveness_status = status
    job.liveness_checked_at = utc_now_iso()
    logger.info("liveness %s -> %s (%s)", job.canonical_url, status, detail)
    return status, detail


__all__ = [
    "CLOSED_MARKERS",
    "check_job_liveness",
    "check_url",
    "looks_closed",
]
