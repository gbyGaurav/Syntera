"""add_critic_reports_table

Revision ID: 03_critic_reports
Revises: 02_dataset_profiles
Create Date: 2026-10-04 18:40:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "03_critic_reports"
down_revision: str | None = "02_dataset_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "critic_reports",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("validation_id", sa.String(length=64), nullable=True),
        sa.Column("source_version_id", sa.String(length=64), nullable=False),
        sa.Column("repaired_version_id", sa.String(length=64), nullable=False),
        sa.Column("verdict", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("findings_json", sa.JSON(), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("critic_reports", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_critic_reports_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_critic_reports_dataset_id"), ["dataset_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_critic_reports_validation_id"), ["validation_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("critic_reports", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_critic_reports_validation_id"))
        batch_op.drop_index(batch_op.f("ix_critic_reports_dataset_id"))
        batch_op.drop_index(batch_op.f("ix_critic_reports_id"))
    op.drop_table("critic_reports")
