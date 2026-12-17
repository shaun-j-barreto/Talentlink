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
    platforms: tuple[str, ...] = (),
    statuses: tuple[str, ...] = (),
    work_modes: tuple[str, ...] = (),
    employment_types: tuple[str, ...] = (),
    company_exclude: tuple[str, ...] = (),
    company_match: str = "contains",
    include_unknown_experience: bool = False,
    include_unknown_salary: bool = False,
    include_unknown_dates: bool = False,
    include_unknown_location: bool = False,
    jd_statuses: tuple[str, ...] = (),
    apply_types: tuple[str, ...] = (),
    posted_confidences: tuple[str, ...] = (),
    livenesses: tuple[str, ...] = (),
    risk_levels: tuple[str, ...] = (),
    company_confidences: tuple[str, ...] = (),
    hide_agencies: bool = False,
    seen_within_days: int | None = None,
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

    seen_after = (
        to_iso(now - timedelta(days=seen_within_days))
        if seen_within_days is not None
        else None
    )

    return JobFilters(
        platform=platform,
        platforms=platforms,
        status=status,
        statuses=statuses,
        min_score=min_score,
        company=company,
        company_exclude=company_exclude,
        company_match=company_match,
        location=location,
        locations=location_terms(location),
        q=q,
        experience_min=experience_min,
        experience_max=experience_max,
        salary_min=salary_min,
        salary_max=salary_max,
        include_unknown=include_unknown,
        include_unknown_experience=include_unknown_experience,
        include_unknown_salary=include_unknown_salary,
        include_unknown_dates=include_unknown or include_unknown_dates,
        include_unknown_location=include_unknown_location,
        work_mode=work_mode,
        work_modes=work_modes,
        employment_type=employment_type,
        employment_types=employment_types,
        has_jd=has_jd,
        jd_statuses=jd_statuses,
        apply_types=apply_types,
        posted_confidences=posted_confidences,
        new_only=new_only,
        posted_after=posted_after,
        posted_before=posted_before,
        seen_after=seen_after,
        livenesses=livenesses,
        risk_levels=risk_levels,
        company_confidences=company_confidences,
        hide_agencies=hide_agencies,
    )


def _order_check(label: str, low, high) -> None:
    if low is not None and high is not None and low > high:
        raise HTTPException(
            status_code=400,
            detail=f"{label} minimum cannot exceed the maximum.",
        )
