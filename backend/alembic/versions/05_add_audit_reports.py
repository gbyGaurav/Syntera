"""add_audit_reports_table

Revision ID: 05_audit_reports
Revises: 04_readiness_reports
Create Date: 2026-10-04 21:30:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "05_audit_reports"
down_revision: str | None = "04_readiness_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_reports",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("execution_id", sa.String(length=64), nullable=True),
        sa.Column("report_version", sa.String(length=32), nullable=False),
        sa.Column("report_sha256", sa.String(length=64), nullable=True),
        sa.Column("pdf_path", sa.String(length=512), nullable=True),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("audit_reports", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_audit_reports_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_audit_reports_dataset_id"), ["dataset_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("audit_reports", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audit_reports_dataset_id"))
        batch_op.drop_index(batch_op.f("ix_audit_reports_id"))
    op.drop_table("audit_reports")
