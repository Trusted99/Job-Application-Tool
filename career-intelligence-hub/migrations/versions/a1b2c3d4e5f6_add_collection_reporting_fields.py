"""add collection reporting fields

Revision ID: a1b2c3d4e5f6
Revises: f9a0b1c2d3e4
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "f9a0b1c2d3e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = (
        ("providers_attempted", sa.JSON(), "[]"),
        ("providers_skipped", sa.JSON(), "{}"),
        ("jobs_retrieved", sa.Integer(), "0"),
        ("jobs_normalized", sa.Integer(), "0"),
        ("canonical_jobs_created", sa.Integer(), "0"),
        ("duplicate_candidates", sa.Integer(), "0"),
        ("role_matches_created", sa.Integer(), "0"),
        ("role_matches_updated", sa.Integer(), "0"),
        ("errors", sa.JSON(), "[]"),
        ("warnings", sa.JSON(), "[]"),
    )
    present = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("job_collection_runs")}
    for name, column_type, default in columns:
        if name not in present:
            op.add_column(
                "job_collection_runs",
                sa.Column(name, column_type, nullable=False, server_default=sa.text(f"'{default}'") if column_type.__class__ is sa.JSON else sa.text(default)),
            )


def downgrade() -> None:
    for name in ("warnings", "errors", "role_matches_updated", "role_matches_created", "duplicate_candidates", "canonical_jobs_created", "jobs_normalized", "jobs_retrieved", "providers_skipped", "providers_attempted"):
        op.drop_column("job_collection_runs", name)
