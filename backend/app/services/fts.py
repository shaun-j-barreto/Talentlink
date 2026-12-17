from __future__ import annotations

from sqlalchemy import text

from .normalize import normalize_text
from .synonyms import expand_token

FTS_TABLE = "jobs_fts"

_CREATE_TABLE = f"""
CREATE VIRTUAL TABLE IF NOT EXISTS {FTS_TABLE} USING fts5(
    title,
    company,
    location,
    skills,
    description,
    tokenize='unicode61 remove_diacritics 2'
)
"""

_CREATE_TRIGGERS = (
    f"""
    CREATE TRIGGER IF NOT EXISTS jobs_fts_ai AFTER INSERT ON jobs BEGIN
        INSERT INTO {FTS_TABLE}(rowid, title, company, location, skills, description)
        VALUES (
            new.id,
            COALESCE(new.title, ''),
            COALESCE(new.company, ''),
            COALESCE(new.location, ''),
            COALESCE(new.skills_text, ''),
            COALESCE(new.description, '')
        );
    END
    """,
    f"""
    CREATE TRIGGER IF NOT EXISTS jobs_fts_ad AFTER DELETE ON jobs BEGIN
        DELETE FROM {FTS_TABLE} WHERE rowid = old.id;
    END
    """,
    f"""
    CREATE TRIGGER IF NOT EXISTS jobs_fts_au
    AFTER UPDATE OF title, company, location, skills_text, description ON jobs BEGIN
        DELETE FROM {FTS_TABLE} WHERE rowid = old.id;
        INSERT INTO {FTS_TABLE}(rowid, title, company, location, skills, description)
        VALUES (
            new.id,
            COALESCE(new.title, ''),
            COALESCE(new.company, ''),
            COALESCE(new.location, ''),
            COALESCE(new.skills_text, ''),
            COALESCE(new.description, '')
        );
    END
    """,
)

_DROP = (
    "DROP TRIGGER IF EXISTS jobs_fts_ai",
    "DROP TRIGGER IF EXISTS jobs_fts_ad",
    "DROP TRIGGER IF EXISTS jobs_fts_au",
    f"DROP TABLE IF EXISTS {FTS_TABLE}",
)


def create_fts_schema(connection) -> None:
    """Create the FTS table, triggers, and index any existing jobs."""

    connection.exec_driver_sql(_CREATE_TABLE)
    for statement in _CREATE_TRIGGERS:
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql(
        f"""
        INSERT INTO {FTS_TABLE}(rowid, title, company, location, skills, description)
        SELECT
            jobs.id,
            COALESCE(jobs.title, ''),
            COALESCE(jobs.company, ''),
            COALESCE(jobs.location, ''),
            COALESCE(jobs.skills_text, ''),
            COALESCE(jobs.description, '')
        FROM jobs
        WHERE jobs.id NOT IN (SELECT rowid FROM {FTS_TABLE})
        """
    )


def rebuild_fts(connection) -> None:
    connection.exec_driver_sql(f"DELETE FROM {FTS_TABLE}")
    connection.exec_driver_sql(
        f"""
        INSERT INTO {FTS_TABLE}(rowid, title, company, location, skills, description)
        SELECT
            jobs.id,
            COALESCE(jobs.title, ''),
            COALESCE(jobs.company, ''),
            COALESCE(jobs.location, ''),
            COALESCE(jobs.skills_text, ''),
            COALESCE(jobs.description, '')
        FROM jobs
        """
    )


def drop_fts_schema(connection) -> None:
    for statement in _DROP:
        connection.exec_driver_sql(statement)


def fts_query(value: str | None) -> str | None:
    """Turn user text into a safe FTS5 MATCH expression.

    Every token is quoted (so punctuation is literal) and prefix-matched, and
    tokens are ANDed so multi-word searches narrow instead of widening.
    """

    normalized = normalize_text(value)
    tokens = normalized.split()
    if not tokens:
        return None
    groups: list[str] = []
    for token in tokens:
        parts: list[str] = []
        for variant in expand_token(token):
            escaped = variant.replace(chr(34), chr(34) * 2)
            if " " in variant:
                parts.append(f'"{escaped}"')
            else:
                # Short tokens must match exactly so "go" does not hit
                # "google" and "java" does not hit "javascript".
                suffix = "*" if len(variant) >= 4 else ""
                parts.append(f'"{escaped}"{suffix}')
        groups.append("(" + " OR ".join(parts) + ")")
    return " AND ".join(groups)


def ensure_fts(connection) -> None:
    create_fts_schema(connection)


async def ensure_fts_async(engine) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(ensure_fts)


def fts_count_sql() -> str:
    return f"SELECT count(*) FROM {FTS_TABLE}"


def has_fts(connection) -> bool:
    row = connection.execute(
        text(
            "SELECT 1 FROM sqlite_master "
            "WHERE type = 'table' AND name = :name"
        ),
        {"name": FTS_TABLE},
    ).first()
    return row is not None


__all__ = [
    "FTS_TABLE",
    "create_fts_schema",
    "drop_fts_schema",
    "ensure_fts",
    "ensure_fts_async",
    "fts_count_sql",
    "fts_query",
    "has_fts",
    "rebuild_fts",
]
