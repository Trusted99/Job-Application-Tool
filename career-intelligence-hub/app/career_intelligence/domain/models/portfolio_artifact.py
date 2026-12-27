from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class PortfolioArtifact(Base, TimestampMixin):
    """A concrete portfolio artifact with explicit publication/verification state."""

    __tablename__ = "portfolio_artifacts"
    __table_args__ = (Index("ix_portfolio_artifacts_plan_status", "plan_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("project_execution_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("project_execution_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    portfolio_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("project_portfolio_evidence.id", ondelete="SET NULL"), nullable=True, index=True)
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reference_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False, index=True)
    status_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    produced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    artifact_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    plan: Mapped["ProjectExecutionPlan"] = relationship()
