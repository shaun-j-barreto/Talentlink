from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Company, Job, JobSource, JobState, PlatformRun, Search, SearchResult
from ..schemas import (
    JobDetail,
    JobSourceOut,
    JobSummary,
    SearchOut,
    SearchParams,
    SearchPlatformOut,
)


async def build_search_out(session: AsyncSession, search: Search) -> SearchOut:
    params = SearchParams.model_validate_json(search.params_json)
    runs = list(
        await session.scalars(
            select(PlatformRun)
            .where(PlatformRun.search_id == search.id)
            .order_by(PlatformRun.id)
        )
    )
    result_count = (
        await session.scalar(
            select(func.count())
            .select_from(SearchResult)
            .where(SearchResult.search_id == search.id)
        )
        or 0
    )
    new_count = (
        await session.scalar(
            select(func.count())
            .select_from(SearchResult)
            .where(
                SearchResult.search_id == search.id,
                SearchResult.is_new.is_(True),
            )
        )
        or 0
    )
    return SearchOut(
        id=search.id,
        params=params,
        status=search.status,
        created_at=search.created_at,
        started_at=search.started_at,
        finished_at=search.finished_at,
        error=search.error,
        result_count=result_count,
        new_count=new_count,
        platforms=[
            SearchPlatformOut(
                id=run.id,
                platform=run.platform,
                status=run.status,
                jobs_found=run.jobs_found,
                jobs_matched=run.jobs_matched,
                pages_fetched=run.pages_fetched,
                diagnostics=_parse_json_object(run.diagnostics_json),
                error=run.error,
                error_class=run.error_class,
                started_at=run.started_at,
                finished_at=run.finished_at,
            )
            for run in runs
        ],
    )


def _parse_matched_on(value: str | None) -> dict[str, Any] | None:
    if not value:
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _parse_json_object(value: str | None) -> dict[str, Any] | None:
    if not value:
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _parse_flags(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except ValueError:
        return []
    if isinstance(parsed, list):
        return [str(item) for item in parsed if str(item).strip()]
    return []


def job_to_summary(
    job: Job,
    result: SearchResult | None,
    state: JobState | None,
    sources: list[JobSource] | None = None,
    company: Company | None = None,
) -> JobSummary:
    source_platforms = sorted(
        {source.platform for source in (sources or [])} or {job.platform}
    )
    return JobSummary(
        id=job.id,
        platform=job.platform,
        title=job.title,
        company=job.company,
        location=job.location,
        salary=job.salary,
        employment_type=job.employment_type,
        experience_text=job.experience_text,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        experience_source=job.experience_source,
        salary_min_lpa=job.salary_min_lpa,
        salary_max_lpa=job.salary_max_lpa,
        salary_source=job.salary_source,
        remote=job.remote,
        posted_at=job.posted_at,
        posted_text=job.posted_text,
        posted_confidence=job.posted_confidence,
        canonical_url=job.canonical_url,
        apply_type=job.apply_type,
        jd_status=job.jd_status,
        liveness_status=job.liveness_status or "unknown",
        risk_level=job.risk_level,
        risk_flags=_parse_flags(job.risk_flags),
        source_platforms=source_platforms,
        company_id=job.company_id,
        company_confidence=company.confidence if company else None,
        first_seen_at=job.first_seen_at,
        match_score=result.match_score if result else None,
        matched_on=_parse_matched_on(result.matched_on) if result else None,
        is_new=bool(result.is_new) if result else True,
        status=state.status if state else "new",
    )


def job_to_detail(
    job: Job,
    result: SearchResult | None,
    state: JobState | None,
    application_id: int | None = None,
    sources: list[JobSource] | None = None,
    company: Company | None = None,
) -> JobDetail:
    summary = job_to_summary(job, result, state, sources=sources, company=company)
    return JobDetail(
        **summary.model_dump(),
        source_url=job.source_url,
        external_id=job.external_id,
        description=job.description,
        description_html=job.description_html,
        notes=state.notes if state else None,
        last_seen_at=job.last_seen_at,
        application_id=application_id,
        sources=[
            JobSourceOut(
                platform=source.platform,
                source_url=source.source_url,
                canonical_url=source.canonical_url,
            )
            for source in (sources or [])
        ],
    )
