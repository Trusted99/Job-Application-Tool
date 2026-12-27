from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class LearningPath(Base, TimestampMixin):
    """A generated sequence of objectives for completing one recommendation."""

    __tablename__ = "learning_paths"
    __table_args__ = (UniqueConstraint("recommendation_id", name="uq_learning_paths_recommendation"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    estimated_effort: Mapped[str | None] = mapped_column(String(100), nullable=True)
    generation_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_refreshed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    objectives: Mapped[list["LearningObjective"]] = relationship(
        back_populates="learning_path", cascade="all, delete-orphan", order_by="LearningObjective.stage_order"
    )


class LearningObjective(Base, TimestampMixin):
    """A skill or technology objective with a concrete demonstration plan."""

    __tablename__ = "learning_objectives"
    __table_args__ = (Index("ix_learning_objectives_path_stage", "learning_path_id", "stage_order"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    learning_path_id: Mapped[int] = mapped_column(ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_id: Mapped[int | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    requirement_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    evidence_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    priority: Mapped[int] = mapped_column(default=1, nullable=False)
    stage_order: Mapped[int] = mapped_column(default=1, nullable=False)
    practical_exercise: Mapped[str] = mapped_column(Text, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    demonstration_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    project_application: Mapped[str] = mapped_column(Text, nullable=False)
    completion_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_effort: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    learning_path: Mapped["LearningPath"] = relationship(back_populates="objectives")
    prerequisites: Mapped[list["LearningObjectiveDependency"]] = relationship(
        foreign_keys="LearningObjectiveDependency.objective_id", back_populates="objective", cascade="all, delete-orphan"
    )


class LearningObjectiveDependency(Base, TimestampMixin):
    __tablename__ = "learning_objective_dependencies"
    __table_args__ = (UniqueConstraint("objective_id", "prerequisite_id", name="uq_learning_objective_dependency"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    objective_id: Mapped[int] = mapped_column(ForeignKey("learning_objectives.id", ondelete="CASCADE"), nullable=False, index=True)
    prerequisite_id: Mapped[int] = mapped_column(ForeignKey("learning_objectives.id", ondelete="CASCADE"), nullable=False, index=True)

    objective: Mapped["LearningObjective"] = relationship(foreign_keys=[objective_id], back_populates="prerequisites")
