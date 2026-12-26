
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import CareerTrack, JobRole


class JobRoleService:
    """Handles dynamic job role management operations."""

    @staticmethod
    def create_role(
        db: Session,
        career_track_id: int,
        title: str,
        description: str | None = None,
        seniority: str | None = None,
    ) -> JobRole:
        """Create a job role under an active career track."""

        title = title.strip()

        if not title:
            raise ValueError("Job role title cannot be empty.")

        track = db.get(CareerTrack, career_track_id)

        if track is None:
            raise ValueError("Career track not found.")

        if not track.is_active:
            raise ValueError(
                "Cannot create a job role under an inactive career track."
            )

        role = JobRole(
            career_track_id=career_track_id,
            title=title,
            description=description.strip() if description else None,
            seniority=seniority.strip() if seniority else None,
        )

        db.add(role)

        try:
            db.commit()
            db.refresh(role)
            return role

        except IntegrityError as exc:
            db.rollback()
            raise ValueError(
                "A job role with this title already exists "
                "under this career track."
            ) from exc

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def list_roles(
        db: Session,
        career_track_id: int | None = None,
        include_inactive: bool = False,
        include_archived: bool = False,
    ) -> list[JobRole]:
        """Retrieve job roles with optional filters."""

        statement = (
            select(JobRole)
            .options(
                selectinload(JobRole.career_track),
                selectinload(JobRole.search_profile),
            )
            .order_by(JobRole.created_at.desc())
        )

        if career_track_id is not None:
            statement = statement.where(
                JobRole.career_track_id == career_track_id
            )

        if not include_inactive:
            statement = statement.where(
                JobRole.is_active.is_(True)
            )

        if not include_archived:
            statement = statement.where(
                JobRole.is_archived.is_(False)
            )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_role(
        db: Session,
        role_id: int,
    ) -> JobRole | None:
        """Retrieve a job role by ID."""

        statement = (
            select(JobRole)
            .options(
                selectinload(JobRole.career_track),
                selectinload(JobRole.search_profile),
            )
            .where(JobRole.id == role_id)
        )

        return db.scalars(statement).first()

    @staticmethod
    def update_role(
        db: Session,
        role_id: int,
        title: str | None = None,
        description: str | None = None,
        seniority: str | None = None,
    ) -> JobRole:
        """Update an existing job role."""

        role = JobRoleService.get_role(db, role_id)

        if role is None:
            raise ValueError("Job role not found.")

        if role.is_archived:
            raise ValueError("Cannot edit an archived job role.")

        if title is not None:
            title = title.strip()

            if not title:
                raise ValueError("Job role title cannot be empty.")

            role.title = title

        if description is not None:
            role.description = description.strip() or None

        if seniority is not None:
            role.seniority = seniority.strip() or None

        try:
            db.commit()
            db.refresh(role)
            return role

        except IntegrityError as exc:
            db.rollback()
            raise ValueError(
                "Another job role with this title already exists "
                "under this career track."
            ) from exc

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def set_active(
        db: Session,
        role_id: int,
        is_active: bool,
    ) -> JobRole:
        """Enable or disable a job role."""

        role = JobRoleService.get_role(db, role_id)

        if role is None:
            raise ValueError("Job role not found.")

        if role.is_archived:
            raise ValueError("Cannot activate or modify an archived role.")

        if is_active and not role.career_track.is_active:
            raise ValueError(
                "Cannot activate a role under an inactive career track."
            )

        role.is_active = is_active

        try:
            db.commit()
            db.refresh(role)
            return role

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def archive_role(
        db: Session,
        role_id: int,
    ) -> JobRole:
        """Archive a job role without deleting its records."""

        role = JobRoleService.get_role(db, role_id)

        if role is None:
            raise ValueError("Job role not found.")

        if role.is_archived:
            raise ValueError("Job role is already archived.")

        role.is_active = False
        role.is_archived = True

        try:
            db.commit()
            db.refresh(role)
            return role

        except Exception:
            db.rollback()
            raise
