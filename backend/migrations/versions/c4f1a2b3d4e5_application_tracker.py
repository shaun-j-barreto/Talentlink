"""application tracker

Revision ID: c4f1a2b3d4e5
Revises: 729eedc225c4
Create Date: 2026-12-15 09:00:00.000000

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "c4f1a2b3d4e5"
down_revision: str | None = "729eedc225c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source_job_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("company", sa.Text(), nullable=True),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("job_url", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column("salary", sa.Text(), nullable=True),
        sa.Column("work_mode", sa.String(length=16), nullable=True),
        sa.Column("employment_type", sa.String(length=64), nullable=True),
        sa.Column("experience_text", sa.String(length=128), nullable=True),
        sa.Column("jd_text", sa.Text(), nullable=True),
        sa.Column("applied_at", sa.String(length=10), nullable=False),
        sa.Column("stage", sa.String(length=16), nullable=False),
        sa.Column("follow_up_at", sa.String(length=10), nullable=True),
        sa.Column("contact", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.Column("updated_at", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_job_id"], ["jobs.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_job_id"),
        sa.UniqueConstraint("job_url"),
    )
    op.create_index(
        "ix_applications_applied_at", "applications", ["applied_at"]
    )
    op.create_index("ix_applications_stage", "applications", ["stage"])
    op.create_index(
        "ix_applications_platform", "applications", ["platform"]
    )
    op.create_index(
        "ix_applications_follow_up_at", "applications", ["follow_up_at"]
    )

    # Existing applied jobs become tracker entries without losing the original
    # job link or JD. The unique source_job_id makes this safe to rerun.
    op.execute(
        """
        INSERT INTO applications (
            source_job_id, title, company, platform, job_url, location,
            salary, work_mode, employment_type, experience_text, jd_text,
            applied_at, stage, follow_up_at, contact, notes,
            created_at, updated_at
        )
        SELECT
            j.id, j.title, j.company, j.platform, j.canonical_url, j.location,
            j.salary, j.work_mode, j.employment_type, j.experience_text,
            j.description,
            substr(coalesce(js.applied_at, js.updated_at, j.first_seen_at), 1, 10),
            'applied', NULL, NULL, js.notes,
            coalesce(js.applied_at, js.updated_at, j.first_seen_at),
            coalesce(js.applied_at, js.updated_at, j.first_seen_at)
        FROM jobs j
        JOIN job_state js ON js.job_id = j.id
        WHERE js.status = 'applied'
        """
    )


def downgrade() -> None:
    op.drop_index("ix_applications_follow_up_at", table_name="applications")
    op.drop_index("ix_applications_platform", table_name="applications")
    op.drop_index("ix_applications_stage", table_name="applications")
    op.drop_index("ix_applications_applied_at", table_name="applications")
    op.drop_table("applications")
