from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.db import Base
from app.main import create_app


@pytest.fixture
def api_settings(tmp_path):
    return Settings(
        data_dir=tmp_path / "data",
        demo_platform=True,
        enable_browser_adapters=False,
    )


def linkedin_export() -> str:
    expires = int(
        (datetime.now(timezone.utc) + timedelta(days=30)).timestamp()
    )
    return json.dumps(
        [
            {
                "name": "li_at",
                "value": "secret-token",
                "domain": ".linkedin.com",
                "path": "/",
                "expirationDate": expires,
                "httpOnly": True,
                "secure": True,
                "sameSite": "no_restriction",
                "session": False,
            }
        ]
    )


async def test_import_and_clear_session(api_settings):
    app = create_app(api_settings)
    async with app.state.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            app.state.logins._states["linkedin"] = "failed"
            app.state.logins._messages["linkedin"] = "Old failure"
            imported = await client.post(
                "/api/sessions/linkedin/import",
                json={"raw": linkedin_export(), "browser": "Brave"},
            )
            assert imported.status_code == 200
            body = imported.json()
            assert body["imported"] == 1
            assert body["session"]["status"] == "saved"
            assert body["session"]["logged_in"] is True
            assert body["session"]["saved_at"] is not None
            assert body["session"]["login_state"] == "saved"
            assert body["session"]["login_message"] is None

            sessions = (await client.get("/api/sessions")).json()
            linkedin = next(
                item for item in sessions if item["platform"] == "linkedin"
            )
            assert linkedin["logged_in"] is True

            invalid = await client.post(
                "/api/sessions/linkedin/import",
                json={"raw": "not json"},
            )
            assert invalid.status_code == 400

            unrelated = await client.post(
                "/api/sessions/linkedin/import",
                json={
                    "raw": json.dumps(
                        [
                            {
                                "name": "NID",
                                "value": "x",
                                "domain": ".google.com",
                                "path": "/",
                            }
                        ]
                    )
                },
            )
            assert unrelated.status_code == 400

            demo = await client.post(
                "/api/sessions/fake/import",
                json={"raw": linkedin_export()},
            )
            assert demo.status_code == 400

            cleared = await client.delete("/api/sessions/linkedin")
            assert cleared.status_code == 204
            sessions = (await client.get("/api/sessions")).json()
            linkedin = next(
                item for item in sessions if item["platform"] == "linkedin"
            )
            assert linkedin["status"] == "missing"
            assert linkedin["logged_in"] is False


async def test_import_rejected_while_login_is_running(api_settings):
    app = create_app(api_settings)
    async with app.state.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    app.state.logins.state = lambda platform: ("running", "Waiting for sign-in")
    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/sessions/linkedin/import",
                json={"raw": linkedin_export()},
            )
            assert response.status_code == 409
