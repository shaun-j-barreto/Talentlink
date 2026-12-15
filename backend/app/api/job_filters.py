from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from ..services.dates import local_midnight
from ..services.job_query import JobFilters
from ..services.locations import location_terms
from ..utils import to_iso


def build_job_filters(
    *,
    platform: str | None,
    status: str | None,
    min_score: float | None,
    company: str | None,
    location: str | None,
    q: str | None,
    experience_min: int | None,
    experience_max: int | None,
    salary_min: float | None,
    salary_max: float | None,
    include_unknown: bool,
    work_mode: str | None,
    employment_type: str | None,
    has_jd: bool | None,
    new_only: bool,
    posted_within_hours: int | None,
    posted_from: date | None,
    posted_to: date | None,
    tz: ZoneInfo,
    now: datetime,
) -> JobFilters:
    _order_check("experience", experience_min, experience_max)
    _order_check("salary", salary_min, salary_max)
    if posted_from and posted_to and posted_to < posted_from:
        raise HTTPException(
            status_code=400,
            detail="The end date must be on or after the start date.",
        )

    posted_after: str | None = None
    posted_before: str | None = None
    if posted_within_hours is not None:
        posted_after = to_iso(now - timedelta(hours=posted_within_hours))
    else:
        if posted_from is not None:
            posted_after = to_iso(local_midnight(posted_from, tz))
        if posted_to is not None:
            posted_before = to_iso(
                local_midnight(posted_to + timedelta(days=1), tz)
            )

    return JobFilters(
        platform=platform,
        status=status,
        min_score=min_score,
        company=company,
        location=location,
        locations=location_terms(location),
        q=q,
        experience_min=experience_min,
        experience_max=experience_max,
        salary_min=salary_min,
        salary_max=salary_max,
        include_unknown=include_unknown,
        work_mode=work_mode,
        employment_type=employment_type,
        has_jd=has_jd,
        new_only=new_only,
        posted_after=posted_after,
        posted_before=posted_before,
    )


def _order_check(label: str, low, high) -> None:
    if low is not None and high is not None and low > high:
        raise HTTPException(
            status_code=400,
            detail=f"{label} minimum cannot exceed the maximum.",
        )
