from __future__ import annotations

import asyncio
from datetime import date, timedelta

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.db import Base
from app.main import create_app
from app.schemas import DaysRecency, SearchParams

TERMINAL = {"done", "partial", "failed", "cancelled"}


@pytest.fixture
def api_settings(tmp_path):
    return Settings(
        data_dir=tmp_path / "data",
        demo_platform=True,
        enable_browser_adapters=False,
    )


async def _seed_search(client: AsyncClient) -> tuple[str, list[dict]]:
    params = SearchParams(
        keywords=["devops"],
        location="India",
        recency=DaysRecency(value=30),
        platforms=["fake"],
    )
    created = await client.post(
        "/api/searches", json=params.model_dump(mode="json", by_alias=True)
    )
    assert created.status_code == 201
    search_id = created.json()["search_id"]
    for _ in range(120):
        search = (await client.get(f"/api/searches/{search_id}")).json()
        if search["status"] in TERMINAL:
            break
        await asyncio.sleep(0.05)
    assert search["status"] in {"done", "partial"}
    jobs = (await client.get(f"/api/searches/{search_id}/jobs")).json()
    assert jobs["items"]
    return search_id, jobs["items"]


async def test_applied_tracker_flow(api_settings):
    app = create_app(api_settings)
    async with app.state.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            _search_id, jobs = await _seed_search(client)
            job = jobs[0]

            empty = (await client.get("/api/applications")).json()
            assert empty["total"] == 0

            patched = await client.patch(
                f"/api/jobs/{job['id']}", json={"status": "applied"}
            )
            assert patched.status_code == 200

            tracked = (await client.get("/api/applications")).json()
            assert tracked["total"] == 1
            entry = tracked["items"][0]
            assert entry["source_job_id"] == job["id"]
            assert entry["title"] == job["title"]
            assert entry["job_url"] == job["canonical_url"]
            assert entry["stage"] == "applied"
            assert entry["jd_text"]

            detail = (await client.get(f"/api/jobs/{job['id']}")).json()
            assert detail["application_id"] == entry["id"]

            duplicate = await client.post(
                "/api/applications",
                json={
                    "title": "Duplicate",
                    "platform": "naukri",
                    "job_url": job["canonical_url"],
                },
            )
            assert duplicate.status_code == 409

            manual = await client.post(
                "/api/applications",
                json={
                    "title": "Staff Platform Engineer",
                    "company": "Acme",
                    "platform": "linkedin",
                    "job_url": "https://www.linkedin.com/jobs/view/1234567890/?trk=abc",
                    "location": "Remote",
                    "salary": "₹30-40 LPA",
                    "work_mode": "remote",
                    "employment_type": "full-time",
                    "experience_text": "6-9 yrs",
                    "jd_text": "Run the platform.",
                    "applied_at": (date.today() - timedelta(days=3)).isoformat(),
                    "follow_up_at": (date.today() - timedelta(days=1)).isoformat(),
                    "contact": "Priya",
                    "notes": "Referral",
                },
            )
            assert manual.status_code == 201
            manual_entry = manual.json()
            assert manual_entry["job_url"] == (
                "https://www.linkedin.com/jobs/view/1234567890/"
            )

            filtered = (
                await client.get(
                    "/api/applications",
                    params={"stage": "applied", "q": "Staff"},
                )
            ).json()
            assert filtered["total"] == 1

            due = (
                await client.get(
                    "/api/applications", params={"follow_up_due": True}
                )
            ).json()
            assert due["total"] == 1

            summary = (await client.get("/api/applications/summary")).json()
            assert summary["total"] == 2
            assert summary["by_stage"]["applied"] == 2
            assert summary["follow_ups_due"] == 1

            updated = await client.patch(
                f"/api/applications/{manual_entry['id']}",
                json={"stage": "interview", "notes": "Second round booked."},
            )
            assert updated.status_code == 200
            assert updated.json()["stage"] == "interview"

            csv_export = await client.get(
                "/api/export/applications", params={"stage": "interview"}
            )
            assert csv_export.status_code == 200
            assert "Staff Platform Engineer" in csv_export.text
            assert "job_url" in csv_export.text

            removed = await client.delete(
                f"/api/applications/{entry['id']}"
            )
            assert removed.status_code == 204
            detail = (await client.get(f"/api/jobs/{job['id']}")).json()
            assert detail["status"] == "saved"
            assert detail["application_id"] is None

            remaining = (await client.get("/api/applications")).json()
            assert remaining["total"] == 1

            linked = await client.post(
                f"/api/applications/from-job/{jobs[1]['id']}"
            )
            assert linked.status_code == 200
            assert linked.json()["source_job_id"] == jobs[1]["id"]
            linked_detail = (await client.get(f"/api/jobs/{jobs[1]['id']}")).json()
            assert linked_detail["status"] == "applied"
            assert linked_detail["application_id"] == linked.json()["id"]


async def test_application_updates_reject_conflicts(api_settings):
    app = create_app(api_settings)
    async with app.state.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            first = (
                await client.post(
                    "/api/applications",
                    json={
                        "title": "Platform Engineer",
                        "platform": "other",
                        "job_url": "https://example.com/jobs/1",
                    },
                )
            ).json()
            second = (
                await client.post(
                    "/api/applications",
                    json={
                        "title": "SRE",
                        "platform": "other",
                        "job_url": "https://example.com/jobs/2",
                    },
                )
            ).json()

            clash = await client.patch(
                f"/api/applications/{second['id']}",
                json={"job_url": "https://example.com/jobs/1?utm_source=x"},
            )
            assert clash.status_code == 409

            bad_dates = await client.patch(
                f"/api/applications/{first['id']}",
                json={
                    "applied_at": date.today().isoformat(),
                    "follow_up_at": (date.today() - timedelta(days=2)).isoformat(),
                },
            )
            assert bad_dates.status_code == 409

            unchanged = (
                await client.get(f"/api/applications/{first['id']}")
            ).json()
            assert unchanged["job_url"] == "https://example.com/jobs/1"
            assert unchanged["follow_up_at"] is None
