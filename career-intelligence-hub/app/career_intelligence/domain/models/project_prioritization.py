from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Index, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class ProjectEvaluation(Base, TimestampMixin):
    """Immutable-in-practice snapshot of one configurable project evaluation."""

    __tablename__ = "project_evaluations"
    __table_args__ = (Index("ix_project_evaluations_recommendation_date", "recommendation_id", "evaluated_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    scoring_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    scoring_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    missing_data: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    portfolio_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    portfolio_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    recommendation: Mapped["ProjectRecommendation"] = relationship()


class ProjectSelection(Base, TimestampMixin):
    """Historical selection/reconsideration event for a recommendation."""

    __tablename__ = "project_selections"
    __table_args__ = (Index("ix_project_selections_recommendation_date", "recommendation_id", "selected_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    selected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    recommendation: Mapped["ProjectRecommendation"] = relationship()
