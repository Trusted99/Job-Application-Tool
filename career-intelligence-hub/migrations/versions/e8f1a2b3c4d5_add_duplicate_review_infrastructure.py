"""add duplicate review infrastructure

Revision ID: e8f1a2b3c4d5
Revises: d7e8f9a0b1c2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8f1a2b3c4d5"
down_revision: Union[str, Sequence[str], None] = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("canonical_jobs") as batch_op:
        batch_op.add_column(sa.Column("merged_into_canonical_job_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_canonical_jobs_merged_into_canonical_job_id_canonical_jobs"),
            "canonical_jobs",
            ["merged_into_canonical_job_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index(
        op.f("ix_canonical_jobs_merged_into_canonical_job_id"),
        "canonical_jobs",
        ["merged_into_canonical_job_id"],
        unique=False,
    )
    op.create_table(
        "duplicate_reviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("canonical_job_id_a", sa.Integer(), nullable=False),
        sa.Column("canonical_job_id_b", sa.Integer(), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("matching_signals", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("decision", sa.String(length=40), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_canonical_job_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["canonical_job_id_a"], ["canonical_jobs.id"], name=op.f("fk_duplicate_reviews_canonical_job_id_a_canonical_jobs"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["canonical_job_id_b"], ["canonical_jobs.id"], name=op.f("fk_duplicate_reviews_canonical_job_id_b_canonical_jobs"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["merged_into_canonical_job_id"], ["canonical_jobs.id"], name=op.f("fk_duplicate_reviews_merged_into_canonical_job_id_canonical_jobs"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_duplicate_reviews")),
        sa.UniqueConstraint("canonical_job_id_a", "canonical_job_id_b", name="uq_duplicate_reviews_job_pair"),
    )
    for column in ("id", "canonical_job_id_a", "canonical_job_id_b", "status", "decision", "merged_into_canonical_job_id"):
        op.create_index(op.f(f"ix_duplicate_reviews_{column}"), "duplicate_reviews", [column], unique=False)


def downgrade() -> None:
    op.drop_table("duplicate_reviews")
    op.drop_index(op.f("ix_canonical_jobs_merged_into_canonical_job_id"), table_name="canonical_jobs")
    with op.batch_alter_table("canonical_jobs") as batch_op:
        batch_op.drop_constraint(op.f("fk_canonical_jobs_merged_into_canonical_job_id_canonical_jobs"), type_="foreignkey")
        batch_op.drop_column("merged_into_canonical_job_id")
