from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, and_, func, or_, select

from ..models import Job, JobState, SearchResult


@dataclass(slots=True)
class JobFilters:
    platform: str | None = None
    status: str | None = None
    min_score: float | None = None
    company: str | None = None
    location: str | None = None
    locations: tuple[str, ...] = ()
    q: str | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    include_unknown: bool = False
    work_mode: str | None = None
    employment_type: str | None = None
    has_jd: bool | None = None
    new_only: bool = False
    posted_after: str | None = None
    posted_before: str | None = None


def _range_filter(min_col, max_col, known_col, low, high, include_unknown):
    """Overlap filter for a nullable [min, max] range.

    ``max`` is open-ended when null (for example "5+ years"). A row is
    unknown when its minimum is null.
    """

    conditions = []
    if low is not None:
        conditions.append(or_(max_col.is_(None), max_col >= low))
    if high is not None:
        conditions.append(or_(min_col.is_(None), min_col <= high))
    if not conditions:
        return None
    range_condition = and_(*conditions)
    if include_unknown:
        return or_(and_(known_col.is_not(None), range_condition), known_col.is_(None))
    return and_(known_col.is_not(None), range_condition)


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

    if filters.new_only:
        stmt = stmt.where(SearchResult.is_new.is_(True))

    if filters.company:
        stmt = stmt.where(
            func.lower(Job.company).contains(filters.company.casefold())
        )

    if filters.locations:
        stmt = stmt.where(
            or_(
                *[
                    func.lower(Job.location).contains(term)
                    for term in filters.locations
                ]
            )
        )
    elif filters.location:
        stmt = stmt.where(
            func.lower(Job.location).contains(filters.location.casefold())
        )

    if filters.q:
        needle = f"%{filters.q.casefold()}%"
        stmt = stmt.where(
            or_(
                func.lower(Job.title).like(needle),
                func.lower(Job.company).like(needle),
                func.lower(Job.location).like(needle),
                func.lower(Job.description).like(needle),
            )
        )

    experience = _range_filter(
        Job.experience_min,
        Job.experience_max,
        Job.experience_min,
        filters.experience_min,
        filters.experience_max,
        filters.include_unknown,
    )
    if experience is not None:
        stmt = stmt.where(experience)

    salary = _range_filter(
        Job.salary_min_lpa,
        Job.salary_max_lpa,
        Job.salary_min_lpa,
        filters.salary_min,
        filters.salary_max,
        filters.include_unknown,
    )
    if salary is not None:
        stmt = stmt.where(salary)

    if filters.work_mode:
        if filters.work_mode == "unknown":
            stmt = stmt.where(
                or_(Job.work_mode.is_(None), Job.work_mode == "unknown")
            )
        else:
            stmt = stmt.where(Job.work_mode == filters.work_mode)

    if filters.employment_type:
        if filters.employment_type == "unknown":
            stmt = stmt.where(
                or_(
                    Job.employment_type.is_(None),
                    Job.employment_type == "",
                )
            )
        else:
            stmt = stmt.where(
                func.lower(Job.employment_type) == filters.employment_type
            )

    if filters.has_jd is True:
        stmt = stmt.where(Job.description.is_not(None))
    elif filters.has_jd is False:
        stmt = stmt.where(Job.description.is_(None))

    if filters.posted_after:
        condition = Job.posted_at >= filters.posted_after
        if filters.include_unknown:
            condition = or_(Job.posted_at.is_(None), condition)
        stmt = stmt.where(condition)
    if filters.posted_before:
        condition = Job.posted_at < filters.posted_before
        if filters.include_unknown:
            condition = or_(Job.posted_at.is_(None), condition)
        stmt = stmt.where(condition)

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
