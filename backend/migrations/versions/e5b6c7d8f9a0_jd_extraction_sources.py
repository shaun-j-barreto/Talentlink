"""job description extraction provenance

Revision ID: e5b6c7d8f9a0
Revises: c4f1a2b3d4e5
Create Date: 2026-12-15 15:00:00.000000

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "e5b6c7d8f9a0"
down_revision: str | None = "c4f1a2b3d4e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("experience_source", sa.String(16), nullable=True))
        batch.add_column(sa.Column("salary_source", sa.String(16), nullable=True))

    # Ranges that existed before this feature came from portal fields.
    op.execute(
        "UPDATE jobs SET experience_source = 'structured' "
        "WHERE experience_min IS NOT NULL AND experience_source IS NULL"
    )
    op.execute(
        "UPDATE jobs SET salary_source = 'structured' "
        "WHERE salary_min_lpa IS NOT NULL AND salary_source IS NULL"
    )


def downgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.drop_column("salary_source")
        batch.drop_column("experience_source")
