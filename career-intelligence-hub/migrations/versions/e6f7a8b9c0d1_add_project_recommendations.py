"""add market-driven project recommendations

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e6f7a8b9c0d1"
down_revision: Union[str, Sequence[str], None] = "d5e6f7a8b9c0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("normalized_title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("project_category", sa.String(100), nullable=True),
        sa.Column("proposed_solution", sa.Text(), nullable=False),
        sa.Column("target_industry", sa.String(150), nullable=True),
        sa.Column("market_demand_indicators", sa.JSON(), nullable=False),
        sa.Column("recommendation_rationale", sa.Text(), nullable=False),
        sa.Column("expected_deliverables", sa.JSON(), nullable=False),
        sa.Column("suggested_complexity", sa.String(30), nullable=True),
        sa.Column("estimated_effort", sa.String(100), nullable=True),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("first_generated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("last_refreshed_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_recommendations")),
        sa.UniqueConstraint("normalized_title", name="uq_project_recommendations_normalized_title"),
    )
    for column in ("id", "normalized_title", "status", "is_active"):
        op.create_index(f"ix_project_recommendations_{column}", "project_recommendations", [column], unique=False)

    op.create_table(
        "project_recommendation_evidence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recommendation_id", sa.Integer(), nullable=False),
        sa.Column("problem_id", sa.Integer(), nullable=True),
        sa.Column("canonical_job_id", sa.Integer(), nullable=True),
        sa.Column("source_listing_id", sa.Integer(), nullable=True),
        sa.Column("employer_id", sa.Integer(), nullable=True),
        sa.Column("skill_id", sa.Integer(), nullable=True),
        sa.Column("technology_id", sa.Integer(), nullable=True),
        sa.Column("job_role_id", sa.Integer(), nullable=True),
        sa.Column("career_track_id", sa.Integer(), nullable=True),
        sa.Column("evidence_kind", sa.String(30), nullable=False),
        sa.Column("requirement_reason", sa.Text(), nullable=True),
        sa.Column("evidence_text", sa.Text(), nullable=True),
        sa.Column("source_payload", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["project_recommendations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["canonical_job_id"], ["canonical_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_listing_id"], ["source_listings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["employer_id"], ["employers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["career_track_id"], ["career_tracks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_recommendation_evidence")),
    )
    columns = ("id", "recommendation_id", "problem_id", "canonical_job_id", "source_listing_id", "employer_id", "skill_id", "technology_id", "job_role_id", "career_track_id")
    for column in columns:
        op.create_index(f"ix_project_recommendation_evidence_{column}", "project_recommendation_evidence", [column], unique=False)


def downgrade() -> None:
    op.drop_table("project_recommendation_evidence")
    op.drop_table("project_recommendations")
