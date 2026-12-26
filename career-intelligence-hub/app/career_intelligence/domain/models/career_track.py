
from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class CareerTrack(Base, TimestampMixin):
    """Represents a broad professional career direction."""

    __tablename__ = "career_tracks"

    __table_args__ = (
        UniqueConstraint(
            "candidate_id",
            "name",
            name="uq_career_tracks_candidate_name",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
    )

    candidate: Mapped["Candidate"] = relationship(
        back_populates="career_tracks",
    )

    job_roles: Mapped[list["JobRole"]] = relationship(
        back_populates="career_track",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<CareerTrack(id={self.id}, name={self.name!r})>"
