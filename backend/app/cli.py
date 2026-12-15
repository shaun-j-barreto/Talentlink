from __future__ import annotations

import argparse
import asyncio
import sqlite3
import sys

from sqlalchemy import select

from .config import get_settings
from .db import create_engine, create_sessionmaker
from .models import Job
from .platforms import PLATFORM_IDS, PLATFORM_INFOS
from .schemas import DaysRecency, SearchParams
from .scrapers import BrowserManager, build_adapters
from .scrapers.errors import AdapterError
from .scrapers.protocol import AdapterContext
from .services.jd_extraction import extract_experience, extract_salary
from .services.login import LoginManager


def _login(platform: str) -> int:
    info = next((p for p in PLATFORM_INFOS if p.id == platform), None)
    if info is None:
        print(f"Unknown platform: {platform}")
        return 2
    if info.dev_only:
        print(f"{info.label} has no login.")
        return 2
    settings = get_settings()
    settings.ensure_dirs()
    manager = LoginManager(settings)

    async def run() -> tuple[str, str | None]:
        return await manager.login(platform, info.login_url)

    print(
        f"Opening a browser window for {info.label}. Sign in there; the "
        "window closes when the session is saved. No password is stored."
    )
    state, message = asyncio.run(run())
    print(message or f"Login state: {state}")
    return 0 if state == "saved" else 1


def _platforms() -> int:
    for info in PLATFORM_INFOS:
        flags = []
        if info.requires_login:
            flags.append("login")
        if info.dev_only:
            flags.append("demo")
        suffix = f" ({', '.join(flags)})" if flags else ""
        print(f"{info.id:12} {info.label}{suffix}")
    return 0


async def _scrape(args: argparse.Namespace) -> int:
    settings = get_settings()
    if args.headless:
        settings = settings.model_copy(update={"headless": True})
    settings.ensure_dirs()
    browser = BrowserManager(settings)
    adapters = build_adapters(settings, browser)
    adapter = adapters.get(args.platform)
    if adapter is None:
        print(
            f"{args.platform} is not implemented in this build or is disabled "
            "by ENABLE_BROWSER_ADAPTERS."
        )
        await browser.stop()
        return 2

    params = SearchParams(
        keywords=args.keywords,
        location=args.location,
        recency=DaysRecency(value=args.days),
        platforms=[args.platform],
        experience_min=args.exp_min,
        experience_max=args.exp_max,
        remote=True if args.remote else None,
        max_per_platform=args.max_jobs,
        jd="lazy",
    )
    ctx = AdapterContext(settings, asyncio.Event())

    async def progress(pages: int, found: int) -> None:
        print(f"  page {pages}: {found} job(s) so far")

    try:
        jobs = await adapter.search(params, ctx, progress)
    except AdapterError as exc:
        print(f"scrape failed [{exc.error_class}]: {exc}")
        return 1
    finally:
        await browser.stop()

    print(f"\n{len(jobs)} job(s) from {args.platform}\n")
    for job in jobs:
        bits = [job.title]
        if job.company:
            bits.append(job.company)
        if job.location:
            bits.append(job.location)
        if job.posted_text:
            bits.append(job.posted_text)
        print(" | ".join(bits))
        print(f"  {job.source_url}")
    return 0


def _check() -> int:
    settings = get_settings()
    print(f"data dir: {settings.resolved_data_dir}")
    print(f"database: {settings.db_path}")
    if not settings.db_path.exists():
        print("database does not exist yet; run `make db`")
        return 1
    connection = sqlite3.connect(settings.db_path)
    try:
        tables = [
            row[0]
            for row in connection.execute(
                "select name from sqlite_master where type='table' order by name"
            )
        ]
        print("tables:", ", ".join(tables) or "(none)")
        for table in ("searches", "jobs", "search_results"):
            if table in tables:
                count = connection.execute(f"select count(*) from {table}").fetchone()[0]
                print(f"{table}: {count}")
        mode = connection.execute("pragma journal_mode").fetchone()[0]
        print("journal mode:", mode)
    finally:
        connection.close()
    return 0


async def _enrich() -> int:
    settings = get_settings()
    settings.ensure_dirs()
    engine = create_engine(settings)
    maker = create_sessionmaker(engine)
    scanned = experience = salary = 0
    try:
        async with maker() as session:
            jobs = (
                await session.scalars(
                    select(Job).where(Job.description.is_not(None))
                )
            ).all()
            for job in jobs:
                scanned += 1
                if (
                    job.experience_min is None
                    and job.experience_source != "structured"
                    and job.description
                ):
                    found = extract_experience(job.description)
                    if found is not None:
                        job.experience_min, job.experience_max = found
                        job.experience_source = "jd"
                        experience += 1
                if (
                    job.salary_min_lpa is None
                    and job.salary_source != "structured"
                    and job.description
                ):
                    found_salary = extract_salary(job.description)
                    if found_salary is not None:
                        job.salary_min_lpa, job.salary_max_lpa = found_salary
                        job.salary_source = "jd"
                        salary += 1
                if scanned % 200 == 0:
                    await session.commit()
            await session.commit()
    finally:
        await engine.dispose()
    print(
        f"scanned {scanned} job(s): "
        f"{experience} experience value(s), {salary} salary value(s)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli", description="TalentLink CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="Open a headed browser for manual login")
    login.add_argument("platform", choices=PLATFORM_IDS)

    sub.add_parser("platforms", help="List supported platforms")
    sub.add_parser("check", help="Report database status")
    sub.add_parser(
        "enrich",
        help="Re-parse stored job descriptions for salary and experience",
    )

    scrape = sub.add_parser(
        "scrape", help="Run one adapter without touching the database"
    )
    scrape.add_argument("platform", choices=PLATFORM_IDS)
    scrape.add_argument("keywords", nargs="+", help="One or more keywords")
    scrape.add_argument("--location", default="India")
    scrape.add_argument("--days", type=int, default=7)
    scrape.add_argument("--max-jobs", type=int, default=20)
    scrape.add_argument("--exp-min", type=int, default=None)
    scrape.add_argument("--exp-max", type=int, default=None)
    scrape.add_argument(
        "--remote", action="store_true", help="Ask for remote-only listings"
    )
    scrape.add_argument(
        "--headless", action="store_true", help="Run Firefox without a window"
    )

    args = parser.parse_args(argv)
    if args.command == "login":
        return _login(args.platform)
    if args.command == "platforms":
        return _platforms()
    if args.command == "check":
        return _check()
    if args.command == "enrich":
        return asyncio.run(_enrich())
    if args.command == "scrape":
        return asyncio.run(_scrape(args))
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
