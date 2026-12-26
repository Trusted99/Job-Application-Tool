
from sqlalchemy import select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import Candidate


class CandidateService:
    """Handles candidate profile operations."""

    @staticmethod
    def get_profile(db: Session) -> Candidate | None:
        """Retrieve the candidate profile."""

        statement = select(Candidate).order_by(Candidate.id)

        return db.scalars(statement).first()

    @staticmethod
    def create_profile(
        db: Session,
        full_name: str,
        email: str | None = None,
        location: str | None = None,
        professional_summary: str | None = None,
    ) -> Candidate:
        """Create the initial candidate profile."""

        existing_profile = CandidateService.get_profile(db)

        if existing_profile is not None:
            raise ValueError(
                "A candidate profile already exists. "
                "Use the update command instead."
            )

        candidate = Candidate(
            full_name=full_name,
            email=email,
            location=location,
            professional_summary=professional_summary,
        )

        db.add(candidate)
        db.commit()
        db.refresh(candidate)

        return candidate

    @staticmethod
    def update_profile(
        db: Session,
        full_name: str | None = None,
        email: str | None = None,
        location: str | None = None,
        professional_summary: str | None = None,
    ) -> Candidate:
        """Update the existing candidate profile."""

        candidate = CandidateService.get_profile(db)

        if candidate is None:
            raise ValueError("No candidate profile exists.")

        updates = {
            "full_name": full_name,
            "email": email,
            "location": location,
            "professional_summary": professional_summary,
        }

        for field, value in updates.items():
            if value is not None:
                setattr(candidate, field, value)

        db.commit()
        db.refresh(candidate)

        return candidate
