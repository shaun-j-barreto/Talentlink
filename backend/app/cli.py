from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
from collections import defaultdict

from sqlalchemy import select

from .config import get_settings
from .db import create_engine, create_sessionmaker
from .models import Company, Job, JobSource
from .platforms import PLATFORM_IDS, PLATFORM_INFOS
from .schemas import DaysRecency, SearchParams
from .scrapers import BrowserManager, build_adapters
from .scrapers.errors import AdapterError
from .scrapers.protocol import AdapterContext
from .services.canonical import dedupe_key
from .services.company import refresh_company
from .services.dedupe import is_duplicate, merge_jobs
from .services.fts import rebuild_fts
from .services.jd_extraction import extract_experience, extract_salary
from .services.liveness import looks_closed
from .services.login import LoginManager
from .services.normalize import (
    group_key,
    jd_hash,
    normalize_company,
    normalize_location,
    normalize_title,
)
from .services.risk import is_agency_company, risk_level, scan_jd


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


def _skills_from_raw(raw_json: str | None) -> str | None:
    if not raw_json:
        return None
    try:
        data = json.loads(raw_json)
    except (TypeError, ValueError):
        return None
    values: list[str] = []
    if isinstance(data, dict):
        for key in ("skills", "tags"):
            item = data.get(key)
            if isinstance(item, str):
                values.append(item)
            elif isinstance(item, (list, tuple, set)):
                values.extend(str(entry) for entry in item if entry)
    cleaned: list[str] = []
    for value in values:
        for part in str(value).replace("|", ",").split(","):
            part = part.strip()
            if part and part not in cleaned:
                cleaned.append(part)
    return ", ".join(cleaned) or None


async def _reindex(dry_run: bool) -> int:
    settings = get_settings()
    settings.ensure_dirs()
    engine = create_engine(settings)
    maker = create_sessionmaker(engine)
    scanned = updated = sources_added = companies_added = 0
    try:
        async with maker() as session:
            jobs = (await session.scalars(select(Job))).all()
            existing_sources = (await session.scalars(select(JobSource))).all()
            company_rows = (await session.scalars(select(Company))).all()
            company_by_norm = {
                company.name_norm: company for company in company_rows
            }
            source_keys = {
                (source.platform, source.external_id)
                for source in existing_sources
                if source.external_id
            }
            for job in jobs:
                scanned += 1
                title_norm = normalize_title(job.title)
                company_norm = normalize_company(job.company)
                location_norm = normalize_location(job.location)
                new_group = group_key(job.title, job.company, job.location)
                new_dedupe = dedupe_key(job.title, job.company, job.location)
                new_hash = jd_hash(job.description)
                skills = job.skills_text or _skills_from_raw(job.raw_json)
                liveness = (
                    "closed"
                    if looks_closed(job.description)
                    else (job.liveness_status or "unknown")
                )
                flags = scan_jd(job.description)
                if is_agency_company(job.company):
                    flags.append("agency")
                flags_json = json.dumps(flags, ensure_ascii=False)
                level = risk_level(flags)

                company_id = job.company_id
                if company_norm:
                    profile = company_by_norm.get(company_norm)
                    if profile is None:
                        profile = Company(
                            name=(job.company or company_norm).strip(),
                            name_norm=company_norm,
                        )
                        session.add(profile)
                        await session.flush()
                        company_by_norm[company_norm] = profile
                        companies_added += 1
                    company_id = profile.id

                if (
                    job.title_norm != title_norm
                    or job.company_norm != company_norm
                    or job.location_norm != location_norm
                    or job.group_key != new_group
                    or job.dedupe_key != new_dedupe
                    or (new_hash is not None and job.jd_hash != new_hash)
                    or (skills is not None and job.skills_text != skills)
                    or job.liveness_status != liveness
                    or job.risk_flags != flags_json
                    or job.risk_level != level
                    or job.is_agency != ("agency" in flags)
                    or job.company_id != company_id
                ):
                    updated += 1
                    if not dry_run:
                        job.title_norm = title_norm
                        job.company_norm = company_norm
                        job.location_norm = location_norm
                        job.group_key = new_group
                        job.dedupe_key = new_dedupe
                        if new_hash is not None:
                            job.jd_hash = new_hash
                        if skills is not None:
                            job.skills_text = skills
                        job.liveness_status = liveness
                        job.risk_flags = flags_json
                        job.risk_level = level
                        job.is_agency = "agency" in flags
                        job.company_id = company_id

                if job.external_id:
                    key = (job.platform, job.external_id)
                    if key not in source_keys:
                        sources_added += 1
                        source_keys.add(key)
                        if not dry_run:
                            session.add(
                                JobSource(
                                    job_id=job.id,
                                    platform=job.platform,
                                    external_id=job.external_id,
                                    source_url=job.source_url,
                                    canonical_url=job.canonical_url,
                                    first_seen_at=job.first_seen_at,
                                    last_seen_at=job.last_seen_at,
                                )
                            )

            if dry_run:
                await session.rollback()
                print(
                    f"would scan {scanned} job(s): update {updated}, "
                    f"add {sources_added} source row(s), "
                    f"add {companies_added} company row(s)"
                )
                return 0
            await session.commit()

        async with engine.begin() as connection:
            await connection.run_sync(rebuild_fts)
    finally:
        await engine.dispose()

    print(
        f"scanned {scanned} job(s): updated {updated}, "
        f"added {sources_added} source row(s), "
        f"added {companies_added} company row(s); FTS rebuilt"
    )
    return 0


async def _dedupe(apply: bool, limit: int) -> int:
    settings = get_settings()
    settings.ensure_dirs()
    engine = create_engine(settings)
    maker = create_sessionmaker(engine)
    merges: list[tuple[Job, Job, float]] = []
    try:
        async with maker() as session:
            jobs = (
                await session.scalars(
                    select(Job)
                    .where(Job.merged_into_id.is_(None))
                    .order_by(Job.id)
                )
            ).all()
            grouped: dict[str, list[Job]] = defaultdict(list)
            for job in jobs:
                key = job.company_norm or normalize_company(job.company)
                if key:
                    grouped[key].append(job)

            merged_ids: set[int] = set()
            for group in grouped.values():
                survivors: list[Job] = []
                for job in group:
                    target = None
                    similarity = 0.0
                    for candidate in survivors:
                        if candidate.id in merged_ids:
                            continue
                        if candidate.platform == job.platform:
                            continue
                        matched, score = is_duplicate(
                            candidate,
                            title=job.title,
                            company=job.company,
                            location=job.location,
                        )
                        if matched:
                            target = candidate
                            similarity = score
                            break
                    if target is None:
                        survivors.append(job)
                    else:
                        merges.append((target, job, similarity))
                        merged_ids.add(job.id)

            for survivor, duplicate, similarity in merges[:20]:
                print(
                    f"merge {duplicate.id} ({duplicate.platform}: "
                    f"{duplicate.title[:60]}) -> {survivor.id} "
                    f"({survivor.platform}) sim={similarity:.2f}"
                )
            print(f"found {len(merges)} cross-portal duplicate group(s)")

            if not apply:
                print("dry run; pass --apply to merge")
                return 0

            for survivor, duplicate, _similarity in merges[:limit]:
                await merge_jobs(session, survivor, duplicate)
            await session.commit()

        async with engine.begin() as connection:
            await connection.run_sync(rebuild_fts)
    finally:
        await engine.dispose()

    print(f"merged {min(len(merges), limit)} duplicate job(s); FTS rebuilt")
    return 0


async def _companies(domain: bool, limit: int) -> int:
    settings = get_settings()
    settings.ensure_dirs()
    engine = create_engine(settings)
    maker = create_sessionmaker(engine)
    scanned = 0
    try:
        async with maker() as session:
            companies = (
                await session.scalars(
                    select(Company).order_by(Company.id).limit(limit)
                )
            ).all()
            for index, company in enumerate(companies, start=1):
                await refresh_company(
                    session,
                    company,
                    checks={"domain"} if domain else set(),
                )
                scanned += 1
                if index % 50 == 0:
                    await session.commit()
                    print(f"  refreshed {index} company profile(s)")
            await session.commit()
    finally:
        await engine.dispose()
    print(
        f"refreshed {scanned} company profile(s)"
        f"{' including domain checks' if domain else ' (local signals only)'}"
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
    reindex = sub.add_parser(
        "reindex",
        help="Recompute normalised fields and rebuild the search index",
    )
    reindex.add_argument(
        "--dry-run", action="store_true", help="Report changes without writing"
    )
    dedupe = sub.add_parser(
        "dedupe", help="Find or merge cross-portal duplicate jobs"
    )
    dedupe.add_argument(
        "--apply", action="store_true", help="Merge duplicates instead of reporting"
    )
    dedupe.add_argument(
        "--limit", type=int, default=1000, help="Maximum merges to apply"
    )
    companies = sub.add_parser(
        "companies", help="Refresh cached company signals and confidence"
    )
    companies.add_argument(
        "--domain",
        action="store_true",
        help="Also fetch company websites and RDAP registration dates",
    )
    companies.add_argument(
        "--limit", type=int, default=5000, help="Maximum companies to refresh"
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
    if args.command == "reindex":
        return asyncio.run(_reindex(args.dry_run))
    if args.command == "dedupe":
        return asyncio.run(_dedupe(args.apply, args.limit))
    if args.command == "companies":
        return asyncio.run(_companies(args.domain, args.limit))
    if args.command == "scrape":
        return asyncio.run(_scrape(args))
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
