from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.schemas import CustomRecency, DaysRecency, HoursRecency, TodayRecency
from app.scrapers.naukri import (
    NaukriAdapter,
    SearchPage,
    _augment_location,
    naukri_job_age,
    naukri_search_url,
    pages_per_keyword,
    parse_naukri_job,
    parse_naukri_response,
    with_page_number,
)
from app.scrapers.protocol import AdapterContext

CREATED = int(datetime(2026, 12, 10, 17, 16, 37, tzinfo=timezone.utc).timestamp() * 1000)


def job(index: int, **overrides):
    job_id = str(1000 + index)
    payload = {
        "jobId": job_id,
        "title": f"Platform Engineer {index}",
        "companyName": "Acme Systems",
        "jdURL": f"/job-listings/platform-engineer-acme-{job_id}",
        "createdDate": CREATED,
        "footerPlaceholderLabel": "3 Days Ago",
        "placeholders": [
            {"type": "experience", "label": "3-8 Yrs"},
            {"type": "salary", "label": "Not disclosed"},
            {"type": "location", "label": "Bengaluru"},
        ],
        "jobDescription": "<p>Build reliable platforms.</p>",
        "tagsAndSkills": "Kubernetes,AWS",
        "companyApplyJob": False,
        "mode": "jp",
    }
    payload.update(overrides)
    return payload


def response(*jobs):
    return {"jobDetails": list(jobs), "noOfJobs": len(jobs)}


class FakeSession:
    def __init__(self, pages):
        self.pages = pages
        self.loaded_urls: list[str] = []
        self.page_numbers: list[int] = []

    async def load_search(self, url: str) -> SearchPage:
        self.loaded_urls.append(url)
        return SearchPage(
            api_url="https://www.naukri.com/jobapi/v3/search?pageNo=1&jobAge=7",
            headers={"nkparam": "token"},
            data=self.pages[0],
        )

    async def fetch_page(self, api_url, headers, page_no):
        self.page_numbers.append(page_no)
        return self.pages[page_no - 1]


def factory(session: FakeSession):
    @asynccontextmanager
    async def build():
        yield session

    return build


def context(settings: Settings) -> AdapterContext:
    return AdapterContext(settings, asyncio.Event())


def params(**overrides):
    payload = {
        "keywords": ["devops"],
        "location": "India",
        "recency": DaysRecency(value=7),
        "platforms": ["naukri"],
        "max_per_platform": 100,
    }
    payload.update(overrides)
    from app.schemas import SearchParams

    return SearchParams(**payload)


def quiet_settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        nav_delay_min_ms=0,
        nav_delay_max_ms=0,
    )


@pytest.mark.parametrize(
    ("recency", "expected"),
    [
        (TodayRecency(), 1),
        (HoursRecency(value=5), 1),
        (HoursRecency(value=48), 3),
        (DaysRecency(value=1), 1),
        (DaysRecency(value=2), 3),
        (DaysRecency(value=7), 7),
        (DaysRecency(value=10), 15),
        (DaysRecency(value=30), 30),
        (DaysRecency(value=90), None),
        (CustomRecency.model_validate({"type": "custom", "from": "2026-12-01", "to": "2026-12-05"}), 7),
        (CustomRecency.model_validate({"type": "custom", "from": "2026-09-01", "to": "2026-10-15"}), None),
    ],
)
def test_job_age_buckets(recency, expected):
    assert naukri_job_age(recency) == expected


def test_search_url_uses_seo_path_and_params():
    assert (
        naukri_search_url(
            "Platform Engineer",
            "Bengaluru, Karnataka",
            job_age=7,
            experience_min=3,
            experience_max=8,
        )
        == "https://www.naukri.com/platform-engineer-jobs-in-bengaluru"
        "?jobAge=7&experience=3&expmax=8"
    )
    assert (
        naukri_search_url("SRE", None)
        == "https://www.naukri.com/sre-jobs-in-india"
    )
    assert (
        naukri_search_url("C++", "Remote (India)", job_age=1)
        == "https://www.naukri.com/c-plus-plus-jobs-in-remote?jobAge=1"
    )
    assert (
        naukri_search_url("devops", "Delhi NCR")
        == "https://www.naukri.com/devops-jobs-in-delhi-ncr"
    )
    assert (
        naukri_search_url("devops", "India", job_age=7, remote=True)
        == "https://www.naukri.com/devops-jobs-in-india?jobAge=7&wfhType=2"
    )
    remote_range = naukri_search_url(
        "devops",
        "India",
        job_age=7,
        experience_min=3,
        experience_max=6,
        remote=True,
    )
    assert "experience=3" not in remote_range
    assert "expmax=6" in remote_range
    assert "wfhType=2" in remote_range
    assert "wfhType" not in naukri_search_url(
        "devops", "India", job_age=7, remote=False
    )


def test_country_search_adds_india_to_city_labels():
    assert _augment_location("Bengaluru", "India") == "Bengaluru, India"
    assert _augment_location("Hybrid - Pune", "India") == "Hybrid - Pune, India"
    assert _augment_location("Remote", "Remote (India)") == "Remote"
    assert _augment_location("Bengaluru", "Bengaluru") == "Bengaluru"
    assert (
        _augment_location("Bengaluru, India", "India")
        == "Bengaluru, India"
    )


def test_with_page_number_replaces_existing():
    url = with_page_number(
        "https://www.naukri.com/jobapi/v3/search?jobAge=7&pageNo=1&sort=dd&jobAge=7",
        3,
    )
    assert "pageNo=3" in url
    assert "pageNo=1" not in url
    assert url.count("sort=dd") == 1
    assert url.count("jobAge=7") == 2
    assert url.count("noOfResults=20") == 1


def test_parse_job_maps_naukri_fields():
    parsed = parse_naukri_job(job(1))
    assert parsed is not None
    assert parsed.platform == "naukri"
    assert parsed.external_id == "1001"
    assert parsed.title == "Platform Engineer 1"
    assert parsed.company == "Acme Systems"
    assert parsed.location == "Bengaluru"
    assert parsed.salary is None  # "Not disclosed" is not useful noise
    assert parsed.experience_text == "3-8 Yrs"
    assert parsed.remote == 0
    assert parsed.posted_text == "3 Days Ago"
    assert parsed.posted_at == "2026-12-10T17:16:37+00:00"
    assert parsed.source_url == (
        "https://www.naukri.com/job-listings/platform-engineer-acme-1001"
    )
    assert parsed.apply_type == "easy"
    assert parsed.description_html == "<p>Build reliable platforms.</p>"


def test_parse_job_remote_and_external_apply():
    parsed = parse_naukri_job(
        job(2, placeholders=[{"type": "location", "label": "Remote (India)"}], companyApplyJob=True)
    )
    assert parsed is not None
    assert parsed.remote == 1
    assert parsed.apply_type == "external"

    hybrid = parse_naukri_job(
        job(3, placeholders=[{"type": "location", "label": "Hybrid - Pune"}])
    )
    assert hybrid is not None
    assert hybrid.remote == 0


def test_parse_job_can_skip_description():
    parsed = parse_naukri_job(job(4), include_description=False)
    assert parsed is not None
    assert parsed.description_html is None


def test_parse_job_skips_incomplete_rows():
    assert parse_naukri_job({}) is None
    assert parse_naukri_job({"jobId": "1", "title": "x"}) is None
    assert parse_naukri_job({"jobId": "1", "jdURL": "/x"}) is None
    assert parse_naukri_response({}) == []
    assert parse_naukri_response({"jobDetails": "nope"}) == []


def test_pages_per_keyword_budget():
    assert pages_per_keyword(100, 1) == 5
    assert pages_per_keyword(100, 3) == 2
    assert pages_per_keyword(1, 5) == 1
    assert pages_per_keyword(500, 1) == 25


async def test_adapter_paginates_dedupes_and_caps(tmp_path):
    pages = [
        response(*[job(i) for i in range(1, 21)]),
        response(*[job(i) for i in range(20, 40)]),
        response(*[job(i) for i in range(40, 60)]),
    ]
    session = FakeSession(pages)
    adapter = NaukriAdapter(session_factory=factory(session))
    progress: list[tuple[int, int]] = []

    async def report(pages_done: int, found: int) -> None:
        progress.append((pages_done, found))

    jobs = await adapter.search(
        params(max_per_platform=30), context(quiet_settings(tmp_path)), report
    )

    assert len(jobs) == 30
    assert len({job.external_id for job in jobs}) == 30
    assert session.page_numbers == [1, 2]
    assert progress == [(1, 20), (2, 30)]
    assert "devops-jobs-in-india?jobAge=7" in session.loaded_urls[0]


async def test_adapter_stops_on_short_page(tmp_path):
    session = FakeSession([response(*[job(i) for i in range(1, 6)])])
    adapter = NaukriAdapter(session_factory=factory(session))

    jobs = await adapter.search(
        params(), context(quiet_settings(tmp_path))
    )

    assert len(jobs) == 5
    assert session.page_numbers == [1]


async def test_adapter_shares_small_caps_across_keywords(tmp_path):
    pages = {
        "devops": response(*[job(i) for i in range(1, 21)]),
        "sre": response(*[job(i) for i in range(50, 70)]),
        "platform-engineer": response(*[job(i) for i in range(100, 120)]),
    }

    class KeywordSession:
        def __init__(self):
            self.loaded_urls: list[str] = []
            self.current: dict = {}

        async def load_search(self, url: str) -> SearchPage:
            self.loaded_urls.append(url)
            for slug, page in pages.items():
                if f"/{slug}-jobs" in url:
                    self.current = page
                    return SearchPage(
                        api_url="https://www.naukri.com/jobapi/v3/search?pageNo=1",
                        headers={},
                        data=page,
                    )
            raise AssertionError(f"unexpected URL: {url}")

        async def fetch_page(self, api_url, headers, page_no):
            return self.current

    session = KeywordSession()
    adapter = NaukriAdapter(session_factory=factory(session))

    jobs = await adapter.search(
        params(
            keywords=["devops", "sre", "platform engineer"],
            max_per_platform=20,
        ),
        context(quiet_settings(tmp_path)),
    )

    assert len(jobs) == 20
    assert len(session.loaded_urls) == 3
    assert {job.external_id for job in jobs[:7]} == {
        str(1000 + i) for i in range(1, 8)
    }
    assert {job.external_id for job in jobs[7:14]} == {
        str(1000 + i) for i in range(50, 57)
    }


async def test_adapter_dedupes_across_keywords(tmp_path):
    session = FakeSession([response(*[job(i) for i in range(1, 11)])])
    adapter = NaukriAdapter(session_factory=factory(session))

    jobs = await adapter.search(
        params(keywords=["devops", "sre"]), context(quiet_settings(tmp_path))
    )

    assert len(jobs) == 10
    assert len(session.loaded_urls) == 2
    assert session.loaded_urls[0] != session.loaded_urls[1]


async def test_adapter_caps_keywords(tmp_path):
    session = FakeSession([response(*[job(i) for i in range(1, 11)])])
    adapter = NaukriAdapter(session_factory=factory(session))

    await adapter.search(
        params(keywords=["a", "b", "c", "d", "e", "f", "g"]),
        context(quiet_settings(tmp_path)),
    )

    assert len(session.loaded_urls) == 5


async def test_adapter_passes_experience_and_skips_description(tmp_path):
    page = response(job(1))
    session = FakeSession([page])
    adapter = NaukriAdapter(session_factory=factory(session))

    jobs = await adapter.search(
        params(experience_min=4, experience_max=7, jd="none", remote=True),
        context(quiet_settings(tmp_path)),
    )

    assert "experience=4" not in session.loaded_urls[0]
    assert "expmax=7" in session.loaded_urls[0]
    assert "wfhType=2" in session.loaded_urls[0]
    assert jobs[0].description_html is None
    assert jobs[0].location == "Bengaluru, India"


async def test_adapter_honours_cancellation(tmp_path):
    session = FakeSession([response(job(1))])
    adapter = NaukriAdapter(session_factory=factory(session))
    ctx = context(quiet_settings(tmp_path))
    ctx.cancel_token.set()

    with pytest.raises(asyncio.CancelledError):
        await adapter.search(params(), ctx)
    assert session.loaded_urls == []


def test_real_adapters_registered_when_enabled(tmp_path):
    from app.scrapers import BrowserManager, build_adapters

    settings = Settings(
        data_dir=tmp_path / "data",
        demo_platform=True,
        enable_browser_adapters=True,
    )
    adapters = build_adapters(settings, BrowserManager(settings))
    assert "naukri" in adapters

    disabled = Settings(
        data_dir=tmp_path / "data",
        demo_platform=True,
        enable_browser_adapters=False,
    )
    assert "naukri" not in build_adapters(disabled)
