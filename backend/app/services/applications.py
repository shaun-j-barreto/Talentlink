from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Application, Job, JobState
from ..schemas import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationUpdate,
)
from ..utils import utc_now_iso
from .canonical import canonicalize

ACTIVE_STAGES = ("applied", "screening", "interview", "offer")
FOLLOW_UP_STAGES = ("applied", "screening", "interview")


class DuplicateApplication(ValueError):
    """Raised when a posting URL is already tracked."""

    def __init__(self, application_id: int):
        super().__init__("This posting is already in the applied tracker.")
        self.application_id = application_id


@dataclass(slots=True)
class ApplicationFilters:
    q: str | None = None
    stage: str | None = None
    platform: str | None = None
    applied_from: date | None = None
    applied_to: date | None = None
    follow_up_due: bool | None = None
    sort: str = "newest"


def normalize_url(platform: str, url: str | None) -> str | None:
    if not url:
        return None
    try:
        canonical, _external = canonicalize(platform or "other", url)
    except ValueError:
        return url.strip() or None
    return canonical


def _date_out(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def application_out(application: Application) -> ApplicationOut:
    return ApplicationOut(
        id=application.id,
        source_job_id=application.source_job_id,
        title=application.title,
        company=application.company,
        platform=application.platform,
        job_url=application.job_url,
        location=application.location,
        salary=application.salary,
        work_mode=application.work_mode,
        employment_type=application.employment_type,
        experience_text=application.experience_text,
        jd_text=application.jd_text,
        applied_at=_date_out(application.applied_at) or date.today(),
        stage=application.stage,
        follow_up_at=_date_out(application.follow_up_at),
        contact=application.contact,
        notes=application.notes,
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


async def _duplicate_by_url(
    session: AsyncSession, url: str | None, *, exclude_id: int | None = None
) -> Application | None:
    if not url:
        return None
    stmt = select(Application).where(Application.job_url == url)
    if exclude_id is not None:
        stmt = stmt.where(Application.id != exclude_id)
    return await session.scalar(stmt)


def _experience_text(job: Job) -> str | None:
    if job.experience_text:
        return job.experience_text
    low, high = job.experience_min, job.experience_max
    if low is None:
        return None
    if high is None:
        return f"{low}+ yrs"
    if low == high:
        return f"{low} yrs"
    return f"{low}-{high} yrs"


def _salary_text(job: Job) -> str | None:
    if job.salary:
        return job.salary
    low, high = job.salary_min_lpa, job.salary_max_lpa
    if low is None:
        return None
    if high is None:
        return f"₹{low:g} LPA+"
    if low == high:
        return f"₹{low:g} LPA"
    return f"₹{low:g}-{high:g} LPA"


def _snapshot_fields(job: Job) -> dict[str, object]:
    return {
        "title": job.title,
        "company": job.company,
        "platform": job.platform,
        "job_url": job.canonical_url,
        "location": job.location,
        "salary": _salary_text(job),
        "work_mode": job.work_mode,
        "employment_type": job.employment_type,
        "experience_text": _experience_text(job),
        "jd_text": job.description,
    }


async def track_job(
    session: AsyncSession,
    job: Job,
    *,
    applied_at: str | None = None,
) -> Application:
    """Create or refresh a tracker entry for a search result.

    Manual entries that already use the same posting URL are linked instead
    of duplicated. User-edited fields (stage, notes, contact, follow-up) are
    never overwritten.
    """

    application = await session.scalar(
        select(Application).where(Application.source_job_id == job.id)
    )
    if application is None:
        application = await _duplicate_by_url(session, job.canonical_url)
        if application is not None and application.source_job_id is None:
            application.source_job_id = job.id
    if application is None:
        application = Application(
            source_job_id=job.id,
            applied_at=(applied_at or utc_now_iso())[:10],
            stage="applied",
            created_at=utc_now_iso(),
            updated_at=utc_now_iso(),
            **_snapshot_fields(job),
        )
        session.add(application)
        await session.flush()
        return application

    for field, value in _snapshot_fields(job).items():
        current = getattr(application, field)
        if current in (None, "") and value not in (None, ""):
            setattr(application, field, value)
    application.updated_at = utc_now_iso()
    await session.flush()
    return application


async def create_application(
    session: AsyncSession, payload: ApplicationCreate
) -> Application:
    url = normalize_url(payload.platform, payload.job_url)
    duplicate = await _duplicate_by_url(session, url)
    if duplicate is not None:
        raise DuplicateApplication(duplicate.id)

    application = Application(
        title=payload.title,
        company=payload.company,
        platform=payload.platform.casefold(),
        job_url=url,
        location=payload.location,
        salary=payload.salary,
        work_mode=payload.work_mode,
        employment_type=payload.employment_type,
        experience_text=payload.experience_text,
        jd_text=payload.jd_text,
        applied_at=payload.applied_at.isoformat(),
        stage=payload.stage,
        follow_up_at=payload.follow_up_at.isoformat()
        if payload.follow_up_at
        else None,
        contact=payload.contact,
        notes=payload.notes,
        created_at=utc_now_iso(),
        updated_at=utc_now_iso(),
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)
    return application


async def update_application(
    session: AsyncSession,
    application: Application,
    payload: ApplicationUpdate,
) -> Application:
    changes = payload.model_dump(exclude_unset=True)

    if changes.get("platform"):
        changes["platform"] = str(changes["platform"]).casefold()

    if "job_url" in changes or "platform" in changes:
        url = normalize_url(
            str(changes.get("platform") or application.platform),
            changes["job_url"] if "job_url" in changes else application.job_url,
        )
        if url != application.job_url:
            duplicate = await _duplicate_by_url(
                session, url, exclude_id=application.id
            )
            if duplicate is not None:
                raise DuplicateApplication(duplicate.id)
            changes["job_url"] = url

    if "applied_at" in changes:
        value = changes["applied_at"]
        if value is None:
            changes.pop("applied_at")
        else:
            changes["applied_at"] = value.isoformat()

    if "follow_up_at" in changes:
        value = changes["follow_up_at"]
        changes["follow_up_at"] = value.isoformat() if value else None

    applied_at = changes.get("applied_at", application.applied_at)
    follow_up_at = changes.get("follow_up_at", application.follow_up_at)
    if applied_at and follow_up_at and follow_up_at < applied_at:
        raise ValueError("follow_up_at must be on or after applied_at")

    for field, value in changes.items():
        setattr(application, field, value)

    application.updated_at = utc_now_iso()
    await session.commit()
    await session.refresh(application)
    return application


async def delete_application(
    session: AsyncSession, application: Application
) -> None:
    source_job_id = application.source_job_id
    await session.delete(application)
    if source_job_id is not None:
        state = await session.get(JobState, source_job_id)
        if state is not None and state.status == "applied":
            state.status = "saved"
            state.applied_at = None
            state.updated_at = utc_now_iso()
            session.add(state)
    await session.commit()


def applications_statement(
    filters: ApplicationFilters, today: date
) -> Select:
    stmt = select(Application)

    if filters.stage:
        stmt = stmt.where(Application.stage == filters.stage)
    if filters.platform:
        stmt = stmt.where(Application.platform == filters.platform.casefold())
    if filters.applied_from:
        stmt = stmt.where(Application.applied_at >= filters.applied_from.isoformat())
    if filters.applied_to:
        stmt = stmt.where(Application.applied_at <= filters.applied_to.isoformat())
    if filters.follow_up_due is True:
        stmt = stmt.where(
            Application.follow_up_at.is_not(None),
            Application.follow_up_at <= today.isoformat(),
            Application.stage.in_(FOLLOW_UP_STAGES),
        )
    elif filters.follow_up_due is False:
        stmt = stmt.where(
            or_(
                Application.follow_up_at.is_(None),
                Application.follow_up_at > today.isoformat(),
            )
        )
    if filters.q:
        needle = f"%{filters.q.casefold()}%"
        stmt = stmt.where(
            or_(
                func.lower(Application.title).like(needle),
                func.lower(Application.company).like(needle),
                func.lower(Application.location).like(needle),
                func.lower(Application.notes).like(needle),
                func.lower(Application.jd_text).like(needle),
                func.lower(Application.contact).like(needle),
            )
        )
    return stmt


def order_applications(stmt: Select, sort: str) -> Select:
    if sort == "oldest":
        return stmt.order_by(Application.applied_at.asc(), Application.id.asc())
    if sort == "company":
        return stmt.order_by(
            func.lower(Application.company).asc().nulls_last(),
            Application.applied_at.desc(),
            Application.id.desc(),
        )
    if sort == "follow_up":
        return stmt.order_by(
            Application.follow_up_at.asc().nulls_last(),
            Application.applied_at.desc(),
            Application.id.desc(),
        )
    return stmt.order_by(Application.applied_at.desc(), Application.id.desc())


def count_applications(stmt: Select) -> Select:
    return select(func.count()).select_from(stmt.order_by(None).subquery())


async def application_summary(
    session: AsyncSession, today: date
) -> dict[str, object]:
    total = await session.scalar(select(func.count()).select_from(Application)) or 0
    rows = (
        await session.execute(
            select(Application.stage, func.count()).group_by(Application.stage)
        )
    ).all()
    by_stage = {str(stage): int(count) for stage, count in rows}
    active = sum(by_stage.get(stage, 0) for stage in ACTIVE_STAGES)
    follow_ups_due = (
        await session.scalar(
            select(func.count())
            .select_from(Application)
            .where(
                Application.follow_up_at.is_not(None),
                Application.follow_up_at <= today.isoformat(),
                Application.stage.in_(FOLLOW_UP_STAGES),
            )
        )
        or 0
    )
    return {
        "total": int(total),
        "active": active,
        "by_stage": by_stage,
        "follow_ups_due": int(follow_ups_due),
    }
