"""add_readiness_reports_table

Revision ID: 04_readiness_reports
Revises: 03_critic_reports
Create Date: 2026-10-04 20:15:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "04_readiness_reports"
down_revision: str | None = "03_critic_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "readiness_reports",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("version_id", sa.String(length=64), nullable=False),
        sa.Column("overall_status", sa.String(length=32), nullable=False),
        sa.Column("readiness_score", sa.Float(), nullable=False),
        sa.Column("blocking_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("readiness_reports", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_readiness_reports_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_readiness_reports_dataset_id"), ["dataset_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_readiness_reports_version_id"), ["version_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("readiness_reports", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_readiness_reports_version_id"))
        batch_op.drop_index(batch_op.f("ix_readiness_reports_dataset_id"))
        batch_op.drop_index(batch_op.f("ix_readiness_reports_id"))
    op.drop_table("readiness_reports")
