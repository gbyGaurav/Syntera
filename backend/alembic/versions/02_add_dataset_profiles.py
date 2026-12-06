"""add_dataset_profiles_table

Revision ID: 02_dataset_profiles
Revises: 01ec096883b4
Create Date: 2026-10-04 12:51:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "02_dataset_profiles"
down_revision: str | None = "01ec096883b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dataset_profiles",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("version_id", sa.String(length=64), nullable=False),
        sa.Column("profile_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("dataset_profiles", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_dataset_profiles_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_dataset_profiles_dataset_id"), ["dataset_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_dataset_profiles_version_id"), ["version_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("dataset_profiles", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_dataset_profiles_version_id"))
        batch_op.drop_index(batch_op.f("ix_dataset_profiles_dataset_id"))
        batch_op.drop_index(batch_op.f("ix_dataset_profiles_id"))
    op.drop_table("dataset_profiles")
