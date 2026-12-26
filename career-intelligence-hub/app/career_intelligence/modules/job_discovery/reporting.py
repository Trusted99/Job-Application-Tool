from sqlalchemy import func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import JobCollectionRun, JobSource


class DiscoveryReportService:
    """Read-only reporting over persisted collection runs."""

    @staticmethod
    def latest(db: Session) -> JobCollectionRun | None:
        return db.scalar(select(JobCollectionRun).order_by(JobCollectionRun.started_at.desc(), JobCollectionRun.id.desc()).limit(1))

    @staticmethod
    def history(db: Session, *, limit: int = 20) -> list[JobCollectionRun]:
        return list(db.scalars(select(JobCollectionRun).order_by(JobCollectionRun.started_at.desc(), JobCollectionRun.id.desc()).limit(limit)).all())

    @staticmethod
    def provider_performance(db: Session, *, limit: int = 100) -> list[dict[str, object]]:
        runs = list(db.scalars(select(JobCollectionRun).options().order_by(JobCollectionRun.started_at.desc()).limit(limit)).all())
        grouped: dict[int, dict[str, object]] = {}
        for run in runs:
            item = grouped.setdefault(run.job_source_id, {
                "job_source_id": run.job_source_id, "runs": 0, "completed": 0,
                "failed": 0, "skipped": 0, "jobs_retrieved": 0, "listings_created": 0,
                "listings_updated": 0, "errors": 0,
            })
            item["runs"] = int(item["runs"]) + 1
            item[run.status] = int(item.get(run.status, 0)) + 1
            item["jobs_retrieved"] = int(item["jobs_retrieved"]) + run.jobs_retrieved
            item["listings_created"] = int(item["listings_created"]) + run.listings_created
            item["listings_updated"] = int(item["listings_updated"]) + run.listings_updated
            item["errors"] = int(item["errors"]) + run.errors_count
        sources = {source.id: source.name for source in db.scalars(select(JobSource)).all()}
        for item in grouped.values():
            item["provider"] = sources.get(item["job_source_id"], "Unknown")
        return list(grouped.values())

    @staticmethod
    def summarize(run: JobCollectionRun | None) -> dict[str, object] | None:
        if run is None:
            return None
        return {
            "id": run.id, "job_source_id": run.job_source_id, "status": run.status,
            "started_at": run.started_at, "completed_at": run.completed_at,
            "providers_attempted": run.providers_attempted, "providers_skipped": run.providers_skipped,
            "jobs_retrieved": run.jobs_retrieved, "jobs_normalized": run.jobs_normalized,
            "listings_created": run.listings_created, "listings_updated": run.listings_updated,
            "canonical_jobs_created": run.canonical_jobs_created,
            "duplicate_candidates": run.duplicate_candidates,
            "role_matches_created": run.role_matches_created,
            "role_matches_updated": run.role_matches_updated,
            "errors": run.errors, "warnings": run.warnings,
        }
