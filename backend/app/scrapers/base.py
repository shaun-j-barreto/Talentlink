from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..schemas import SearchParams


@dataclass(slots=True)
class RawJob:
    platform: str
    title: str
    source_url: str
    external_id: str | None = None
    company: str | None = None
    location: str | None = None
    salary: str | None = None
    employment_type: str | None = None
    experience_text: str | None = None
    remote: int | None = None
    posted_text: str | None = None
    posted_at: str | None = None
    description: str | None = None
    description_html: str | None = None
    apply_type: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class IngestStats:
    scraped: int = 0
    matched: int = 0
    new: int = 0
    skipped: int = 0
    diagnostics: dict[str, int] = field(default_factory=dict)

    def add(self, other: "IngestStats") -> None:
        self.scraped += other.scraped
        self.matched += other.matched
        self.new += other.new
        self.skipped += other.skipped
        for key, value in other.diagnostics.items():
            self.diagnostics[key] = self.diagnostics.get(key, 0) + value


__all__ = ["RawJob", "IngestStats", "SearchParams"]
