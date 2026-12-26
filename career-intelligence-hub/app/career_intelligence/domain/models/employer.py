from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class Employer(Base, TimestampMixin):
    """An employer identity resolved conservatively from observed job data."""

    __tablename__ = "employers"
    __table_args__ = (
        Index("ix_employers_normalized_name", "normalized_name"),
        Index("ix_employers_website_domain", "website_domain"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False)
    website_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    domain_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    industry: Mapped[str | None] = mapped_column(String(150), nullable=True)
    headquarters_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    company_size: Mapped[str | None] = mapped_column(String(100), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    first_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    jobs: Mapped[list["CanonicalJob"]] = relationship(back_populates="employer")
    observations: Mapped[list["EmployerObservation"]] = relationship(
        back_populates="employer", cascade="all, delete-orphan"
    )


class EmployerObservation(Base, TimestampMixin):
    """A lightweight historical snapshot of employer information."""

    __tablename__ = "employer_observations"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    employer_id: Mapped[int] = mapped_column(
        ForeignKey("employers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_listing_id: Mapped[int | None] = mapped_column(
        ForeignKey("source_listings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    industry: Mapped[str | None] = mapped_column(String(150), nullable=True)
    company_size: Mapped[str | None] = mapped_column(String(100), nullable=True)
    headquarters_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    observation_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    employer: Mapped["Employer"] = relationship(back_populates="observations")


class EmployerIdentityReview(Base, TimestampMixin):
    """An unresolved employer identity requiring a later human decision."""

    __tablename__ = "employer_identity_reviews"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    supplied_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    supplied_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    candidate_employer_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
