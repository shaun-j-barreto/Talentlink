from __future__ import annotations

from app.models import Job
from app.services.applications import _snapshot_fields


def _job(**overrides) -> Job:
    values = {
        "platform": "fake",
        "title": "Platform Engineer",
        "canonical_url": "https://example.test/jobs/1",
    }
    values.update(overrides)
    return Job(**values)


def test_snapshot_formats_ranges_extracted_from_a_description():
    job = _job(
        experience_min=3,
        experience_max=5,
        experience_source="jd",
        salary_min_lpa=12.0,
        salary_max_lpa=18.0,
        salary_source="jd",
    )
    fields = _snapshot_fields(job)
    assert fields["experience_text"] == "3-5 yrs"
    assert fields["salary"] == "₹12-18 LPA"


def test_snapshot_formats_open_ended_ranges():
    job = _job(
        experience_min=5,
        experience_source="jd",
        salary_min_lpa=15.0,
        salary_source="jd",
    )
    fields = _snapshot_fields(job)
    assert fields["experience_text"] == "5+ yrs"
    assert fields["salary"] == "₹15 LPA+"


def test_snapshot_prefers_structured_text():
    job = _job(
        experience_text="3–5 Yrs",
        experience_min=3,
        experience_max=5,
        salary="₹18–25 LPA",
        salary_min_lpa=18.0,
        salary_max_lpa=25.0,
    )
    fields = _snapshot_fields(job)
    assert fields["experience_text"] == "3–5 Yrs"
    assert fields["salary"] == "₹18–25 LPA"
