from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, and_, func, or_, select, text

from ..models import Company, Job, JobSource, JobState, SearchResult
from .fts import fts_query
from .normalize import normalize_company


@dataclass(slots=True)
class JobFilters:
    platform: str | None = None
    platforms: tuple[str, ...] = ()
    status: str | None = None
    statuses: tuple[str, ...] = ()
    min_score: float | None = None
    company: str | None = None
    company_exclude: tuple[str, ...] = ()
    company_match: str = "contains"
    location: str | None = None
    locations: tuple[str, ...] = ()
    q: str | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    include_unknown: bool = False
    include_unknown_experience: bool = False
    include_unknown_salary: bool = False
    include_unknown_dates: bool = False
    include_unknown_location: bool = False
    work_mode: str | None = None
    work_modes: tuple[str, ...] = ()
    employment_type: str | None = None
    employment_types: tuple[str, ...] = ()
    has_jd: bool | None = None
    jd_statuses: tuple[str, ...] = ()
    apply_types: tuple[str, ...] = ()
    posted_confidences: tuple[str, ...] = ()
    new_only: bool = False
    posted_after: str | None = None
    posted_before: str | None = None
    seen_after: str | None = None
    livenesses: tuple[str, ...] = ()
    risk_levels: tuple[str, ...] = ()
    company_confidences: tuple[str, ...] = ()
    hide_agencies: bool = False


def _range_filter(
    min_col,
    max_col,
    known_col,
    low,
    high,
    include_unknown: bool,
):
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


def _text_match(column, needle: str, *, lower: bool = True):
    target = func.lower(column) if lower else column
    return target.contains(needle.casefold() if lower else needle)


def _location_condition(filters: JobFilters):
    terms = filters.locations
    if terms:
        return or_(
            *[
                or_(
                    func.lower(Job.location_norm).contains(term),
                    _text_match(Job.location, term),
                )
                for term in terms
            ]
        )
    if filters.location:
        needle = filters.location.casefold()
        return or_(
            func.lower(Job.location_norm).contains(needle),
            _text_match(Job.location, needle),
        )
    return None


def _status_condition(statuses: tuple[str, ...]):
    if not statuses:
        return or_(
            JobState.status.is_(None),
            JobState.status.notin_(("hidden", "rejected")),
        )
    conditions = []
    for status in statuses:
        if status == "new":
            conditions.append(
                or_(JobState.status.is_(None), JobState.status == "new")
            )
        elif status == "all":
            return None
        else:
            conditions.append(JobState.status == status)
    return or_(*conditions) if conditions else None


def jobs_statement(search_id: str, filters: JobFilters) -> Select:
    stmt = (
        select(SearchResult, Job, JobState)
        .join(Job, Job.id == SearchResult.job_id)
        .outerjoin(JobState, JobState.job_id == Job.id)
        .where(SearchResult.search_id == search_id)
        .where(Job.merged_into_id.is_(None))
    )

    platforms = tuple(dict.fromkeys(filters.platforms + ((filters.platform,) if filters.platform else ())))
    if platforms:
        stmt = stmt.where(
            or_(
                Job.platform.in_(platforms),
                Job.id.in_(
                    select(JobSource.job_id).where(
                        JobSource.platform.in_(platforms)
                    )
                ),
            )
        )

    statuses = tuple(
        dict.fromkeys(filters.statuses + ((filters.status,) if filters.status else ()))
    )
    status_condition = _status_condition(statuses)
    if status_condition is not None:
        stmt = stmt.where(status_condition)

    if filters.min_score is not None:
        stmt = stmt.where(SearchResult.match_score >= filters.min_score)

    if filters.new_only:
        stmt = stmt.where(SearchResult.is_new.is_(True))

    if filters.company:
        if filters.company_match == "exact":
            stmt = stmt.where(
                Job.company_norm == normalize_company(filters.company)
            )
        else:
            needle = filters.company.casefold()
            stmt = stmt.where(
                or_(
                    func.lower(Job.company_norm).contains(needle),
                    _text_match(Job.company, needle),
                )
            )

    for excluded in filters.company_exclude:
        needle = excluded.casefold()
        stmt = stmt.where(
            ~func.coalesce(func.lower(Job.company_norm), "").contains(needle),
            ~func.coalesce(func.lower(Job.company), "").contains(needle),
        )

    location_condition = _location_condition(filters)
    if location_condition is not None:
        if filters.include_unknown_location:
            location_condition = or_(
                location_condition,
                Job.location.is_(None),
                Job.location_norm.is_(None),
                Job.location_norm == "",
            )
        stmt = stmt.where(location_condition)

    if filters.q:
        match = fts_query(filters.q)
        if match:
            stmt = stmt.where(
                text(
                    "jobs.id IN (SELECT rowid FROM jobs_fts "
                    "WHERE jobs_fts MATCH :fts_query)"
                )
            ).params(fts_query=match)
        else:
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
        filters.include_unknown or filters.include_unknown_experience,
    )
    if experience is not None:
        stmt = stmt.where(experience)

    salary = _range_filter(
        Job.salary_min_lpa,
        Job.salary_max_lpa,
        Job.salary_min_lpa,
        filters.salary_min,
        filters.salary_max,
        filters.include_unknown or filters.include_unknown_salary,
    )
    if salary is not None:
        stmt = stmt.where(salary)

    work_modes = tuple(
        dict.fromkeys(
            filters.work_modes
            + ((filters.work_mode,) if filters.work_mode else ())
        )
    )
    if work_modes:
        if "unknown" in work_modes:
            known = tuple(value for value in work_modes if value != "unknown")
            condition = or_(
                Job.work_mode.is_(None),
                Job.work_mode == "unknown",
            )
            if known:
                condition = or_(condition, Job.work_mode.in_(known))
            stmt = stmt.where(condition)
        else:
            stmt = stmt.where(Job.work_mode.in_(work_modes))

    employment_types = tuple(
        dict.fromkeys(
            filters.employment_types
            + (
                (filters.employment_type,)
                if filters.employment_type
                else ()
            )
        )
    )
    if employment_types:
        if "unknown" in employment_types:
            known = tuple(
                value for value in employment_types if value != "unknown"
            )
            condition = or_(
                Job.employment_type.is_(None),
                Job.employment_type == "",
            )
            if known:
                condition = or_(
                    condition, func.lower(Job.employment_type).in_(known)
                )
            stmt = stmt.where(condition)
        else:
            stmt = stmt.where(
                func.lower(Job.employment_type).in_(employment_types)
            )

    if filters.has_jd is True:
        stmt = stmt.where(func.length(func.trim(Job.description)) > 0)
    elif filters.has_jd is False:
        stmt = stmt.where(
            or_(
                Job.description.is_(None),
                func.length(func.trim(Job.description)) == 0,
            )
        )

    if filters.jd_statuses:
        stmt = stmt.where(Job.jd_status.in_(filters.jd_statuses))
    if filters.apply_types:
        stmt = stmt.where(Job.apply_type.in_(filters.apply_types))
    if filters.posted_confidences:
        stmt = stmt.where(Job.posted_confidence.in_(filters.posted_confidences))
    if filters.livenesses:
        stmt = stmt.where(Job.liveness_status.in_(filters.livenesses))
    if filters.risk_levels:
        stmt = stmt.where(Job.risk_level.in_(filters.risk_levels))
    if filters.company_confidences:
        stmt = stmt.where(
            Job.company_id.in_(
                select(Company.id).where(
                    Company.confidence.in_(filters.company_confidences)
                )
            )
        )
    if filters.hide_agencies:
        stmt = stmt.where(Job.is_agency.is_(False))

    include_unknown_dates = (
        filters.include_unknown or filters.include_unknown_dates
    )
    if filters.posted_after:
        condition = Job.posted_at >= filters.posted_after
        if include_unknown_dates:
            condition = or_(Job.posted_at.is_(None), condition)
        stmt = stmt.where(condition)
    if filters.posted_before:
        condition = Job.posted_at < filters.posted_before
        if include_unknown_dates:
            condition = or_(Job.posted_at.is_(None), condition)
        stmt = stmt.where(condition)

    if filters.seen_after:
        stmt = stmt.where(Job.last_seen_at >= filters.seen_after)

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
