"""add_ml_evaluations_table

Revision ID: 06_ml_evaluations
Revises: 05_audit_reports
Create Date: 2026-10-04 22:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "06_ml_evaluations"
down_revision: str | None = "05_audit_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ml_evaluations",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("raw_version_id", sa.String(length=64), nullable=False),
        sa.Column("final_version_id", sa.String(length=64), nullable=False),
        sa.Column("target_column", sa.String(length=128), nullable=False),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("cv_folds", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("random_state", sa.Integer(), nullable=False, server_default="42"),
        sa.Column("preprocessing_policy", sa.String(length=128), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("alignment_json", sa.JSON(), nullable=False),
        sa.Column("raw_result_json", sa.JSON(), nullable=False),
        sa.Column("final_result_json", sa.JSON(), nullable=False),
        sa.Column("comparison_json", sa.JSON(), nullable=False),
        sa.Column("overall_conclusion", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("ml_evaluations", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_ml_evaluations_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_ml_evaluations_dataset_id"), ["dataset_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("ml_evaluations", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_ml_evaluations_dataset_id"))
        batch_op.drop_index(batch_op.f("ix_ml_evaluations_id"))
    op.drop_table("ml_evaluations")
