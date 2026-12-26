from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class Skill(Base, TimestampMixin):
    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("normalized_name", name="uq_skills_normalized_name"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    job_links: Mapped[list["CanonicalJobSkill"]] = relationship(back_populates="skill", cascade="all, delete-orphan")


class Technology(Base, TimestampMixin):
    __tablename__ = "technologies"
    __table_args__ = (UniqueConstraint("normalized_name", name="uq_technologies_normalized_name"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    job_links: Mapped[list["CanonicalJobTechnology"]] = relationship(back_populates="technology", cascade="all, delete-orphan")


class CanonicalJobSkill(Base, TimestampMixin):
    __tablename__ = "canonical_job_skills"
    __table_args__ = (UniqueConstraint("canonical_job_id", "skill_id", name="uq_canonical_job_skills_job_skill"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    canonical_job_id: Mapped[int] = mapped_column(ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True)
    skill: Mapped["Skill"] = relationship(back_populates="job_links")
    canonical_job: Mapped["CanonicalJob"] = relationship(back_populates="skill_links")


class CanonicalJobTechnology(Base, TimestampMixin):
    __tablename__ = "canonical_job_technologies"
    __table_args__ = (UniqueConstraint("canonical_job_id", "technology_id", name="uq_canonical_job_technologies_job_technology"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    canonical_job_id: Mapped[int] = mapped_column(ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    technology_id: Mapped[int] = mapped_column(ForeignKey("technologies.id", ondelete="CASCADE"), nullable=False, index=True)
    technology: Mapped["Technology"] = relationship(back_populates="job_links")
    canonical_job: Mapped["CanonicalJob"] = relationship(back_populates="technology_links")


class JobAttributeEvidence(Base, TimestampMixin):
    __tablename__ = "job_attribute_evidence"
    __table_args__ = (
        Index("ix_job_attribute_evidence_kind", "attribute_kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    canonical_job_id: Mapped[int] = mapped_column(ForeignKey("canonical_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_id: Mapped[int | None] = mapped_column(ForeignKey("technologies.id", ondelete="SET NULL"), nullable=True, index=True)
    source_listing_id: Mapped[int | None] = mapped_column(ForeignKey("source_listings.id", ondelete="SET NULL"), nullable=True, index=True)
    attribute_kind: Mapped[str] = mapped_column(String(30), nullable=False)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    original_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    canonical_job: Mapped["CanonicalJob"] = relationship(back_populates="attribute_evidence")
