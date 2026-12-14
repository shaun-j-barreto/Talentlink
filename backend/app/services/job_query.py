from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, func, or_, select

from ..models import Job, JobState, SearchResult


@dataclass(slots=True)
class JobFilters:
    platform: str | None = None
    status: str | None = None
    min_score: float | None = None
    company: str | None = None
    q: str | None = None


def jobs_statement(search_id: str, filters: JobFilters) -> Select:
    stmt = (
        select(SearchResult, Job, JobState)
        .join(Job, Job.id == SearchResult.job_id)
        .outerjoin(JobState, JobState.job_id == Job.id)
        .where(SearchResult.search_id == search_id)
    )

    if filters.platform:
        stmt = stmt.where(Job.platform == filters.platform)

    if filters.status == "new":
        stmt = stmt.where(
            or_(JobState.status.is_(None), JobState.status == "new")
        )
    elif filters.status in {"saved", "applied", "hidden", "rejected"}:
        stmt = stmt.where(JobState.status == filters.status)
    else:
        stmt = stmt.where(
            or_(
                JobState.status.is_(None),
                JobState.status.notin_(("hidden", "rejected")),
            )
        )

    if filters.min_score is not None:
        stmt = stmt.where(SearchResult.match_score >= filters.min_score)

    if filters.company:
        stmt = stmt.where(
            func.lower(Job.company).contains(filters.company.casefold())
        )

    if filters.q:
        needle = f"%{filters.q.casefold()}%"
        stmt = stmt.where(
            or_(
                func.lower(Job.title).like(needle),
                func.lower(Job.company).like(needle),
                func.lower(Job.description).like(needle),
            )
        )

    return stmt


def order_jobs(stmt: Select, sort: str) -> Select:
    if sort == "relevance":
        return stmt.order_by(
            SearchResult.match_score.desc().nulls_last(),
            Job.posted_at.desc().nulls_last(),
            Job.id.desc(),
        )
    if sort == "company":
        return stmt.order_by(
            func.lower(Job.company).asc().nulls_last(),
            Job.posted_at.desc().nulls_last(),
            Job.id.desc(),
        )
    return stmt.order_by(
        Job.posted_at.desc().nulls_last(),
        Job.first_seen_at.desc(),
        Job.id.desc(),
    )


def count_statement(stmt: Select) -> Select:
    return select(func.count()).select_from(stmt.order_by(None).subquery())
