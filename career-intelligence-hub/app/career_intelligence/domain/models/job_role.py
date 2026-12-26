
from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class JobRole(Base, TimestampMixin):
    """Represents a specific professional job role."""

    __tablename__ = "job_roles"

    __table_args__ = (
        UniqueConstraint(
            "career_track_id",
            "title",
            name="uq_job_roles_track_title",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    career_track_id: Mapped[int] = mapped_column(
        ForeignKey("career_tracks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    seniority: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    career_track: Mapped["CareerTrack"] = relationship(
        back_populates="job_roles",
    )

    search_profile: Mapped["RoleSearchProfile | None"] = relationship(
        back_populates="job_role",
        cascade="all, delete-orphan",
        uselist=False,
    )

    job_matches: Mapped[list["JobRoleMatch"]] = relationship(
        back_populates="job_role", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<JobRole(id={self.id}, title={self.title!r})>"
