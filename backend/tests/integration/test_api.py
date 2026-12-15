from __future__ import annotations

import asyncio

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


async def test_api_end_to_end(api_settings):
    app = create_app(api_settings)
    async with app.state.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            platforms = (await client.get("/api/platforms")).json()
            by_id = {item["id"]: item for item in platforms}
            assert by_id["fake"]["implemented"] is True
            assert by_id["naukri"]["implemented"] is False

            settings = (await client.get("/api/settings")).json()
            assert settings["defaults"]["platforms"] == ["naukri"]

            params = SearchParams(
                keywords=["devops"],
                location="India",
                recency=DaysRecency(value=7),
                platforms=["fake", "naukri"],
            )
            created = await client.post(
                "/api/searches",
                json=params.model_dump(mode="json", by_alias=True),
            )
            assert created.status_code == 201
            search_id = created.json()["search_id"]

            search = None
            for _ in range(120):
                response = await client.get(f"/api/searches/{search_id}")
                assert response.status_code == 200
                search = response.json()
                if search["status"] in TERMINAL:
                    break
                await asyncio.sleep(0.05)
            assert search is not None
            assert search["status"] == "partial"
            assert search["result_count"] > 0
            assert search["params"]["recency"]["type"] == "days"

            jobs = (
                await client.get(
                    f"/api/searches/{search_id}/jobs", params={"limit": 10}
                )
            ).json()
            assert jobs["total"] == search["result_count"]
            assert jobs["items"]
            job = jobs["items"][0]
            assert job["canonical_url"].startswith("https://")
            assert job["status"] == "new"

            filtered = await client.get(
                f"/api/searches/{search_id}/jobs",
                params={"experience_min": 50},
            )
            assert filtered.status_code == 200
            assert filtered.json()["total"] == 0

            with_jd = await client.get(
                f"/api/searches/{search_id}/jobs",
                params={"has_jd": True},
            )
            assert with_jd.json()["total"] == jobs["total"]
            without_jd = await client.get(
                f"/api/searches/{search_id}/jobs",
                params={"has_jd": False},
            )
            assert without_jd.json()["total"] == 0

            empty_export = await client.get(
                "/api/export",
                params={"search_id": search_id, "experience_min": 50},
            )
            assert empty_export.status_code == 200
            assert len(empty_export.text.splitlines()) == 1

            invalid_range = await client.get(
                f"/api/searches/{search_id}/jobs",
                params={"experience_min": 10, "experience_max": 2},
            )
            assert invalid_range.status_code == 400

            detail = (
                await client.get(
                    f"/api/jobs/{job['id']}", params={"search_id": search_id}
                )
            ).json()
            assert detail["description"]
            assert detail["description_html"]
            assert detail["match_score"] is not None

            patched = await client.patch(
                f"/api/jobs/{job['id']}", json={"status": "saved"}
            )
            assert patched.status_code == 200
            assert patched.json()["status"] == "saved"

            refreshed = (
                await client.get(
                    f"/api/jobs/{job['id']}", params={"search_id": search_id}
                )
            ).json()
            assert refreshed["status"] == "saved"

            saved = (
                await client.get(
                    f"/api/searches/{search_id}/jobs",
                    params={"status": "saved"},
                )
            ).json()
            assert saved["total"] == 1

            hidden = await client.patch(
                f"/api/jobs/{job['id']}", json={"status": "hidden"}
            )
            assert hidden.status_code == 200
            visible = (
                await client.get(f"/api/searches/{search_id}/jobs")
            ).json()
            assert visible["total"] == jobs["total"] - 1

            history = (await client.get("/api/searches")).json()
            assert history[0]["id"] == search_id

            export = await client.get(
                "/api/export", params={"search_id": search_id}
            )
            assert export.status_code == 200
            assert export.headers["content-type"].startswith("text/csv")
            assert "canonical_url" in export.text

            stream = await client.get(f"/api/searches/{search_id}/events")
            assert stream.status_code == 200
            assert '"type":"snapshot"' in stream.text
            assert '"type":"run.done"' in stream.text

            missing = await client.get("/api/searches/does-not-exist")
            assert missing.status_code == 404

            settings_payload = settings
            settings_payload["filters"]["min_score"] = 0.25
            updated = await client.put("/api/settings", json=settings_payload)
            assert updated.status_code == 200
            assert updated.json()["filters"]["min_score"] == 0.25

            reset = await client.post("/api/settings/reset")
            assert reset.status_code == 200
            assert reset.json()["filters"]["min_score"] == 0.0

            # Login opens a headed browser, so stub the manager in tests.
            app.state.logins.start = lambda platform, url: "running"
            app.state.logins.state = lambda platform: (
                "running",
                "A Firefox window opened.",
            )
            login = await client.post("/api/sessions/linkedin/login")
            assert login.status_code == 200
            assert login.json()["status"] == "running"
            sessions = (await client.get("/api/sessions")).json()
            linkedin = next(
                item for item in sessions if item["platform"] == "linkedin"
            )
            assert linkedin["login_state"] == "running"
            assert linkedin["access"] == "required"
            # Browser adapters are disabled in this test app.
            assert linkedin["implemented"] is False
            assert linkedin["logged_in"] is False
            assert linkedin["saved_at"] is None
            hirist = next(
                item for item in sessions if item["platform"] == "hirist"
            )
            assert hirist["access"] == "optional"
            glassdoor = next(
                item for item in sessions if item["platform"] == "glassdoor"
            )
            assert glassdoor["implemented"] is False
            assert glassdoor["access"] == "optional"

            no_window = await client.post("/api/sessions/linkedin/save")
            assert no_window.status_code == 409

            app.state.logins.request_save = lambda platform: True
            saving = await client.post("/api/sessions/linkedin/save")
            assert saving.status_code == 200
            assert saving.json()["status"] == "saving"

            cleared = await client.delete("/api/sessions/linkedin")
            assert cleared.status_code == 204
            unknown = await client.delete("/api/sessions/nope")
            assert unknown.status_code == 404
