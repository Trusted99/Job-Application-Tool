from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class ProjectExecutionPlan(Base, TimestampMixin):
    __tablename__ = "project_execution_plans"
    __table_args__ = (Index("ix_project_execution_plans_recommendation_current", "recommendation_id", "is_current"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    selection_id: Mapped[int] = mapped_column(ForeignKey("project_selections.id", ondelete="RESTRICT"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False, index=True)
    project_overview: Mapped[str] = mapped_column(Text, nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    target_users: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    scope_inclusions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    scope_exclusions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    functional_requirements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    non_functional_requirements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    architecture_decisions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    technology_choices: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_deliverables: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    phases: Mapped[list["ProjectExecutionPhase"]] = relationship(back_populates="plan", cascade="all, delete-orphan", order_by="ProjectExecutionPhase.order_index")
    test_activities: Mapped[list["ProjectTestActivity"]] = relationship(back_populates="plan", cascade="all, delete-orphan")
    portfolio_evidence: Mapped[list["ProjectPortfolioEvidence"]] = relationship(back_populates="plan", cascade="all, delete-orphan")


class ProjectExecutionPhase(Base, TimestampMixin):
    __tablename__ = "project_execution_phases"
    __table_args__ = (Index("ix_project_execution_phases_plan_order", "plan_id", "order_index"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("project_execution_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)
    estimated_effort: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)

    plan: Mapped["ProjectExecutionPlan"] = relationship(back_populates="phases")
    tasks: Mapped[list["ProjectExecutionTask"]] = relationship(back_populates="phase", cascade="all, delete-orphan", order_by="ProjectExecutionTask.priority")


class ProjectExecutionTask(Base, TimestampMixin):
    __tablename__ = "project_execution_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    phase_id: Mapped[int] = mapped_column(ForeignKey("project_execution_phases.id", ondelete="CASCADE"), nullable=False, index=True)
    learning_objective_id: Mapped[int | None] = mapped_column(ForeignKey("learning_objectives.id", ondelete="SET NULL"), nullable=True, index=True)
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_id: Mapped[int | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    acceptance_criteria: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    estimated_effort: Mapped[str | None] = mapped_column(String(100), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False, index=True)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    project_application: Mapped[str | None] = mapped_column(Text, nullable=True)
    demonstration_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)

    phase: Mapped["ProjectExecutionPhase"] = relationship(back_populates="tasks")
    dependencies: Mapped[list["ProjectTaskDependency"]] = relationship(foreign_keys="ProjectTaskDependency.task_id", back_populates="task", cascade="all, delete-orphan")


class ProjectTaskDependency(Base, TimestampMixin):
    __tablename__ = "project_task_dependencies"
    __table_args__ = (UniqueConstraint("task_id", "prerequisite_task_id", name="uq_project_task_dependency"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("project_execution_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    prerequisite_task_id: Mapped[int] = mapped_column(ForeignKey("project_execution_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    task: Mapped["ProjectExecutionTask"] = relationship(foreign_keys=[task_id], back_populates="dependencies")


class ProjectTestActivity(Base, TimestampMixin):
    __tablename__ = "project_test_activities"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("project_execution_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    acceptance_criteria: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    expected_evidence: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_relevant: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)
    plan: Mapped["ProjectExecutionPlan"] = relationship(back_populates="test_activities")


class ProjectPortfolioEvidence(Base, TimestampMixin):
    __tablename__ = "project_portfolio_evidence"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("project_execution_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    planned_output: Mapped[str] = mapped_column(Text, nullable=False)
    capture_guidance: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)
    actual_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan: Mapped["ProjectExecutionPlan"] = relationship(back_populates="portfolio_evidence")
