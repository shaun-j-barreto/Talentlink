from __future__ import annotations

from app.schemas import DaysRecency, TodayRecency
from app.scrapers.linkedin import (
    linkedin_recency_seconds,
    linkedin_search_url,
    parse_linkedin_cards,
    parse_linkedin_detail,
    pages_per_keyword,
)

CARDS = """
<ul>
  <li>
    <div class="base-card base-search-card job-search-card"
         data-entity-urn="urn:li:jobPosting:4358234859">
      <a class="base-card__full-link"
         href="https://in.linkedin.com/jobs/view/devops-engineer-4358234859?position=1&amp;refId=x"></a>
      <h3 class="base-search-card__title">DevOps Engineer</h3>
      <h4 class="base-search-card__subtitle">Bluematrix</h4>
      <span class="job-search-card__location">India (Remote)</span>
      <time datetime="2026-12-09">2 days ago</time>
    </div>
  </li>
  <li><div class="base-card">no urn</div></li>
</ul>
"""

DETAIL = """
<div class="description__text">
  <section class="show-more-less-html" data-max-lines="5">
    <div class="show-more-less-html__markup">Build reliable platforms.</div>
  </section>
</div>
"""


def test_parse_cards():
    jobs = parse_linkedin_cards(CARDS)
    assert len(jobs) == 1
    job = jobs[0]
    assert job.external_id == "4358234859"
    assert job.title == "DevOps Engineer"
    assert job.company == "Bluematrix"
    assert job.location == "India (Remote)"
    assert job.remote == 1
    assert job.posted_at == "2026-12-09"
    assert "4358234859" in job.source_url


def test_parse_detail():
    html = parse_linkedin_detail(DETAIL)
    assert html is not None
    assert "Build reliable platforms." in html


def test_recency_and_urls():
    assert linkedin_recency_seconds(TodayRecency()) == 86_400
    assert linkedin_recency_seconds(DaysRecency(value=7)) == 604_800
    url = linkedin_search_url("devops", "India", 10, DaysRecency(value=7))
    assert "keywords=devops" in url
    assert "location=India" in url
    assert "start=10" in url
    assert "f_TPR=r604800" in url


def test_pages_per_keyword():
    assert pages_per_keyword(100, 1) == 10
    assert pages_per_keyword(100, 5) == 2
