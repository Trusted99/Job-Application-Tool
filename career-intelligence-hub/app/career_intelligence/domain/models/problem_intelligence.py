from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class Problem(Base, TimestampMixin):
    """A conservatively grouped market problem supported by job evidence."""

    __tablename__ = "problems"
    __table_args__ = (
        UniqueConstraint("normalized_title", "problem_category", name="uq_problems_normalized_title_category"),
        Index("ix_problems_normalized_title", "normalized_title"),
        Index("ix_problems_category", "problem_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    problem_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    relevant_industry: Mapped[str | None] = mapped_column(String(150), nullable=True)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_strength: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    evidence: Mapped[list["ProblemEvidence"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan"
    )


class ProblemEvidence(Base, TimestampMixin):
    """Traceability record for an observed or interpreted problem statement."""

    __tablename__ = "problem_evidence"
    __table_args__ = (
        Index("ix_problem_evidence_problem_observed", "problem_id", "observed_at"),
        Index("ix_problem_evidence_job", "canonical_job_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True)
    canonical_job_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    source_listing_id: Mapped[int | None] = mapped_column(ForeignKey("source_listings.id", ondelete="SET NULL"), nullable=True, index=True)
    employer_id: Mapped[int | None] = mapped_column(ForeignKey("employers.id", ondelete="SET NULL"), nullable=True, index=True)
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_id: Mapped[int | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), nullable=True, index=True)
    job_role_id: Mapped[int | None] = mapped_column(ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True, index=True)
    career_track_id: Mapped[int | None] = mapped_column(ForeignKey("career_tracks.id", ondelete="SET NULL"), nullable=True, index=True)
    evidence_kind: Mapped[str] = mapped_column(String(30), default="observed", nullable=False)
    evidence_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    problem: Mapped["Problem"] = relationship(back_populates="evidence")
