
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import CareerTrack


class CareerTrackService:
    """Handles career track management operations."""

    @staticmethod
    def create_track(
        db: Session,
        candidate_id: int,
        name: str,
        description: str | None = None,
    ) -> CareerTrack:
        """Create a new career track."""

        if not name.strip():
            raise ValueError("Career track name cannot be empty.")

        track = CareerTrack(
            candidate_id=candidate_id,
            name=name.strip(),
            description=description.strip() if description else None,
        )

        db.add(track)

        try:
            db.commit()
            db.refresh(track)
            return track

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def list_tracks(
        db: Session,
        include_inactive: bool = False,
    ) -> list[CareerTrack]:
        """Retrieve all career tracks."""

        statement = (
            select(CareerTrack)
            .options(selectinload(CareerTrack.job_roles))
            .order_by(CareerTrack.created_at.desc())
        )

        if not include_inactive:
            statement = statement.where(
                CareerTrack.is_active.is_(True)
            )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_track(
        db: Session,
        track_id: int,
    ) -> CareerTrack | None:
        """Retrieve a career track by ID."""

        statement = (
            select(CareerTrack)
            .options(selectinload(CareerTrack.job_roles))
            .where(CareerTrack.id == track_id)
        )

        return db.scalars(statement).first()

    @staticmethod
    def update_track(
        db: Session,
        track_id: int,
        name: str | None = None,
        description: str | None = None,
    ) -> CareerTrack:
        """Update an existing career track."""

        track = CareerTrackService.get_track(db, track_id)

        if track is None:
            raise ValueError("Career track not found.")

        if not track.is_active:
            raise ValueError("Cannot edit an inactive career track.")

        if name is not None:
            if not name.strip():
                raise ValueError(
                    "Career track name cannot be empty."
                )

            track.name = name.strip()

        if description is not None:
            track.description = description.strip() or None

        try:
            db.commit()
            db.refresh(track)
            return track

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def archive_track(
        db: Session,
        track_id: int,
    ) -> CareerTrack:
        """Archive a career track without deleting its records."""

        track = CareerTrackService.get_track(db, track_id)

        if track is None:
            raise ValueError("Career track not found.")

        if not track.is_active:
            raise ValueError("Career track is already inactive.")

        track.is_active = False

        try:
            db.commit()
            db.refresh(track)
            return track

        except Exception:
            db.rollback()
            raise
