"""add persisted job role matches

Revision ID: f9a0b1c2d3e4
Revises: e8f1a2b3c4d5
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f9a0b1c2d3e4"
down_revision: Union[str, Sequence[str], None] = "e8f1a2b3c4d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_role_matches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("canonical_job_id", sa.Integer(), nullable=False),
        sa.Column("job_role_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("classification", sa.String(length=30), nullable=False),
        sa.Column("matching_signals", sa.JSON(), nullable=False),
        sa.Column("matched_terms", sa.JSON(), nullable=False),
        sa.Column("exclusion_reasons", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], name=op.f("fk_job_role_matches_canonical_job_id_canonical_jobs"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], name=op.f("fk_job_role_matches_job_role_id_job_roles"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_role_matches")),
        sa.UniqueConstraint("canonical_job_id", "job_role_id", name="uq_job_role_matches_job_role"),
    )
    for column in ("id", "canonical_job_id", "job_role_id", "score", "classification", "evaluated_at"):
        op.create_index(op.f(f"ix_job_role_matches_{column}"), "job_role_matches", [column], unique=False)


def downgrade() -> None:
    op.drop_table("job_role_matches")
