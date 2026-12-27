"""add project prioritization and selection history

Revision ID: a8b9c0d1e2f3
Revises: f7a8b9c0d1e2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a8b9c0d1e2f3"
down_revision: Union[str, Sequence[str], None] = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_evaluations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recommendation_id", sa.Integer(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("scoring_configuration", sa.JSON(), nullable=False),
        sa.Column("scoring_breakdown", sa.JSON(), nullable=False),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("weaknesses", sa.JSON(), nullable=False),
        sa.Column("missing_data", sa.JSON(), nullable=False),
        sa.Column("portfolio_value", sa.Float(), nullable=True),
        sa.Column("portfolio_breakdown", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["project_recommendations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_evaluations")),
    )
    for column in ("id", "recommendation_id", "evaluated_at"):
        op.create_index(f"ix_project_evaluations_{column}", "project_evaluations", [column], unique=False)
    op.create_index("ix_project_evaluations_recommendation_date", "project_evaluations", ["recommendation_id", "evaluated_at"], unique=False)

    op.create_table(
        "project_selections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recommendation_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("selected_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["project_recommendations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_selections")),
    )
    for column in ("id", "recommendation_id", "selected_at"):
        op.create_index(f"ix_project_selections_{column}", "project_selections", [column], unique=False)
    op.create_index("ix_project_selections_recommendation_date", "project_selections", ["recommendation_id", "selected_at"], unique=False)


def downgrade() -> None:
    op.drop_table("project_selections")
    op.drop_table("project_evaluations")
