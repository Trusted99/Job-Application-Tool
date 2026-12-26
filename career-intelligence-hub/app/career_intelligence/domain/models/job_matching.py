from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class JobRoleMatch(Base, TimestampMixin):
    """A persisted, explainable evaluation of one canonical job for one role."""

    __tablename__ = "job_role_matches"
    __table_args__ = (
        UniqueConstraint("canonical_job_id", "job_role_id", name="uq_job_role_matches_job_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    canonical_job_id: Mapped[int] = mapped_column(
        ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_role_id: Mapped[int] = mapped_column(
        ForeignKey("job_roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    matching_signals: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    matched_terms: Mapped[dict[str, list[str]]] = mapped_column(JSON, default=dict, nullable=False)
    exclusion_reasons: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    canonical_job: Mapped["CanonicalJob"] = relationship(back_populates="role_matches")
    job_role: Mapped["JobRole"] = relationship(back_populates="job_matches")
