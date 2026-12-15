from __future__ import annotations

import pytest

from app.services.attributes import (
    experience_overlaps,
    parse_employment_type,
    parse_experience,
    parse_salary,
    parse_work_mode,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("3-8 Yrs", (3, 8)),
        ("2–4 yrs", (2, 4)),
        ("3 to 9 years", (3, 9)),
        ("5+ years", (5, None)),
        ("At least 3 years", (3, None)),
        ("5 years", (5, 5)),
        ("Fresher", (0, 0)),
        ("Not disclosed", (None, None)),
        ("", (None, None)),
        ("8-3 Yrs", (3, 8)),
        ("61-70 Yrs", (None, None)),
    ],
)
def test_parse_experience(value, expected):
    assert parse_experience(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("₹29–35 LPA", (29.0, 35.0)),
        ("18-20 Lacs PA", (18.0, 20.0)),
        ("20-25 Lacs PA", (20.0, 25.0)),
        ("3-6 Lakhs", (3.0, 6.0)),
        ("₹1.2-1.5 Cr", (120.0, 150.0)),
        ("₹ 3,00,000 - ₹ 5,00,000 P.A.", (3.0, 5.0)),
        ("50000-80000 per month", (6.0, 9.6)),
        ("50k-80k per month", (6.0, 9.6)),
        ("8-12 LPA", (8.0, 12.0)),
        ("10 Lacs", (10.0, 10.0)),
        ("Not disclosed", (None, None)),
        ("Not listed", (None, None)),
        ("", (None, None)),
    ],
)
def test_parse_salary(value, expected):
    assert parse_salary(value) == expected


@pytest.mark.parametrize(
    ("req_min", "req_max", "job_min", "job_max", "expected"),
    [
        (None, None, 3, 8, True),
        (3, 6, 2, 4, True),
        (3, 6, 5, 8, True),
        (3, 6, 7, 10, False),
        (3, 6, 0, 2, False),
        (3, None, 3, None, True),
        (3, None, 2, 2, False),
        (None, 5, 4, None, True),
        (None, 5, 6, 8, False),
        (3, 6, None, None, True),
    ],
)
def test_experience_overlaps(req_min, req_max, job_min, job_max, expected):
    assert experience_overlaps(req_min, req_max, job_min, job_max) is expected


@pytest.mark.parametrize(
    ("location", "remote", "expected"),
    [
        ("Remote (India)", None, "remote"),
        ("Work from home", None, "remote"),
        ("Hybrid - Bengaluru", None, "hybrid"),
        ("Bengaluru, India", 0, "onsite"),
        (None, 1, "remote"),
        (None, None, "unknown"),
    ],
)
def test_parse_work_mode(location, remote, expected):
    assert parse_work_mode(location, remote) == expected


@pytest.mark.parametrize(
    ("title", "raw", "description", "expected"),
    [
        ("Senior Engineer", "Full-time", None, "full-time"),
        ("Contract DevOps Engineer", None, None, "contract"),
        ("Software Intern", None, None, "internship"),
        ("Engineer", None, "Part-time role", "part-time"),
        ("Engineer", None, "Build systems.", None),
        ("Consultant", None, None, "contract"),
    ],
)
def test_parse_employment_type(title, raw, description, expected):
    assert parse_employment_type(title, raw, description) == expected
