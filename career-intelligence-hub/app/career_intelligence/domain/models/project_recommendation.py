from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class ProjectRecommendation(Base, TimestampMixin):
    """A project proposal justified by persisted market and problem evidence."""

    __tablename__ = "project_recommendations"
    __table_args__ = (
        UniqueConstraint("normalized_title", name="uq_project_recommendations_normalized_title"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    project_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    proposed_solution: Mapped[str] = mapped_column(Text, nullable=False)
    target_industry: Mapped[str | None] = mapped_column(String(150), nullable=True)
    market_demand_indicators: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recommendation_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    expected_deliverables: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    suggested_complexity: Mapped[str | None] = mapped_column(String(30), nullable=True)
    estimated_effort: Mapped[str | None] = mapped_column(String(100), nullable=True)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    first_generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_refreshed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    evidence: Mapped[list["ProjectRecommendationEvidence"]] = relationship(
        back_populates="recommendation", cascade="all, delete-orphan"
    )


class ProjectRecommendationEvidence(Base, TimestampMixin):
    """A traceable market fact or requirement used by a recommendation."""

    __tablename__ = "project_recommendation_evidence"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("project_recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    problem_id: Mapped[int | None] = mapped_column(ForeignKey("problems.id", ondelete="SET NULL"), nullable=True, index=True)
    canonical_job_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    source_listing_id: Mapped[int | None] = mapped_column(ForeignKey("source_listings.id", ondelete="SET NULL"), nullable=True, index=True)
    employer_id: Mapped[int | None] = mapped_column(ForeignKey("employers.id", ondelete="SET NULL"), nullable=True, index=True)
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_id: Mapped[int | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), nullable=True, index=True)
    job_role_id: Mapped[int | None] = mapped_column(ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True, index=True)
    career_track_id: Mapped[int | None] = mapped_column(ForeignKey("career_tracks.id", ondelete="SET NULL"), nullable=True, index=True)
    evidence_kind: Mapped[str] = mapped_column(String(30), nullable=False, default="observed")
    requirement_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    recommendation: Mapped["ProjectRecommendation"] = relationship(back_populates="evidence")
