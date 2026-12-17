from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base
from .utils import utc_now_iso


class Search(Base):
    __tablename__ = "searches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    params_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    started_at: Mapped[str | None] = mapped_column(String(32))
    finished_at: Mapped[str | None] = mapped_column(String(32))
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_searches_created_at", "created_at"),)


class PlatformRun(Base):
    __tablename__ = "platform_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    search_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("searches.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    jobs_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    jobs_matched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pages_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    diagnostics_json: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    error_class: Mapped[str | None] = mapped_column(String(32))
    started_at: Mapped[str | None] = mapped_column(String(32))
    finished_at: Mapped[str | None] = mapped_column(String(32))

    __table_args__ = (
        UniqueConstraint("search_id", "platform", name="uq_platform_runs_search_platform"),
        Index("ix_platform_runs_search", "search_id"),
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    merged_into_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="SET NULL")
    )
    company_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("companies.id", ondelete="SET NULL")
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(191))
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    title_norm: Mapped[str | None] = mapped_column(String(512))
    company: Mapped[str | None] = mapped_column(Text)
    company_norm: Mapped[str | None] = mapped_column(String(256))
    location: Mapped[str | None] = mapped_column(Text)
    location_norm: Mapped[str | None] = mapped_column(String(256))
    skills_text: Mapped[str | None] = mapped_column(Text)
    salary: Mapped[str | None] = mapped_column(Text)
    employment_type: Mapped[str | None] = mapped_column(String(64))
    experience_text: Mapped[str | None] = mapped_column(String(128))
    experience_min: Mapped[int | None] = mapped_column(Integer)
    experience_max: Mapped[int | None] = mapped_column(Integer)
    experience_source: Mapped[str | None] = mapped_column(String(16))
    salary_min_lpa: Mapped[float | None] = mapped_column(Float)
    salary_max_lpa: Mapped[float | None] = mapped_column(Float)
    salary_source: Mapped[str | None] = mapped_column(String(16))
    work_mode: Mapped[str | None] = mapped_column(String(16))
    remote: Mapped[int | None] = mapped_column(Integer)
    posted_at: Mapped[str | None] = mapped_column(String(40))
    posted_text: Mapped[str | None] = mapped_column(String(128))
    posted_confidence: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unknown"
    )
    description: Mapped[str | None] = mapped_column(Text)
    description_html: Mapped[str | None] = mapped_column(Text)
    jd_hash: Mapped[str | None] = mapped_column(String(40))
    jd_status: Mapped[str] = mapped_column(String(16), nullable=False, default="missing")
    apply_type: Mapped[str | None] = mapped_column(String(16))
    dedupe_key: Mapped[str | None] = mapped_column(String(256))
    group_key: Mapped[str | None] = mapped_column(String(256))
    risk_flags: Mapped[str | None] = mapped_column(Text)
    risk_level: Mapped[str | None] = mapped_column(String(8))
    is_agency: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ghost_score: Mapped[float | None] = mapped_column(Float)
    liveness_status: Mapped[str | None] = mapped_column(String(16))
    liveness_checked_at: Mapped[str | None] = mapped_column(String(32))
    first_seen_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    last_seen_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    raw_json: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("platform", "external_id", name="uq_jobs_platform_external"),
        UniqueConstraint("canonical_url", name="uq_jobs_canonical_url"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_platform", "platform"),
        Index("ix_jobs_company", "company"),
        Index("ix_jobs_company_norm", "company_norm"),
        Index("ix_jobs_company_id", "company_id"),
        Index("ix_jobs_location_norm", "location_norm"),
        Index("ix_jobs_title_norm", "title_norm"),
        Index("ix_jobs_dedupe_key", "dedupe_key"),
        Index("ix_jobs_group_key", "group_key"),
        Index("ix_jobs_jd_hash", "jd_hash"),
        Index("ix_jobs_risk_level", "risk_level"),
        Index("ix_jobs_is_agency", "is_agency"),
        Index("ix_jobs_liveness", "liveness_status"),
        Index("ix_jobs_merged_into", "merged_into_id"),
        Index("ix_jobs_experience_min", "experience_min"),
        Index("ix_jobs_salary_min", "salary_min_lpa"),
        Index("ix_jobs_work_mode", "work_mode"),
    )


class JobSource(Base):
    """One platform's copy of a logical job.

    A job can be listed on several portals at once. ``jobs`` holds the
    canonical record; this table keeps every source URL so the UI can offer
    each original posting and so platform filters still work after a merge.
    """

    __tablename__ = "job_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(191))
    source_url: Mapped[str | None] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    first_seen_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    last_seen_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    __table_args__ = (
        UniqueConstraint(
            "platform", "external_id", name="uq_job_sources_platform_external"
        ),
        Index("ix_job_sources_job_platform", "job_id", "platform"),
        Index("ix_job_sources_canonical_url", "canonical_url"),
    )


class Company(Base):
    """Company profile and cached verification evidence.

    ``confidence`` is a heuristic band (unknown/low/medium/high), never a
    "fake" verdict. ``user_verdict`` lets the user override the heuristic.
    """

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    name_norm: Mapped[str] = mapped_column(String(256), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(255))
    website_url: Mapped[str | None] = mapped_column(Text)
    careers_url: Mapped[str | None] = mapped_column(Text)
    linkedin_url: Mapped[str | None] = mapped_column(Text)
    ats_provider: Mapped[str | None] = mapped_column(String(64))
    employee_count: Mapped[int | None] = mapped_column(Integer)
    founded_year: Mapped[int | None] = mapped_column(Integer)
    funding_stage: Mapped[str | None] = mapped_column(String(64))
    total_raised_usd: Mapped[float | None] = mapped_column(Float)
    hq_location: Mapped[str | None] = mapped_column(Text)
    cin: Mapped[str | None] = mapped_column(String(32))
    gstin: Mapped[str | None] = mapped_column(String(32))
    ambitionbox_rating: Mapped[float | None] = mapped_column(Float)
    ambitionbox_reviews: Mapped[int | None] = mapped_column(Integer)
    glassdoor_rating: Mapped[float | None] = mapped_column(Float)
    glassdoor_reviews: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unknown"
    )
    risk_score: Mapped[float | None] = mapped_column(Float)
    signals_json: Mapped[str | None] = mapped_column(Text)
    user_verdict: Mapped[str] = mapped_column(
        String(16), nullable=False, default="none"
    )
    notes: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    __table_args__ = (
        Index("ix_companies_name_norm", "name_norm"),
        Index("ix_companies_domain", "domain"),
        Index("ix_companies_confidence", "confidence"),
    )



class SearchResult(Base):
    __tablename__ = "search_results"

    search_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("searches.id", ondelete="CASCADE"), primary_key=True
    )
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    match_score: Mapped[float | None] = mapped_column()
    matched_on: Mapped[str | None] = mapped_column(Text)
    is_new: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (Index("ix_results_search_score", "search_id", "match_score"),)


class JobState(Base):
    __tablename__ = "job_state"

    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    notes: Mapped[str | None] = mapped_column(Text)
    applied_at: Mapped[str | None] = mapped_column(String(32))
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)


class Application(Base):
    """A job the user applied to, tracked independently of searches.

    ``source_job_id`` links entries created from a search result. Manual
    entries leave it empty, so the tracker keeps working even if the original
    search is deleted.
    """

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_job_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("jobs.id", ondelete="SET NULL"), unique=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    job_url: Mapped[str | None] = mapped_column(Text, unique=True)
    location: Mapped[str | None] = mapped_column(Text)
    salary: Mapped[str | None] = mapped_column(Text)
    work_mode: Mapped[str | None] = mapped_column(String(16))
    employment_type: Mapped[str | None] = mapped_column(String(64))
    experience_text: Mapped[str | None] = mapped_column(String(128))
    jd_text: Mapped[str | None] = mapped_column(Text)
    applied_at: Mapped[str] = mapped_column(String(10), nullable=False)
    stage: Mapped[str] = mapped_column(String(16), nullable=False, default="applied")
    follow_up_at: Mapped[str | None] = mapped_column(String(10))
    contact: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(
        String(32), nullable=False, default=utc_now_iso
    )
    updated_at: Mapped[str] = mapped_column(
        String(32), nullable=False, default=utc_now_iso
    )

    __table_args__ = (
        Index("ix_applications_applied_at", "applied_at"),
        Index("ix_applications_stage", "stage"),
        Index("ix_applications_platform", "platform"),
        Index("ix_applications_follow_up_at", "follow_up_at"),
    )


class AppSetting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
