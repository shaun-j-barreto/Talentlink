from __future__ import annotations

import argparse
import sqlite3
import sys

from .config import get_settings
from .platforms import PLATFORM_IDS, PLATFORM_INFOS


def _login(platform: str) -> int:
    info = next((p for p in PLATFORM_INFOS if p.id == platform), None)
    if info is None:
        print(f"Unknown platform: {platform}")
        return 2
    print(
        f"Manual login for {info.label} is part of M4. It will open a headed "
        "Firefox window so you can sign in yourself; no passwords are stored."
    )
    return 1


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli", description="TalentLink CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="Open a headed browser for manual login")
    login.add_argument("platform", choices=PLATFORM_IDS)

    sub.add_parser("platforms", help="List supported platforms")
    sub.add_parser("check", help="Report database status")

    args = parser.parse_args(argv)
    if args.command == "login":
        return _login(args.platform)
    if args.command == "platforms":
        return _platforms()
    if args.command == "check":
        return _check()
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
