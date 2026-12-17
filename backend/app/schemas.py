from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from .platforms import PLATFORM_IDS


# ---------------------------------------------------------------------------
# Recency
# ---------------------------------------------------------------------------


class TodayRecency(BaseModel):
    type: Literal["today"] = "today"


class HoursRecency(BaseModel):
    type: Literal["hours"] = "hours"
    value: int = Field(ge=1, le=720)


class DaysRecency(BaseModel):
    type: Literal["days"] = "days"
    value: int = Field(ge=1, le=365)


class CustomRecency(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    type: Literal["custom"] = "custom"
    from_: date = Field(alias="from")
    to: date

    @model_validator(mode="after")
    def _ordered(self) -> "CustomRecency":
        if self.to < self.from_:
            raise ValueError("'to' must be on or after 'from'")
        return self


Recency = Annotated[
    Union[TodayRecency, HoursRecency, DaysRecency, CustomRecency],
    Field(discriminator="type"),
]


def default_recency() -> DaysRecency:
    return DaysRecency(value=7)


# ---------------------------------------------------------------------------
# Search input
# ---------------------------------------------------------------------------


def _clean_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, (list, tuple, set)):
        raise ValueError("expected a list of strings")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in value:
        if item is None:
            continue
        text = str(item).strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    return cleaned


class SearchFilters(BaseModel):
    title_include: list[str] = Field(default_factory=list)
    title_exclude: list[str] = Field(default_factory=list)
    companies_include: list[str] = Field(default_factory=list)
    companies_exclude: list[str] = Field(default_factory=list)
    skills_any: list[str] = Field(default_factory=list)
    skills_all: list[str] = Field(default_factory=list)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    include_unknown_dates: bool = False

    _normalize_lists = field_validator(
        "title_include",
        "title_exclude",
        "companies_include",
        "companies_exclude",
        "skills_any",
        "skills_all",
        mode="before",
    )(_clean_string_list)


class SearchParams(BaseModel):
    keywords: list[str] = Field(min_length=1, max_length=20)
    location: str | None = "India"
    locations: list[str] = Field(default_factory=list, max_length=20)
    recency: Recency = Field(default_factory=default_recency)
    platforms: list[str] = Field(default_factory=lambda: ["naukri"])
    experience_min: int | None = Field(default=None, ge=0, le=60)
    experience_max: int | None = Field(default=None, ge=0, le=60)
    remote: bool | None = None
    filters: SearchFilters = Field(default_factory=SearchFilters)
    jd: Literal["none", "lazy", "eager"] = "lazy"
    max_per_platform: int = Field(default=100, ge=1, le=500)

    @model_validator(mode="after")
    def _experience_order(self) -> "SearchParams":
        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_min > self.experience_max
        ):
            raise ValueError("experience_min cannot exceed experience_max")
        return self

    @field_validator("keywords", mode="before")
    @classmethod
    def _normalize_keywords(cls, value: Any) -> list[str]:
        return _clean_string_list(value)

    @field_validator("location")
    @classmethod
    def _normalize_location(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("platforms", mode="before")
    @classmethod
    def _normalize_platforms(cls, value: Any) -> list[str]:
        cleaned = _clean_string_list(value)
        unknown = [p for p in cleaned if p not in PLATFORM_IDS]
        if unknown:
            raise ValueError(f"unsupported platform(s): {', '.join(unknown)}")
        if not cleaned:
            raise ValueError("select at least one platform")
        return cleaned


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------


class SearchPlatformOut(BaseModel):
    id: int
    platform: str
    status: str
    jobs_found: int = 0
    jobs_matched: int = 0
    pages_fetched: int = 0
    diagnostics: dict[str, Any] | None = None
    error: str | None = None
    error_class: str | None = None
    started_at: str | None = None
    finished_at: str | None = None


class SearchOut(BaseModel):
    id: str
    params: SearchParams
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    result_count: int = 0
    new_count: int = 0
    platforms: list[SearchPlatformOut] = Field(default_factory=list)


class SearchCreated(BaseModel):
    search_id: str
    status: str


class JobSummary(BaseModel):
    id: int
    platform: str
    title: str
    company: str | None = None
    location: str | None = None
    salary: str | None = None
    employment_type: str | None = None
    experience_text: str | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    experience_source: Literal["structured", "jd"] | None = None
    salary_min_lpa: float | None = None
    salary_max_lpa: float | None = None
    salary_source: Literal["structured", "jd"] | None = None
    remote: int | None = None
    posted_at: str | None = None
    posted_text: str | None = None
    posted_confidence: str = "unknown"
    canonical_url: str
    apply_type: str | None = None
    jd_status: str = "missing"
    liveness_status: str = "unknown"
    risk_level: str | None = None
    risk_flags: list[str] = Field(default_factory=list)
    source_platforms: list[str] = Field(default_factory=list)
    company_id: int | None = None
    company_confidence: str | None = None
    first_seen_at: str
    match_score: float | None = None
    matched_on: dict[str, Any] | None = None
    is_new: bool = True
    status: str = "new"


class JobSourceOut(BaseModel):
    platform: str
    source_url: str | None = None
    canonical_url: str


class JobDetail(JobSummary):
    source_url: str | None = None
    external_id: str | None = None
    description: str | None = None
    description_html: str | None = None
    notes: str | None = None
    last_seen_at: str
    application_id: int | None = None
    sources: list[JobSourceOut] = Field(default_factory=list)


class JobsPage(BaseModel):
    items: list[JobSummary]
    total: int
    limit: int
    offset: int


class JobPatch(BaseModel):
    status: Literal["new", "saved", "applied", "hidden", "rejected"] | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _has_change(self) -> "JobPatch":
        if not self.model_fields_set:
            raise ValueError("provide status and/or notes")
        return self


class JobStateOut(BaseModel):
    job_id: int
    status: str
    notes: str | None = None
    applied_at: str | None = None
    updated_at: str


# ---------------------------------------------------------------------------
# Application tracker
# ---------------------------------------------------------------------------

ApplicationStage = Literal[
    "applied", "screening", "interview", "offer", "rejected", "withdrawn"
]


class ApplicationInput(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    platform: str = Field(default="other", min_length=1, max_length=32)
    job_url: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=300)
    salary: str | None = Field(default=None, max_length=200)
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"] | None = None
    employment_type: Literal[
        "full-time", "contract", "internship", "part-time", "unknown"
    ] | None = None
    experience_text: str | None = Field(default=None, max_length=128)
    jd_text: str | None = None
    applied_at: date = Field(default_factory=date.today)
    stage: ApplicationStage = "applied"
    follow_up_at: date | None = None
    contact: str | None = Field(default=None, max_length=500)
    notes: str | None = None

    @field_validator("company", "location", "salary", "experience_text", "job_url")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("title", "platform")
    @classmethod
    def _required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("is required")
        return value

    @field_validator("job_url")
    @classmethod
    def _http_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def _follow_up_after_apply(self) -> "ApplicationInput":
        if self.follow_up_at and self.follow_up_at < self.applied_at:
            raise ValueError("follow_up_at must be on or after applied_at")
        return self


class ApplicationCreate(ApplicationInput):
    pass


class ApplicationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    platform: str | None = Field(default=None, min_length=1, max_length=32)
    job_url: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=300)
    salary: str | None = Field(default=None, max_length=200)
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"] | None = None
    employment_type: Literal[
        "full-time", "contract", "internship", "part-time", "unknown"
    ] | None = None
    experience_text: str | None = Field(default=None, max_length=128)
    jd_text: str | None = None
    applied_at: date | None = None
    stage: ApplicationStage | None = None
    follow_up_at: date | None = None
    contact: str | None = Field(default=None, max_length=500)
    notes: str | None = None

    @field_validator("company", "location", "salary", "experience_text", "job_url")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("title", "platform")
    @classmethod
    def _required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("is required")
        return value

    @field_validator("job_url")
    @classmethod
    def _http_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def _has_change(self) -> "ApplicationUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field")
        return self


class ApplicationOut(BaseModel):
    id: int
    source_job_id: int | None = None
    title: str
    company: str | None = None
    platform: str
    job_url: str | None = None
    location: str | None = None
    salary: str | None = None
    work_mode: str | None = None
    employment_type: str | None = None
    experience_text: str | None = None
    jd_text: str | None = None
    applied_at: date
    stage: str
    follow_up_at: date | None = None
    contact: str | None = None
    notes: str | None = None
    created_at: str
    updated_at: str


class ApplicationsPage(BaseModel):
    items: list[ApplicationOut]
    total: int
    limit: int
    offset: int


class ApplicationSummary(BaseModel):
    total: int
    active: int
    by_stage: dict[str, int] = Field(default_factory=dict)
    follow_ups_due: int = 0


class CompanyOut(BaseModel):
    id: int
    name: str
    name_norm: str
    domain: str | None = None
    website_url: str | None = None
    careers_url: str | None = None
    linkedin_url: str | None = None
    ats_provider: str | None = None
    employee_count: int | None = None
    founded_year: int | None = None
    funding_stage: str | None = None
    total_raised_usd: float | None = None
    hq_location: str | None = None
    cin: str | None = None
    gstin: str | None = None
    ambitionbox_rating: float | None = None
    ambitionbox_reviews: int | None = None
    glassdoor_rating: float | None = None
    glassdoor_reviews: int | None = None
    confidence: str = "unknown"
    risk_score: float | None = None
    signals: dict[str, Any] = Field(default_factory=dict)
    user_verdict: str = "none"
    notes: str | None = None
    last_checked_at: str | None = None
    job_count: int = 0


class CompanyRefreshIn(BaseModel):
    checks: list[Literal["domain"]] = Field(default_factory=list)


class CompanyPatch(BaseModel):
    user_verdict: Literal["none", "verified", "blocked"] | None = None
    notes: str | None = None
    website_url: str | None = Field(default=None, max_length=2000)
    careers_url: str | None = Field(default=None, max_length=2000)
    linkedin_url: str | None = Field(default=None, max_length=2000)
    cin: str | None = Field(default=None, max_length=32)
    gstin: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def _has_change(self) -> "CompanyPatch":
        if not self.model_fields_set:
            raise ValueError("provide at least one field")
        return self


class PlatformOut(BaseModel):
    id: str
    label: str
    short: str
    requires_login: bool
    server_side_recency: bool
    max_keywords: int = 5
    implemented: bool
    dev_only: bool = False
    note: str = ""


class SessionOut(BaseModel):
    platform: str
    label: str
    status: Literal["saved", "missing"]
    requires_login: bool
    storage: str | None = None
    login_state: Literal["idle", "running", "saved", "failed"] = "idle"
    login_message: str | None = None
    access: Literal["required", "optional", "none"] = "none"
    implemented: bool = False
    saved_at: str | None = None
    expires_at: str | None = None
    expired: bool = False
    logged_in: bool = False


class SessionImportIn(BaseModel):
    raw: str = Field(min_length=1, max_length=1_000_000)
    browser: str | None = Field(default=None, max_length=40)


class SessionImportOut(BaseModel):
    session: SessionOut
    imported: int


class ScoringWeights(BaseModel):
    title: float = Field(default=0.40, ge=0.0, le=1.0)
    skills: float = Field(default=0.35, ge=0.0, le=1.0)
    location: float = Field(default=0.15, ge=0.0, le=1.0)
    recency: float = Field(default=0.10, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _non_zero(self) -> "ScoringWeights":
        if self.title + self.skills + self.location + self.recency <= 0:
            raise ValueError("at least one scoring weight must be greater than zero")
        return self


class DefaultsSettings(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    location: str = "India"
    recency: Recency = Field(default_factory=default_recency)
    platforms: list[str] = Field(default_factory=lambda: ["naukri"])
    max_per_platform: int = Field(default=100, ge=1, le=500)
    jd_mode: Literal["none", "lazy", "eager"] = "lazy"

    @field_validator("keywords", mode="before")
    @classmethod
    def _normalize_keywords(cls, value: Any) -> list[str]:
        return _clean_string_list(value)

    @field_validator("platforms", mode="before")
    @classmethod
    def _normalize_platforms(cls, value: Any) -> list[str]:
        cleaned = _clean_string_list(value)
        unknown = [p for p in cleaned if p not in PLATFORM_IDS]
        if unknown:
            raise ValueError(f"unsupported platform(s): {', '.join(unknown)}")
        return cleaned or ["naukri"]


class FilterDefaults(BaseModel):
    title_include: list[str] = Field(default_factory=list)
    title_exclude: list[str] = Field(default_factory=list)
    companies_include: list[str] = Field(default_factory=list)
    companies_exclude: list[str] = Field(default_factory=list)
    skills_any: list[str] = Field(default_factory=list)
    skills_all: list[str] = Field(default_factory=list)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    include_unknown_dates: bool = False

    _normalize_lists = field_validator(
        "title_include",
        "title_exclude",
        "companies_include",
        "companies_exclude",
        "skills_any",
        "skills_all",
        mode="before",
    )(_clean_string_list)


class AppSettings(BaseModel):
    defaults: DefaultsSettings = Field(default_factory=DefaultsSettings)
    filters: FilterDefaults = Field(default_factory=FilterDefaults)
    scoring: ScoringWeights = Field(default_factory=ScoringWeights)


class HealthOut(BaseModel):
    status: str
    version: str
    timezone: str
