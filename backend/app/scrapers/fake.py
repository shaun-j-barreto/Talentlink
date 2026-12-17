from __future__ import annotations

import asyncio
import re

from ..schemas import SearchParams
from .base import RawJob
from .protocol import AdapterContext, ProgressCallback

_COMPANIES = [
    "Acme Systems",
    "Northwind Labs",
    "Contoso Cloud",
    "Initech",
    "Globex",
    "Umbrella Data",
    "Hooli",
    "Stark Industries",
]

_LOCATIONS = [
    "Bengaluru, Karnataka",
    "Hyderabad, Telangana",
    "Pune, Maharashtra",
    "Remote (India)",
    "Gurugram, Haryana",
    "Chennai, Tamil Nadu",
]

_AGES = [
    "2 hours ago",
    "Today",
    "1 day ago",
    "2 days ago",
    "3 days ago",
    "5 days ago",
    "6 days ago",
    "12 days ago",
    "30+ days ago",
    "",
]

_SKILL_SETS = [
    ("kubernetes", "terraform", "aws", "docker"),
    ("python", "django", "postgresql", "redis"),
    ("react", "typescript", "next.js", "tailwind"),
    ("spark", "airflow", "python", "snowflake"),
    ("go", "grpc", "kubernetes", "observability"),
]


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "job"


def _title_case(value: str) -> str:
    value = value.strip()
    if not value:
        return "Software"
    return value[0].upper() + value[1:]


class FakeAdapter:
    """Deterministic sample data used to exercise the full pipeline."""

    name = "fake"

    def __init__(self, delay: float = 0.05, total: int = 24):
        self.delay = delay
        self.total = total

    async def search(
        self,
        params: SearchParams,
        ctx: AdapterContext,
        progress: ProgressCallback | None = None,
    ) -> list[RawJob]:
        keyword = params.keywords[0] if params.keywords else "Software"
        ctx.note_keywords(len(params.keywords), 1 if params.keywords else 0)
        base = _title_case(keyword)
        roles = [
            base,
            f"Senior {base}",
            f"Lead {base}",
            f"{base} Specialist",
            "Platform Engineer",
            "Site Reliability Engineer",
            "Data Engineer",
            "Frontend Engineer",
        ]
        count = min(self.total, params.max_per_platform)
        jobs: list[RawJob] = []

        for index in range(count):
            title = roles[index % len(roles)]
            company = _COMPANIES[index % len(_COMPANIES)]
            location = _LOCATIONS[(index * 2 + 1) % len(_LOCATIONS)]
            skills = _SKILL_SETS[index % len(_SKILL_SETS)]
            salary = f"₹{14 + (index % 8) * 3}–{20 + (index % 8) * 3} LPA"
            age = _AGES[index % len(_AGES)]
            description = (
                f"{company} is hiring a {title} for its {location} team.\n\n"
                "You will design, build and operate reliable platforms used by "
                "millions of customers. The team works in small iterations, "
                "owns its services in production and values clear communication.\n\n"
                f"Required skills: {', '.join(skills)}.\n"
                "Hybrid schedule with at least two days per week in the office. "
                "Interview process: screening, technical deep-dive, team fit."
            )
            description_html = (
                f"<p>{company} is hiring a <strong>{title}</strong> for its "
                f"{location} team.</p>"
                "<p>You will design, build and operate reliable platforms used by "
                "millions of customers. The team works in small iterations, owns "
                "its services in production and values clear communication.</p>"
                f"<p><strong>Required skills:</strong> {', '.join(skills)}.</p>"
                "<ul><li>Hybrid schedule, two days per week in the office</li>"
                "<li>Screening, technical deep-dive, team fit</li></ul>"
            )
            job = RawJob(
                platform=self.name,
                external_id=f"demo-{index + 1}",
                title=title,
                company=company,
                location=location,
                salary=salary,
                employment_type="Full-time",
                experience_text=f"{2 + index % 6}–{4 + index % 6} yrs",
                remote=1 if "Remote" in location or index % 7 == 0 else 0,
                posted_text=age or None,
                description=description,
                description_html=description_html,
                apply_type="easy" if index % 3 == 0 else "external",
                source_url=(
                    f"https://demo.local/jobs/{_slug(title)}-{company.split()[0].lower()}"
                    f"-{index + 1}?utm_source=demo&ref=listing"
                ),
                raw={"demo": True, "index": index, "skills": skills},
            )
            jobs.append(job)

            if (index + 1) % 8 == 0:
                if progress:
                    await progress((index + 1) // 8, len(jobs))
                if ctx.cancelled:
                    break
                if self.delay:
                    await asyncio.sleep(self.delay)

        if progress:
            await progress(max(1, (len(jobs) + 7) // 8), len(jobs))
        return jobs
