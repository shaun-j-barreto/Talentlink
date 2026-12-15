from __future__ import annotations

import pytest

from app.services.jd_extraction import extract_experience, extract_salary


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Experience: 3-5 years", (3, 5)),
        ("4 to 7 yrs of experience required", (4, 7)),
        ("5+ years of experience in DevOps", (5, None)),
        ("Minimum 2 years experience", (2, None)),
        ("At least 3 years of hands-on experience", (3, None)),
        ("3 years experience with AWS", (3, 3)),
        ("Freshers welcome", (0, 0)),
        ("0-2 years of experience", (0, 2)),
        ("Requirements:\n3-5 years\nKubernetes", (3, 5)),
        ("Desired skills\n5+ years\nJava", (5, None)),
        ("Company established 10 years ago", None),
        ("We have been in business for 12 years", None),
        ("Team of 5 engineers", None),
        ("Notice period: 2 months", None),
        ("Contract duration: 12 months", None),
        ("The company is 20 years old", None),
    ],
)
def test_experience_extraction(text, expected):
    assert extract_experience(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Salary: ₹8-12 LPA", (8.0, 12.0)),
        ("CTC: 12 to 18 lakhs per annum", (12.0, 18.0)),
        ("Compensation: up to 20 LPA", (20.0, 20.0)),
        ("Salary from 15 LPA", (15.0, None)),
        ("₹80,000 per month", (9.6, 9.6)),
        ("₹50,000 - ₹80,000 per month", (6.0, 9.6)),
        ("₹8,00,000 - ₹12,00,000 per annum", (8.0, 12.0)),
        ("15-20 LPA", (15.0, 20.0)),
        ("₹8 - ₹12 LPA", (8.0, 12.0)),
        ("Salary: 1.2-1.8 crore", (120.0, 180.0)),
        ("Salary: ₹30k - ₹50k per month", (3.6, 6.0)),
        ("Pay: 40k per month", (4.8, 4.8)),
        ("Not disclosed", None),
        ("Project budget of ₹50 lakh", None),
        ("Funding of 10 crore", None),
        ("Revenue target 10-15 LPA", None),
        ("Competitive salary", None),
    ],
)
def test_salary_extraction(text, expected):
    assert extract_salary(text) == expected


def test_extraction_ignores_empty_text():
    assert extract_experience(None) is None
    assert extract_experience("") is None
    assert extract_salary(None) is None
    assert extract_salary("") is None
