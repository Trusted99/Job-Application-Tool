
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class RoleSearchProfile(Base, TimestampMixin):
    """Defines search preferences for an individual job role."""

    __tablename__ = "role_search_profiles"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    job_role_id: Mapped[int] = mapped_column(
        ForeignKey("job_roles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    location: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    remote_preference: Mapped[str] = mapped_column(
        String(30),
        default="any",
        nullable=False,
    )

    employment_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    preferred_seniority: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
    )

    preferred_countries: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False,
    )

    preferred_locations: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False,
    )

    employment_types: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False,
    )

    min_experience_years: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    max_experience_years: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    job_role: Mapped["JobRole"] = relationship(
        back_populates="search_profile",
    )

    search_terms: Mapped[list["RoleSearchTerm"]] = relationship(
        back_populates="search_profile",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "remote_preference IN ('any', 'remote', 'hybrid', 'onsite')",
            name="valid_remote_preference",
        ),
        CheckConstraint(
            "min_experience_years IS NULL OR min_experience_years >= 0",
            name="nonnegative_min_experience",
        ),
        CheckConstraint(
            "max_experience_years IS NULL OR max_experience_years >= 0",
            name="nonnegative_max_experience",
        ),
        CheckConstraint(
            "min_experience_years IS NULL "
            "OR max_experience_years IS NULL "
            "OR min_experience_years <= max_experience_years",
            name="valid_experience_range",
        ),
    )


class RoleSearchTerm(Base, TimestampMixin):
    """Stores search keywords and exclusion terms for a role."""

    __tablename__ = "role_search_terms"

    __table_args__ = (
        UniqueConstraint(
            "search_profile_id",
            "term",
            "term_type",
            name="uq_role_search_terms_profile_term_type",
        ),
        CheckConstraint(
            "term_type IN ('keyword', 'alternative_title', 'required_skill', 'exclusion')",
            name="valid_search_term_type",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    search_profile_id: Mapped[int] = mapped_column(
        ForeignKey(
            "role_search_profiles.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    term: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    term_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    search_profile: Mapped["RoleSearchProfile"] = relationship(
        back_populates="search_terms",
    )
