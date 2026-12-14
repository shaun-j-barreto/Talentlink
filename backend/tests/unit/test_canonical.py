from __future__ import annotations

import pytest

from app.services.canonical import canonicalize, dedupe_key


@pytest.mark.parametrize(
    ("platform", "url", "expected_url", "expected_id"),
    [
        (
            "linkedin",
            "https://www.linkedin.com/jobs/view/3912345678/?trk=public_jobs",
            "https://www.linkedin.com/jobs/view/3912345678/",
            "3912345678",
        ),
        (
            "linkedin",
            "https://www.linkedin.com/jobs/search/?currentJobId=3912345678&keywords=devops",
            "https://www.linkedin.com/jobs/view/3912345678/",
            "3912345678",
        ),
        (
            "naukri",
            "https://www.naukri.com/job-listings-devops-engineer-acme-123456789?src=jobsearchDesk",
            "https://www.naukri.com/job-listings-devops-engineer-acme-123456789",
            "123456789",
        ),
        (
            "indeed",
            "https://in.indeed.com/viewjob?jk=abcdef123456&vjs=3&tk=1",
            "https://in.indeed.com/viewjob?jk=abcdef123456",
            "abcdef123456",
        ),
        (
            "indeed",
            "https://in.indeed.com/rc/clk?jk=abcdef123456&from=serp",
            "https://in.indeed.com/viewjob?jk=abcdef123456",
            "abcdef123456",
        ),
        (
            "wellfound",
            "https://wellfound.com/jobs/1234567-senior-devops-engineer?utm_source=jobs",
            "https://wellfound.com/jobs/1234567-senior-devops-engineer",
            "1234567",
        ),
        (
            "hirist",
            "https://www.hirist.tech/j/devops-engineer-12345?ref=listing",
            "https://www.hirist.tech/j/devops-engineer-12345",
            "12345",
        ),
        (
            "glassdoor",
            "https://www.glassdoor.co.in/job-listing/devops-engineer-acme-JV123.htm"
            "?jobListingId=987654321&pos=1",
            "https://www.glassdoor.co.in/job-listing/devops-engineer-acme-JV123.htm"
            "?jobListingId=987654321",
            "987654321",
        ),
        (
            "instahyre",
            "https://www.instahyre.com/opportunity/12345/?ref=search",
            "https://www.instahyre.com/opportunity/12345",
            "12345",
        ),
        (
            "cutshort",
            "https://cutshort.io/job/devops-engineer-12345?utm_source=x",
            "https://cutshort.io/job/devops-engineer-12345",
            "12345",
        ),
        (
            "fake",
            "https://demo.local/jobs/devops-acme-1?utm_source=demo&ref=listing",
            "https://demo.local/jobs/devops-acme-1",
            None,
        ),
    ],
)
def test_canonicalize(platform, url, expected_url, expected_id):
    canonical, external_id = canonicalize(platform, url)
    assert canonical == expected_url
    assert external_id == expected_id


def test_canonicalize_uses_external_id_for_linkedin():
    canonical, external_id = canonicalize(
        "linkedin",
        "https://www.linkedin.com/jobs/view/?trackingId=abc",
        "urn:li:jobPosting:4012345678",
    )
    assert external_id == "4012345678"
    assert canonical == "https://www.linkedin.com/jobs/view/4012345678/"


def test_dedupe_key_is_stable():
    first = dedupe_key("Senior DevOps Engineer", "Acme Systems", "Bengaluru")
    second = dedupe_key("senior devops engineer", "ACME systems", "Bengaluru")
    assert first == second
    assert first.startswith("acme systems|senior devops engineer")
