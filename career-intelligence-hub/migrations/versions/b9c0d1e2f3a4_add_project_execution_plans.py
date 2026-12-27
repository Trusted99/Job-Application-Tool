"""add project execution and demonstration planning

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b9c0d1e2f3a4"
down_revision: Union[str, Sequence[str], None] = "a8b9c0d1e2f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_execution_plans",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("recommendation_id", sa.Integer(), nullable=False),
        sa.Column("selection_id", sa.Integer(), nullable=False), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("project_overview", sa.Text(), nullable=False),
        sa.Column("problem_statement", sa.Text(), nullable=False), sa.Column("target_users", sa.JSON(), nullable=False),
        sa.Column("scope_inclusions", sa.JSON(), nullable=False), sa.Column("scope_exclusions", sa.JSON(), nullable=False),
        sa.Column("functional_requirements", sa.JSON(), nullable=False), sa.Column("non_functional_requirements", sa.JSON(), nullable=False),
        sa.Column("architecture_decisions", sa.JSON(), nullable=False), sa.Column("technology_choices", sa.JSON(), nullable=False),
        sa.Column("expected_deliverables", sa.JSON(), nullable=False), sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("target_date", sa.Date(), nullable=True), sa.Column("completion_date", sa.Date(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["recommendation_id"], ["project_recommendations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["selection_id"], ["project_selections.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_execution_plans")),
    )
    for col in ("id", "recommendation_id", "selection_id", "status", "is_current"):
        op.create_index(f"ix_project_execution_plans_{col}", "project_execution_plans", [col], unique=False)
    op.create_index("ix_project_execution_plans_recommendation_current", "project_execution_plans", ["recommendation_id", "is_current"], unique=False)

    op.create_table(
        "project_execution_phases",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False), sa.Column("status", sa.String(30), nullable=False),
        sa.Column("estimated_effort", sa.String(100), nullable=True), sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["project_execution_plans.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id", name=op.f("pk_project_execution_phases")),
    )
    for col in ("id", "plan_id"):
        op.create_index(f"ix_project_execution_phases_{col}", "project_execution_phases", [col], unique=False)
    op.create_index("ix_project_execution_phases_plan_order", "project_execution_phases", ["plan_id", "order_index"], unique=False)

    op.create_table(
        "project_execution_tasks",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("phase_id", sa.Integer(), nullable=False),
        sa.Column("learning_objective_id", sa.Integer(), nullable=True), sa.Column("skill_id", sa.Integer(), nullable=True),
        sa.Column("technology_id", sa.Integer(), nullable=True), sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False), sa.Column("acceptance_criteria", sa.JSON(), nullable=False),
        sa.Column("estimated_effort", sa.String(100), nullable=True), sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("project_application", sa.Text(), nullable=True), sa.Column("demonstration_criteria", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["phase_id"], ["project_execution_phases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["learning_objective_id"], ["learning_objectives.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"), sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_execution_tasks")),
    )
    for col in ("id", "phase_id", "learning_objective_id", "skill_id", "technology_id", "status"):
        op.create_index(f"ix_project_execution_tasks_{col}", "project_execution_tasks", [col], unique=False)

    op.create_table(
        "project_task_dependencies",
        sa.Column("id", sa.Integer(), nullable=False), sa.Column("task_id", sa.Integer(), nullable=False), sa.Column("prerequisite_task_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["project_execution_tasks.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["prerequisite_task_id"], ["project_execution_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_task_dependencies")), sa.UniqueConstraint("task_id", "prerequisite_task_id", name="uq_project_task_dependency"),
    )
    for col in ("id", "task_id", "prerequisite_task_id"):
        op.create_index(f"ix_project_task_dependencies_{col}", "project_task_dependencies", [col], unique=False)

    for table, columns in {
        "project_test_activities": [("id", sa.Integer(), False), ("plan_id", sa.Integer(), False), ("category", sa.String(40), False), ("objective", sa.Text(), False), ("acceptance_criteria", sa.JSON(), False), ("expected_evidence", sa.JSON(), False), ("is_relevant", sa.Boolean(), False), ("status", sa.String(30), False)],
        "project_portfolio_evidence": [("id", sa.Integer(), False), ("plan_id", sa.Integer(), False), ("evidence_type", sa.String(50), False), ("description", sa.Text(), False), ("planned_output", sa.Text(), False), ("capture_guidance", sa.Text(), False), ("status", sa.String(30), False), ("actual_evidence", sa.Text(), True)],
    }.items():
        cols = [sa.Column(name, typ, nullable=nullable) for name, typ, nullable in columns]
        cols += [sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False)]
        cols += [sa.ForeignKeyConstraint(["plan_id"], ["project_execution_plans.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}"))]
        op.create_table(table, *cols)
        for col, _typ, _nullable in columns[:2]:
            op.create_index(f"ix_{table}_{col}", table, [col], unique=False)


def downgrade() -> None:
    op.drop_table("project_portfolio_evidence")
    op.drop_table("project_test_activities")
    op.drop_table("project_task_dependencies")
    op.drop_table("project_execution_tasks")
    op.drop_table("project_execution_phases")
    op.drop_table("project_execution_plans")
