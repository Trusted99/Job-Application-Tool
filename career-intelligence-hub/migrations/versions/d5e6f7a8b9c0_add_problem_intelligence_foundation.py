"""add problem intelligence foundation

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, Sequence[str], None] = "c4d5e6f7a8b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "problems",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("normalized_title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("problem_category", sa.String(100), nullable=True),
        sa.Column("relevant_industry", sa.String(150), nullable=True),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("evidence_strength", sa.String(30), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_problems")),
        sa.UniqueConstraint("normalized_title", "problem_category", name="uq_problems_normalized_title_category"),
    )
    for column in ("id", "normalized_title", "is_active"):
        op.create_index(f"ix_problems_{column}", "problems", [column], unique=False)
    op.create_index("ix_problems_category", "problems", ["problem_category"], unique=False)

    op.create_table(
        "problem_evidence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("problem_id", sa.Integer(), nullable=False),
        sa.Column("canonical_job_id", sa.Integer(), nullable=True),
        sa.Column("source_listing_id", sa.Integer(), nullable=True),
        sa.Column("employer_id", sa.Integer(), nullable=True),
        sa.Column("skill_id", sa.Integer(), nullable=True),
        sa.Column("technology_id", sa.Integer(), nullable=True),
        sa.Column("job_role_id", sa.Integer(), nullable=True),
        sa.Column("career_track_id", sa.Integer(), nullable=True),
        sa.Column("evidence_kind", sa.String(30), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=True),
        sa.Column("source_payload", sa.JSON(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["employer_id"], ["employers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["career_track_id"], ["career_tracks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_problem_evidence")),
    )
    for column in ("id", "problem_id", "canonical_job_id", "source_listing_id", "employer_id", "skill_id", "technology_id", "job_role_id", "career_track_id", "observed_at"):
        op.create_index(f"ix_problem_evidence_{column}", "problem_evidence", [column], unique=False)
    op.create_index("ix_problem_evidence_problem_observed", "problem_evidence", ["problem_id", "observed_at"], unique=False)
    op.create_index("ix_problem_evidence_job", "problem_evidence", ["canonical_job_id"], unique=False)


def downgrade() -> None:
    op.drop_table("problem_evidence")
    op.drop_table("problems")
