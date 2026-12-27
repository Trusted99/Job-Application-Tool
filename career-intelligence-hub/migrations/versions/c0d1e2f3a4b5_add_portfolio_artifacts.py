"""add portfolio artifacts

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c0d1e2f3a4b5"
down_revision: Union[str, Sequence[str], None] = "b9c0d1e2f3a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "portfolio_artifacts",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=True), sa.Column("recommendation_id", sa.Integer(), nullable=False),
        sa.Column("portfolio_evidence_id", sa.Integer(), nullable=True), sa.Column("artifact_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(255), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reference_url", sa.String(1000), nullable=True), sa.Column("status", sa.String(30), nullable=False),
        sa.Column("status_note", sa.Text(), nullable=True), sa.Column("produced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True), sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_reference", sa.String(1000), nullable=True), sa.Column("artifact_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["project_execution_plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["project_execution_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recommendation_id"], ["project_recommendations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["portfolio_evidence_id"], ["project_portfolio_evidence.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_artifacts")),
    )
    for column in ("id", "plan_id", "task_id", "recommendation_id", "portfolio_evidence_id", "status"):
        op.create_index(f"ix_portfolio_artifacts_{column}", "portfolio_artifacts", [column], unique=False)
    op.create_index("ix_portfolio_artifacts_plan_status", "portfolio_artifacts", ["plan_id", "status"], unique=False)


def downgrade() -> None:
    op.drop_table("portfolio_artifacts")
