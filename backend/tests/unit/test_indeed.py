from __future__ import annotations

from app.schemas import DaysRecency, TodayRecency
from app.scrapers.indeed import (
    indeed_detail_url,
    indeed_fromage,
    indeed_search_url,
    parse_indeed_cards,
    parse_indeed_jd,
    parse_indeed_results,
    pages_per_keyword,
)

RESULTS = [
    {
        "jobkey": "f1fd3fd64af5da16",
        "displayTitle": "DevOps Engineer",
        "company": "Nespresso",
        "formattedLocation": "Bengaluru, Karnataka",
        "formattedRelativeTime": "7 days ago",
        "pubDate": 1796623200000,
        "remoteLocation": False,
        "indeedApplyable": True,
        "salarySnippet": {"currency": "INR", "text": "₹15,00,000 - ₹18,00,000 a year"},
        "jobTypes": [],
    },
    {"displayTitle": "Missing key"},
]

CARDS = """
<div class="job_seen_beacon">
  <h3 class="jobTitle"><a class="jcs-JobTitle" data-jk="abcdef123456"
      href="/rc/clk?jk=abcdef123456">Platform Engineer</a></h3>
  <span data-testid="company-name">Acme</span>
  <div data-testid="text-location">Remote</div>
</div>
"""

DETAIL = """
<div class="react-native-html-content simple-job-description-html">
  <p>Own the platform.</p>
</div>
"""


def test_parse_results():
    jobs = parse_indeed_results(RESULTS)
    assert len(jobs) == 1
    job = jobs[0]
    assert job.external_id == "f1fd3fd64af5da16"
    assert job.title == "DevOps Engineer"
    assert job.company == "Nespresso"
    assert job.salary == "₹15,00,000 - ₹18,00,000 a year"
    assert job.posted_at == "1796623200000"
    assert job.apply_type == "easy"
    assert job.source_url == indeed_detail_url("f1fd3fd64af5da16")


def test_parse_cards_fallback():
    jobs = parse_indeed_cards(CARDS)
    assert len(jobs) == 1
    assert jobs[0].external_id == "abcdef123456"
    assert jobs[0].title == "Platform Engineer"
    assert jobs[0].company == "Acme"
    assert jobs[0].remote == 1


def test_parse_jd():
    html = parse_indeed_jd(DETAIL)
    assert html is not None
    assert "Own the platform." in html


def test_fromage_and_url():
    assert indeed_fromage(TodayRecency()) == 1
    assert indeed_fromage(DaysRecency(value=10)) == 14
    url = indeed_search_url("devops", "Bengaluru", 15, DaysRecency(value=7))
    assert "q=devops" in url
    assert "l=Bengaluru" in url
    assert "start=15" in url
    assert "fromage=7" in url


def test_pages_per_keyword():
    assert pages_per_keyword(100, 1) == 7
    assert pages_per_keyword(100, 5) == 2
