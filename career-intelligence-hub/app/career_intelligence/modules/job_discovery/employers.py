from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import Employer, EmployerIdentityReview, EmployerObservation


@dataclass(frozen=True)
class EmployerResolutionResult:
    employer: Employer | None
    created: bool = False
    ambiguous: bool = False
    review: EmployerIdentityReview | None = None


class EmployerResolutionService:
    """Resolve employers conservatively and preserve ambiguous identities."""

    @classmethod
    def resolve_or_register(
        cls,
        db: Session,
        employer_name: str | None,
        *,
        website: str | None = None,
        domain_verified: bool = False,
        industry: str | None = None,
        headquarters_location: str | None = None,
        country: str | None = None,
        description: str | None = None,
        company_size: str | None = None,
        linkedin_url: str | None = None,
        source_listing_id: int | None = None,
        commit: bool = True,
    ) -> EmployerResolutionResult:
        if not employer_name or not employer_name.strip():
            return EmployerResolutionResult(None)
        normalized_name = normalize_employer_name(employer_name)
        domain = normalize_domain(website)
        name_matches = list(db.scalars(select(Employer).where(Employer.normalized_name == normalized_name)).all())
        domain_matches = []
        if domain:
            domain_matches = list(db.scalars(select(Employer).where(
                Employer.website_domain == domain, Employer.domain_verified.is_(True)
            )).all())
        candidates = {item.id: item for item in (*name_matches, *domain_matches)}
        if len(candidates) > 1:
            result = cls._ambiguous(db, employer_name, normalized_name, domain, list(candidates), commit=commit)
            return result
        employer = next(iter(candidates.values()), None)
        created = False
        try:
            if employer is None:
                employer = Employer(
                    name=employer_name.strip(), normalized_name=normalized_name,
                    website_domain=domain, domain_verified=domain_verified,
                    industry=industry, headquarters_location=headquarters_location,
                    country=country, description=description, company_size=company_size,
                    linkedin_url=linkedin_url,
                )
                db.add(employer)
                db.flush()
                created = True
            else:
                cls._update_without_downgrading(
                    employer, domain=domain, domain_verified=domain_verified,
                    industry=industry, headquarters_location=headquarters_location,
                    country=country, description=description, company_size=company_size,
                    linkedin_url=linkedin_url,
                )
                employer.last_observed_at = datetime.now(timezone.utc)
                db.flush()
            if source_listing_id is not None:
                cls.record_observation(
                    db, employer, source_listing_id=source_listing_id,
                    industry=industry, company_size=company_size,
                    headquarters_location=headquarters_location, country=country,
                )
            if commit:
                db.commit()
                db.refresh(employer)
            return EmployerResolutionResult(employer, created=created)
        except Exception:
            if commit:
                db.rollback()
            raise

    @staticmethod
    def record_observation(
        db: Session,
        employer: Employer,
        *,
        source_listing_id: int | None = None,
        industry: str | None = None,
        company_size: str | None = None,
        headquarters_location: str | None = None,
        country: str | None = None,
    ) -> EmployerObservation:
        observation = EmployerObservation(
            employer_id=employer.id, source_listing_id=source_listing_id,
            industry=industry, company_size=company_size,
            headquarters_location=headquarters_location, country=country,
        )
        db.add(observation)
        db.flush()
        return observation

    @staticmethod
    def _update_without_downgrading(
        employer: Employer, *, domain: str | None, domain_verified: bool,
        industry: str | None, headquarters_location: str | None, country: str | None,
        description: str | None, company_size: str | None, linkedin_url: str | None,
    ) -> None:
        if employer.website_domain is None and domain:
            employer.website_domain = domain
        if domain_verified and domain:
            employer.website_domain = domain
            employer.domain_verified = True
        for field, value in {
            "industry": industry, "headquarters_location": headquarters_location,
            "country": country, "description": description,
            "company_size": company_size, "linkedin_url": linkedin_url,
        }.items():
            if value and (getattr(employer, field) is None or domain_verified):
                setattr(employer, field, value)

    @staticmethod
    def _ambiguous(db: Session, supplied_name: str, normalized_name: str,
                   domain: str | None, candidate_ids: list[int], *, commit: bool) -> EmployerResolutionResult:
        review = db.scalar(select(EmployerIdentityReview).where(
            EmployerIdentityReview.supplied_name == supplied_name.strip(),
            EmployerIdentityReview.status == "pending",
        ))
        if review is None:
            review = EmployerIdentityReview(
                supplied_name=supplied_name.strip(), normalized_name=normalized_name,
                supplied_domain=domain, candidate_employer_ids=sorted(candidate_ids), status="pending",
            )
            db.add(review)
        else:
            review.candidate_employer_ids = sorted(candidate_ids)
        db.flush()
        if commit:
            db.commit()
            db.refresh(review)
        return EmployerResolutionResult(None, ambiguous=True, review=review)


def normalize_employer_name(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()
    return re.sub(r"\s+", " ", normalized)


def normalize_domain(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlsplit(value if "://" in value else f"https://{value}")
    domain = (parsed.hostname or "").casefold().removeprefix("www.")
    return domain or None
