from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import CanonicalJob, JobSource, SourceListing
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.employers import EmployerResolutionService


_SENSITIVE_KEY_PARTS = (
    "access_token",
    "api_key",
    "app_id",
    "app_key",
    "authorization",
    "client_secret",
    "credential",
    "password",
    "secret",
    "token",
)
_SENSITIVE_QUERY_PARTS = _SENSITIVE_KEY_PARTS + ("signature",)


@dataclass(frozen=True)
class JobImportResult:
    source_listing: SourceListing
    canonical_job: CanonicalJob
    listing_created: bool
    canonical_created: bool


class JobImportService:
    """Persist validated provider-neutral jobs without performing deduplication."""

    @classmethod
    def import_posting(
        cls,
        db: Session,
        job_source_id: int,
        posting: NormalizedJobPosting,
        *,
        canonical_job_id: int | None = None,
    ) -> JobImportResult:
        """Import one posting in an atomic transaction.

        A repeated non-null external ID for the same source updates its listing.
        Canonical jobs are only linked when explicitly requested or when the
        existing source listing already has a link. No title or employer
        matching is attempted.
        """
        try:
            with db.begin_nested():
                result = cls._import_posting(db, job_source_id, posting, canonical_job_id=canonical_job_id)
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise

    @classmethod
    def import_postings(
        cls,
        db: Session,
        job_source_id: int,
        postings: list[NormalizedJobPosting],
    ) -> list[JobImportResult]:
        """Import a batch atomically. Any failure rolls back the whole batch."""
        try:
            with db.begin_nested():
                results = [cls._import_posting(db, job_source_id, posting) for posting in postings]
            db.commit()
            return results
        except Exception:
            db.rollback()
            raise

    @classmethod
    def _import_posting(
        cls,
        db: Session,
        job_source_id: int,
        posting: NormalizedJobPosting,
        *,
        canonical_job_id: int | None,
    ) -> JobImportResult:
        source = db.get(JobSource, job_source_id)
        if source is None:
            raise ValueError("Job source not found.")
        if not isinstance(posting, NormalizedJobPosting):
            raise TypeError("posting must be a NormalizedJobPosting.")
        if not posting.title.strip():
            raise ValueError("Normalized job title cannot be empty.")

        employer_resolution = EmployerResolutionService.resolve_or_register(
            db, posting.company_name, website=posting.company_website,
            commit=False,
        )

        listing = None
        if posting.external_id is not None:
            listing = db.scalar(select(SourceListing).where(
                SourceListing.job_source_id == job_source_id,
                SourceListing.external_id == posting.external_id,
            ))

        existing_listing = listing is not None
        canonical = cls._resolve_canonical(db, posting, listing, canonical_job_id)
        canonical_created = canonical.id is None
        cls._apply_canonical_fields(canonical, posting)
        if employer_resolution.employer is not None:
            canonical.employer_id = employer_resolution.employer.id
        db.add(canonical)
        db.flush()

        if listing is None:
            listing = SourceListing(
                job_source_id=job_source_id,
                external_id=posting.external_id,
                canonical_job_id=canonical.id,
                external_url=posting.application_url,
                raw_payload=sanitize_provider_payload(posting.raw_source_payload),
                date_last_seen=datetime.now(timezone.utc),
            )
            db.add(listing)
        else:
            listing.canonical_job_id = canonical.id
            listing.external_url = posting.application_url
            listing.raw_payload = sanitize_provider_payload(posting.raw_source_payload)
            listing.date_last_seen = datetime.now(timezone.utc)
        db.flush()
        if employer_resolution.employer is not None:
            EmployerResolutionService.record_observation(
                db, employer_resolution.employer, source_listing_id=listing.id,
            )
        return JobImportResult(listing, canonical, not existing_listing, canonical_created)

    @staticmethod
    def _resolve_canonical(
        db: Session,
        posting: NormalizedJobPosting,
        listing: SourceListing | None,
        canonical_job_id: int | None,
    ) -> CanonicalJob:
        if canonical_job_id is not None:
            canonical = db.get(CanonicalJob, canonical_job_id)
            if canonical is None:
                raise ValueError("Canonical job not found.")
            return canonical
        if listing is not None and listing.canonical_job_id is not None:
            canonical = db.get(CanonicalJob, listing.canonical_job_id)
            if canonical is not None:
                return canonical
        return CanonicalJob(title=posting.title)

    @staticmethod
    def _apply_canonical_fields(canonical: CanonicalJob, posting: NormalizedJobPosting) -> None:
        canonical.title = posting.title
        fields: dict[str, Any] = {
            "company_name": posting.company_name,
            "company_website": posting.company_website,
            "location": posting.location,
            "country": posting.country,
            "employment_type": posting.employment_type,
            "seniority": posting.seniority,
            "description": posting.description,
            "application_url": posting.application_url,
            "date_posted": posting.date_posted,
            "date_expires": posting.date_expires,
            "salary_min": posting.salary_min,
            "salary_max": posting.salary_max,
            "salary_currency": posting.salary_currency,
            "salary_period": posting.salary_period,
            "salary_original": posting.salary_original,
        }
        # An update from a provider should not erase previously known optional
        # canonical data when that provider omits a field.
        for field, value in fields.items():
            if value is not None:
                setattr(canonical, field, value)

    import_job = import_posting
    persist = import_posting
    persist_batch = import_postings


def sanitize_provider_payload(value: Any, *, key: str | None = None) -> Any:
    """Remove credential-like fields and redact sensitive URL query values."""
    if key is not None and _is_sensitive_key(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(item_key): sanitize_provider_payload(item_value, key=str(item_key))
                for item_key, item_value in value.items() if not _is_sensitive_key(str(item_key))}
    if isinstance(value, list):
        return [sanitize_provider_payload(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_provider_payload(item) for item in value]
    if isinstance(value, str) and (value.startswith("http://") or value.startswith("https://")):
        return _redact_url(value)
    return value


def _is_sensitive_key(key: str) -> bool:
    normalized = key.casefold().replace("-", "_")
    return any(part in normalized for part in _SENSITIVE_KEY_PARTS)


def _redact_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        query = [(key, "[REDACTED]" if any(part in key.casefold() for part in _SENSITIVE_QUERY_PARTS) else item)
                 for key, item in parse_qsl(parsed.query, keep_blank_values=True)]
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))
    except ValueError:
        return value


JobNormalizationService = JobImportService
JobPersistenceService = JobImportService
