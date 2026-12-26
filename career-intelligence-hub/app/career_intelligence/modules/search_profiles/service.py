from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import JobRole, RoleSearchProfile, RoleSearchTerm


class SearchProfileService:
    """Manage role search profiles and their categorized search terms."""

    TERM_TYPES = frozenset({"alternative_title", "keyword", "required_skill", "exclusion"})
    REMOTE_PREFERENCES = frozenset({"any", "remote", "hybrid", "onsite"})

    @staticmethod
    def _clean_list(values: Iterable[str] | None) -> list[str]:
        if values is None:
            return []
        cleaned: list[str] = []
        seen: set[str] = set()
        for value in values:
            item = value.strip()
            key = item.casefold()
            if item and key not in seen:
                cleaned.append(item)
                seen.add(key)
        return cleaned

    @classmethod
    def create_profile(
        cls,
        db: Session,
        job_role_id: int,
        *,
        location: str | None = None,
        remote_preference: str = "any",
        employment_type: str | None = None,
        employment_types: Iterable[str] | None = None,
        preferred_seniority: str | None = None,
        preferred_countries: Iterable[str] | None = None,
        preferred_locations: Iterable[str] | None = None,
        min_experience_years: float | None = None,
        max_experience_years: float | None = None,
        is_enabled: bool = True,
    ) -> RoleSearchProfile:
        if db.get(JobRole, job_role_id) is None:
            raise ValueError("Job role not found.")
        if db.scalar(select(RoleSearchProfile.id).where(RoleSearchProfile.job_role_id == job_role_id)):
            raise ValueError("A search profile already exists for this job role.")
        remote_preference = remote_preference.strip().casefold()
        if remote_preference not in cls.REMOTE_PREFERENCES:
            raise ValueError("Remote preference must be any, remote, hybrid, or onsite.")
        cls._validate_experience(min_experience_years, max_experience_years)

        profile = RoleSearchProfile(
            job_role_id=job_role_id,
            location=location.strip() or None if location else None,
            remote_preference=remote_preference,
            employment_type=employment_type.strip() or None if employment_type else None,
            employment_types=cls._clean_list(employment_types),
            preferred_seniority=preferred_seniority.strip() or None if preferred_seniority else None,
            preferred_countries=cls._clean_list(preferred_countries),
            preferred_locations=cls._clean_list(preferred_locations),
            min_experience_years=min_experience_years,
            max_experience_years=max_experience_years,
            is_enabled=is_enabled,
        )
        db.add(profile)
        try:
            db.commit()
            db.refresh(profile)
            return profile
        except IntegrityError as exc:
            db.rollback()
            raise ValueError("A search profile already exists for this job role.") from exc
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def _validate_experience(minimum: float | None, maximum: float | None) -> None:
        if minimum is not None and minimum < 0 or maximum is not None and maximum < 0:
            raise ValueError("Experience preferences cannot be negative.")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Minimum experience cannot exceed maximum experience.")

    @staticmethod
    def get_profile(db: Session, profile_id: int) -> RoleSearchProfile | None:
        statement = (select(RoleSearchProfile)
                     .options(selectinload(RoleSearchProfile.search_terms), selectinload(RoleSearchProfile.job_role))
                     .where(RoleSearchProfile.id == profile_id))
        return db.scalar(statement)

    @staticmethod
    def get_by_job_role_id(db: Session, job_role_id: int) -> RoleSearchProfile | None:
        statement = (select(RoleSearchProfile)
                     .options(selectinload(RoleSearchProfile.search_terms), selectinload(RoleSearchProfile.job_role))
                     .where(RoleSearchProfile.job_role_id == job_role_id))
        return db.scalar(statement)

    @classmethod
    def get_profile_by_job_role_id(cls, db: Session, job_role_id: int) -> RoleSearchProfile | None:
        """Retrieve a profile by its owning job role ID."""
        return cls.get_by_job_role_id(db, job_role_id)

    @staticmethod
    def list_profiles(db: Session) -> list[RoleSearchProfile]:
        statement = (select(RoleSearchProfile)
                     .options(selectinload(RoleSearchProfile.search_terms), selectinload(RoleSearchProfile.job_role))
                     .order_by(RoleSearchProfile.id))
        return list(db.scalars(statement).all())

    @classmethod
    def update_preferences(cls, db: Session, profile_id: int, **updates: object) -> RoleSearchProfile:
        profile = cls.get_profile(db, profile_id)
        if profile is None:
            raise ValueError("Search profile not found.")
        allowed = {"location", "remote_preference", "employment_type", "employment_types",
                   "preferred_seniority", "preferred_countries", "preferred_locations",
                   "min_experience_years", "max_experience_years", "is_enabled"}
        unknown = set(updates) - allowed
        if unknown:
            raise ValueError(f"Unsupported preference: {sorted(unknown)[0]}.")
        candidate = {key: value for key, value in updates.items() if value is not None}
        minimum = candidate.get("min_experience_years", profile.min_experience_years)
        maximum = candidate.get("max_experience_years", profile.max_experience_years)
        cls._validate_experience(minimum, maximum)  # type: ignore[arg-type]
        if "remote_preference" in candidate:
            remote = str(candidate["remote_preference"]).strip().casefold()
            if remote not in cls.REMOTE_PREFERENCES:
                raise ValueError("Remote preference must be any, remote, hybrid, or onsite.")
            candidate["remote_preference"] = remote
        for key in ("preferred_countries", "preferred_locations", "employment_types"):
            if key in candidate:
                candidate[key] = cls._clean_list(candidate[key])  # type: ignore[arg-type]
        for key in ("location", "employment_type", "preferred_seniority"):
            if key in candidate:
                candidate[key] = str(candidate[key]).strip() or None
        for key, value in candidate.items():
            setattr(profile, key, value)
        try:
            db.commit()
            db.refresh(profile)
            return profile
        except Exception:
            db.rollback()
            raise

    @classmethod
    def add_term(cls, db: Session, profile_id: int, term: str, term_type: str) -> RoleSearchTerm:
        profile = db.get(RoleSearchProfile, profile_id)
        if profile is None:
            raise ValueError("Search profile not found.")
        normalized_type = cls._validate_term_type(term_type)
        clean_term = term.strip()
        if not clean_term:
            raise ValueError("Search term cannot be empty.")
        existing = db.scalar(select(RoleSearchTerm.id).where(
            RoleSearchTerm.search_profile_id == profile_id,
            RoleSearchTerm.term_type == normalized_type,
        ))
        terms = db.scalars(select(RoleSearchTerm).where(
            RoleSearchTerm.search_profile_id == profile_id,
            RoleSearchTerm.term_type == normalized_type,
        ))
        if existing and any(item.term.casefold() == clean_term.casefold() for item in terms):
            raise ValueError("This term already exists in that category.")
        item = RoleSearchTerm(search_profile_id=profile_id, term=clean_term, term_type=normalized_type)
        db.add(item)
        try:
            db.commit()
            db.refresh(item)
            return item
        except IntegrityError as exc:
            db.rollback()
            raise ValueError("This term already exists in that category.") from exc
        except Exception:
            db.rollback()
            raise

    @classmethod
    def list_terms(cls, db: Session, profile_id: int) -> list[RoleSearchTerm]:
        if db.get(RoleSearchProfile, profile_id) is None:
            raise ValueError("Search profile not found.")
        return list(db.scalars(select(RoleSearchTerm).where(
            RoleSearchTerm.search_profile_id == profile_id
        ).order_by(RoleSearchTerm.term_type, RoleSearchTerm.term)).all())

    @classmethod
    def update_term(cls, db: Session, term_id: int, *, term: str | None = None,
                    term_type: str | None = None) -> RoleSearchTerm:
        item = db.get(RoleSearchTerm, term_id)
        if item is None:
            raise ValueError("Search term not found.")
        if term is not None:
            if not term.strip():
                raise ValueError("Search term cannot be empty.")
            item.term = term.strip()
        if term_type is not None:
            item.term_type = cls._validate_term_type(term_type)
        siblings = db.scalars(select(RoleSearchTerm).where(
            RoleSearchTerm.search_profile_id == item.search_profile_id,
            RoleSearchTerm.term_type == item.term_type,
            RoleSearchTerm.id != item.id,
        ))
        if any(other.term.casefold() == item.term.casefold() for other in siblings):
            db.rollback()
            raise ValueError("This term already exists in that category.")
        try:
            db.commit()
            db.refresh(item)
            return item
        except IntegrityError as exc:
            db.rollback()
            raise ValueError("This term already exists in that category.") from exc
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def remove_term(db: Session, term_id: int) -> None:
        item = db.get(RoleSearchTerm, term_id)
        if item is None:
            raise ValueError("Search term not found.")
        try:
            db.delete(item)
            db.commit()
        except Exception:
            db.rollback()
            raise

    @classmethod
    def _validate_term_type(cls, term_type: str) -> str:
        normalized = term_type.strip().casefold()
        if normalized not in cls.TERM_TYPES:
            choices = ", ".join(sorted(cls.TERM_TYPES))
            raise ValueError(f"Invalid term category. Choose one of: {choices}.")
        return normalized
