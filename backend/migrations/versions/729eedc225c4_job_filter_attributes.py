"""job filter attributes

Revision ID: 729eedc225c4
Revises: bc034a0de742
Create Date: 2026-12-14 23:17:37.512809

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "729eedc225c4"
down_revision: str | None = "bc034a0de742"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("experience_min", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("experience_max", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("salary_min_lpa", sa.Float(), nullable=True))
        batch.add_column(sa.Column("salary_max_lpa", sa.Float(), nullable=True))
        batch.add_column(sa.Column("work_mode", sa.String(length=16), nullable=True))
        batch.create_index("ix_jobs_experience_min", ["experience_min"])
        batch.create_index("ix_jobs_salary_min", ["salary_min_lpa"])
        batch.create_index("ix_jobs_work_mode", ["work_mode"])


def downgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_work_mode")
        batch.drop_index("ix_jobs_salary_min")
        batch.drop_index("ix_jobs_experience_min")
        batch.drop_column("work_mode")
        batch.drop_column("salary_max_lpa")
        batch.drop_column("salary_min_lpa")
        batch.drop_column("experience_max")
        batch.drop_column("experience_min")
