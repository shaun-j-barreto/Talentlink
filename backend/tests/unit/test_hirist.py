from __future__ import annotations

from app.scrapers.hirist import (
    hirist_detail_url,
    hirist_search_url,
    parse_hirist_detail,
    parse_hirist_job,
    parse_hirist_search,
    pages_per_keyword,
)

ITEM = {
    "id": 1688747,
    "title": "BlackBuck - DevOps Engineer",
    "jobdesignation": "DevOps Engineer",
    "jobDetailUrl": "https://www.hirist.com/j/blackbuck-devops-engineer-1688747",
    "createdTimeMs": 1796811573534,
    "min": 1,
    "max": 3,
    "workFromHome": 0,
    "hideSal": 0,
    "minSal": 1200000,
    "maxSal": 1800000,
    "locations": [{"id": 3, "name": "Bangalore"}],
    "companyData": {"companyName": "Blackbuck"},
    "tags": [{"name": "DevOps"}, {"name": "AWS"}],
}


def test_search_url():
    url = hirist_search_url("devops", page=2, size=20)
    assert url.startswith("https://gladiator.hirist.com/job/search?")
    assert "query=devops" in url
    assert "page=2" in url


def test_detail_url():
    assert hirist_detail_url(1688747).endswith("jobcode=1688747")


def test_parse_job():
    job = parse_hirist_job(ITEM)
    assert job is not None
    assert job.external_id == "1688747"
    assert job.title == "DevOps Engineer"
    assert job.company == "Blackbuck"
    assert job.location == "Bangalore"
    assert job.experience_text == "1-3 yrs"
    assert job.remote == 0
    assert job.salary == "1200000 - 1800000"
    assert job.posted_at == "1796811573534"


def test_parse_search_and_detail():
    jobs = parse_hirist_search({"data": [ITEM, {"id": 1}]})
    assert len(jobs) == 1
    html = parse_hirist_detail({"data": {"introText": "<p>Run things.</p>"}})
    assert html == "<p>Run things.</p>"


def test_pages_per_keyword():
    assert pages_per_keyword(100, 2) == 3
    assert pages_per_keyword(20, 5) == 1
