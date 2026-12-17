"""search reliability foundation

Revision ID: f1a2b3c4d5e6
Revises: e5b6c7d8f9a0
Create Date: 2026-12-17 12:00:00.000000

Adds normalised matching columns, job sources, company profiles, run
diagnostics, and a SQLite FTS5 index over job text.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "f1a2b3c4d5e6"
down_revision: str | None = "e5b6c7d8f9a0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_norm", sa.String(length=256), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=True),
        sa.Column("website_url", sa.Text(), nullable=True),
        sa.Column("careers_url", sa.Text(), nullable=True),
        sa.Column("linkedin_url", sa.Text(), nullable=True),
        sa.Column("ats_provider", sa.String(length=64), nullable=True),
        sa.Column("employee_count", sa.Integer(), nullable=True),
        sa.Column("founded_year", sa.Integer(), nullable=True),
        sa.Column("funding_stage", sa.String(length=64), nullable=True),
        sa.Column("total_raised_usd", sa.Float(), nullable=True),
        sa.Column("hq_location", sa.Text(), nullable=True),
        sa.Column("cin", sa.String(length=32), nullable=True),
        sa.Column("gstin", sa.String(length=32), nullable=True),
        sa.Column("ambitionbox_rating", sa.Float(), nullable=True),
        sa.Column("ambitionbox_reviews", sa.Integer(), nullable=True),
        sa.Column("glassdoor_rating", sa.Float(), nullable=True),
        sa.Column("glassdoor_reviews", sa.Integer(), nullable=True),
        sa.Column(
            "confidence", sa.String(length=16), nullable=False, server_default="unknown"
        ),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("signals_json", sa.Text(), nullable=True),
        sa.Column(
            "user_verdict", sa.String(length=16), nullable=False, server_default="none"
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_checked_at", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.Column("updated_at", sa.String(length=32), nullable=False),
    )
    op.create_index("ix_companies_name_norm", "companies", ["name_norm"])
    op.create_index("ix_companies_domain", "companies", ["domain"])
    op.create_index("ix_companies_confidence", "companies", ["confidence"])

    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("merged_into_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("company_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("title_norm", sa.String(length=512), nullable=True))
        batch.add_column(sa.Column("company_norm", sa.String(length=256), nullable=True))
        batch.add_column(sa.Column("location_norm", sa.String(length=256), nullable=True))
        batch.add_column(sa.Column("skills_text", sa.Text(), nullable=True))
        batch.add_column(sa.Column("jd_hash", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("group_key", sa.String(length=256), nullable=True))
        batch.add_column(sa.Column("risk_flags", sa.Text(), nullable=True))
        batch.add_column(sa.Column("risk_level", sa.String(length=8), nullable=True))
        batch.add_column(
            sa.Column(
                "is_agency",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch.add_column(sa.Column("ghost_score", sa.Float(), nullable=True))
        batch.add_column(sa.Column("liveness_status", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("liveness_checked_at", sa.String(length=32), nullable=True))
        batch.create_foreign_key(
            "fk_jobs_merged_into_id", "jobs", ["merged_into_id"], ["id"],
            ondelete="SET NULL",
        )
        batch.create_foreign_key(
            "fk_jobs_company_id", "companies", ["company_id"], ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_jobs_company_norm", ["company_norm"])
        batch.create_index("ix_jobs_company_id", ["company_id"])
        batch.create_index("ix_jobs_location_norm", ["location_norm"])
        batch.create_index("ix_jobs_title_norm", ["title_norm"])
        batch.create_index("ix_jobs_group_key", ["group_key"])
        batch.create_index("ix_jobs_jd_hash", ["jd_hash"])
        batch.create_index("ix_jobs_risk_level", ["risk_level"])
        batch.create_index("ix_jobs_is_agency", ["is_agency"])
        batch.create_index("ix_jobs_liveness", ["liveness_status"])
        batch.create_index("ix_jobs_merged_into", ["merged_into_id"])

    with op.batch_alter_table("platform_runs") as batch:
        batch.add_column(sa.Column("diagnostics_json", sa.Text(), nullable=True))

    op.create_table(
        "job_sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("external_id", sa.String(length=191), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("canonical_url", sa.Text(), nullable=False),
        sa.Column("first_seen_at", sa.String(length=32), nullable=False),
        sa.Column("last_seen_at", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "platform", "external_id", name="uq_job_sources_platform_external"
        ),
    )
    op.create_index(
        "ix_job_sources_job_platform", "job_sources", ["job_id", "platform"]
    )
    op.create_index(
        "ix_job_sources_canonical_url", "job_sources", ["canonical_url"]
    )

    _create_fts()


def downgrade() -> None:
    _drop_fts()
    op.drop_index("ix_job_sources_canonical_url", table_name="job_sources")
    op.drop_index("ix_job_sources_job_platform", table_name="job_sources")
    op.drop_table("job_sources")

    with op.batch_alter_table("platform_runs") as batch:
        batch.drop_column("diagnostics_json")

    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_merged_into")
        batch.drop_index("ix_jobs_liveness")
        batch.drop_index("ix_jobs_risk_level")
        batch.drop_index("ix_jobs_is_agency")
        batch.drop_index("ix_jobs_jd_hash")
        batch.drop_index("ix_jobs_group_key")
        batch.drop_index("ix_jobs_title_norm")
        batch.drop_index("ix_jobs_location_norm")
        batch.drop_index("ix_jobs_company_id")
        batch.drop_index("ix_jobs_company_norm")
        batch.drop_constraint("fk_jobs_company_id", type_="foreignkey")
        batch.drop_constraint("fk_jobs_merged_into_id", type_="foreignkey")
        batch.drop_column("liveness_checked_at")
        batch.drop_column("liveness_status")
        batch.drop_column("ghost_score")
        batch.drop_column("is_agency")
        batch.drop_column("risk_level")
        batch.drop_column("risk_flags")
        batch.drop_column("group_key")
        batch.drop_column("jd_hash")
        batch.drop_column("skills_text")
        batch.drop_column("location_norm")
        batch.drop_column("company_norm")
        batch.drop_column("title_norm")
        batch.drop_column("company_id")
        batch.drop_column("merged_into_id")

    op.drop_index("ix_companies_confidence", table_name="companies")
    op.drop_index("ix_companies_domain", table_name="companies")
    op.drop_index("ix_companies_name_norm", table_name="companies")
    op.drop_table("companies")


def _create_fts() -> None:
    op.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(
            title,
            company,
            location,
            skills,
            description,
            tokenize='unicode61 remove_diacritics 2'
        )
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS jobs_fts_ai AFTER INSERT ON jobs BEGIN
            INSERT INTO jobs_fts(rowid, title, company, location, skills, description)
            VALUES (
                new.id,
                COALESCE(new.title, ''),
                COALESCE(new.company, ''),
                COALESCE(new.location, ''),
                COALESCE(new.skills_text, ''),
                COALESCE(new.description, '')
            );
        END
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS jobs_fts_ad AFTER DELETE ON jobs BEGIN
            DELETE FROM jobs_fts WHERE rowid = old.id;
        END
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS jobs_fts_au
        AFTER UPDATE OF title, company, location, skills_text, description ON jobs BEGIN
            DELETE FROM jobs_fts WHERE rowid = old.id;
            INSERT INTO jobs_fts(rowid, title, company, location, skills, description)
            VALUES (
                new.id,
                COALESCE(new.title, ''),
                COALESCE(new.company, ''),
                COALESCE(new.location, ''),
                COALESCE(new.skills_text, ''),
                COALESCE(new.description, '')
            );
        END
        """
    )
    op.execute(
        """
        INSERT INTO jobs_fts(rowid, title, company, location, skills, description)
        SELECT
            jobs.id,
            COALESCE(jobs.title, ''),
            COALESCE(jobs.company, ''),
            COALESCE(jobs.location, ''),
            COALESCE(jobs.skills_text, ''),
            COALESCE(jobs.description, '')
        FROM jobs
        WHERE jobs.id NOT IN (SELECT rowid FROM jobs_fts)
        """
    )


def _drop_fts() -> None:
    op.execute("DROP TRIGGER IF EXISTS jobs_fts_ai")
    op.execute("DROP TRIGGER IF EXISTS jobs_fts_ad")
    op.execute("DROP TRIGGER IF EXISTS jobs_fts_au")
    op.execute("DROP TABLE IF EXISTS jobs_fts")
