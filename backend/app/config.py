from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration. Env vars override the defaults below."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "127.0.0.1"
    port: int = 8000
    data_dir: Path = BASE_DIR / "data"
    timezone: str = "Asia/Kolkata"

    headless: bool = False
    # The login window uses a normal stable browser, not the automation
    # Firefox build. `chrome` prefers system Google Chrome and falls back to
    # bundled Chromium; `firefox` keeps the old behaviour for troubleshooting.
    login_browser: Literal["chromium", "chrome", "firefox"] = "chromium"
    max_platform_concurrency: int = 2
    max_jobs_per_platform: int = 100
    nav_delay_min_ms: int = 2000
    nav_delay_max_ms: int = 5000
    jd_delay_min_ms: int = 1000
    jd_delay_max_ms: int = 3000

    log_level: str = "INFO"
    frontend_dist: Path = BASE_DIR / "frontend" / "dist"
    demo_platform: bool = True
    enable_browser_adapters: bool = True
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def resolved_data_dir(self) -> Path:
        if self.data_dir.is_absolute():
            return self.data_dir
        return BASE_DIR / self.data_dir

    @property
    def db_path(self) -> Path:
        return self.resolved_data_dir / "jobs.db"

    @property
    def sessions_dir(self) -> Path:
        return self.resolved_data_dir / "sessions"

    @property
    def profiles_dir(self) -> Path:
        return self.resolved_data_dir / "profiles"

    @property
    def exports_dir(self) -> Path:
        return self.resolved_data_dir / "exports"

    @property
    def logs_dir(self) -> Path:
        return self.resolved_data_dir / "logs"

    def ensure_dirs(self) -> None:
        for path in (
            self.resolved_data_dir,
            self.sessions_dir,
            self.profiles_dir,
            self.exports_dir,
            self.logs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
