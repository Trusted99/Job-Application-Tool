from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import CanonicalJob, JobCollectionRun, JobSource, SourceListing


class JobSourceService:
    @staticmethod
    def create(db: Session, name: str, source_type: str, *, base_url: str | None = None,
               is_active: bool = True, configuration: dict[str, Any] | None = None,
               supported_countries: list[str] | None = None,
               supported_locations: list[str] | None = None,
               authentication: dict[str, Any] | None = None,
               pagination_supported: bool = False,
               available_job_fields: list[str] | None = None,
               rate_limits: dict[str, Any] | None = None,
               api_available: bool = True,
               country_restrictions: dict[str, Any] | None = None) -> JobSource:
        if not name.strip() or not source_type.strip():
            raise ValueError("Source name and source type cannot be empty.")
        source = JobSource(name=name.strip(), source_type=source_type.strip(),
                           base_url=base_url.strip() if base_url else None,
                           is_active=is_active, configuration=configuration or {},
                           supported_countries=supported_countries or [],
                           supported_locations=supported_locations or [],
                           authentication=authentication or {},
                           pagination_supported=pagination_supported,
                           available_job_fields=available_job_fields or [],
                           rate_limits=rate_limits or {}, api_available=api_available,
                           country_restrictions=country_restrictions or {})
        db.add(source)
        db.commit()
        db.refresh(source)
        return source

    @staticmethod
    def get(db: Session, source_id: int) -> JobSource | None:
        return db.scalar(select(JobSource).options(selectinload(JobSource.source_listings)).where(JobSource.id == source_id))

    @staticmethod
    def list(db: Session, *, include_inactive: bool = True) -> list[JobSource]:
        statement = select(JobSource).order_by(JobSource.name)
        if not include_inactive:
            statement = statement.where(JobSource.is_active.is_(True))
        return list(db.scalars(statement).all())

    create_source = create
    get_source = get
    list_sources = list

    @staticmethod
    def update_capabilities(db: Session, source_id: int, **capabilities: Any) -> JobSource:
        source = db.get(JobSource, source_id)
        if source is None:
            raise ValueError("Job source not found.")
        allowed = {"supported_countries", "supported_locations", "authentication",
                   "pagination_supported", "available_job_fields", "rate_limits",
                   "api_available", "country_restrictions"}
        unknown = set(capabilities) - allowed
        if unknown:
            raise ValueError(f"Unsupported source capability: {sorted(unknown)[0]}.")
        for key, value in capabilities.items():
            setattr(source, key, value)
        db.commit()
        db.refresh(source)
        return source


class CanonicalJobService:
    @staticmethod
    def create(db: Session, title: str, *, company_name: str | None = None, **fields: Any) -> CanonicalJob:
        if not title.strip():
            raise ValueError("Job title cannot be empty.")
        allowed = {"company_website", "location", "country", "employment_type", "seniority",
                   "description", "application_url", "date_posted", "date_expires", "is_active"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unsupported canonical job field: {sorted(unknown)[0]}.")
        job = CanonicalJob(title=title.strip(), company_name=company_name.strip() if company_name else None, **fields)
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    @staticmethod
    def get(db: Session, job_id: int) -> CanonicalJob | None:
        return db.scalar(select(CanonicalJob).options(selectinload(CanonicalJob.source_listings)).where(CanonicalJob.id == job_id))

    @staticmethod
    def list(db: Session, *, include_inactive: bool = True) -> list[CanonicalJob]:
        statement = select(CanonicalJob).order_by(CanonicalJob.created_at.desc())
        if not include_inactive:
            statement = statement.where(CanonicalJob.is_active.is_(True))
        return list(db.scalars(statement).all())

    create_job = create
    get_job = get
    list_jobs = list


class JobCollectionRunService:
    @staticmethod
    def create(db: Session, job_source_id: int, *, started_at: datetime | None = None,
               status: str = "running") -> JobCollectionRun:
        if db.get(JobSource, job_source_id) is None:
            raise ValueError("Job source not found.")
        run = JobCollectionRun(job_source_id=job_source_id, started_at=started_at, status=status)
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @staticmethod
    def get(db: Session, run_id: int) -> JobCollectionRun | None:
        return db.scalar(select(JobCollectionRun).options(selectinload(JobCollectionRun.job_source)).where(JobCollectionRun.id == run_id))

    @staticmethod
    def list(db: Session, *, job_source_id: int | None = None) -> list[JobCollectionRun]:
        statement = select(JobCollectionRun).order_by(JobCollectionRun.started_at.desc())
        if job_source_id is not None:
            statement = statement.where(JobCollectionRun.job_source_id == job_source_id)
        return list(db.scalars(statement).all())

    @staticmethod
    def update_status(db: Session, run_id: int, status: str, *, completed_at: datetime | None = None,
                      listings_found: int | None = None, listings_created: int | None = None,
                      listings_updated: int | None = None, errors_count: int | None = None,
                      error_summary: str | None = None, skip_reason: str | None = None,
                      **metrics: Any) -> JobCollectionRun:
        run = db.get(JobCollectionRun, run_id)
        if run is None:
            raise ValueError("Collection run not found.")
        run.status = status
        if completed_at is not None:
            run.completed_at = completed_at
        for field, value in (("listings_found", listings_found), ("listings_created", listings_created),
                             ("listings_updated", listings_updated), ("errors_count", errors_count),
                             ("error_summary", error_summary), ("skip_reason", skip_reason)):
            if value is not None:
                setattr(run, field, value)
        allowed_metrics = {
            "providers_attempted", "providers_skipped", "jobs_retrieved", "jobs_normalized",
            "canonical_jobs_created", "duplicate_candidates", "role_matches_created", "role_matches_updated", "errors", "warnings",
        }
        unknown_metrics = set(metrics) - allowed_metrics
        if unknown_metrics:
            raise ValueError(f"Unsupported collection metric: {sorted(unknown_metrics)[0]}.")
        for field, value in metrics.items():
            setattr(run, field, value)
        db.commit()
        db.refresh(run)
        return run

    update = update_status

