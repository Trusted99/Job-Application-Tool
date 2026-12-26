from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import JobCollectionRun, JobRole, JobRoleMatch, JobSource, ProviderCredential, RoleSearchProfile
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.capabilities import ProviderCapabilityService
from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
from career_intelligence.modules.job_discovery.credentials import CredentialService
from career_intelligence.modules.job_discovery.duplicates import DuplicateDetectionService
from career_intelligence.modules.job_discovery.matching import JobRoleMatchingService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobCollectionRunService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DiscoveryRequest:
    country: str
    location: str | None = None


@dataclass(frozen=True)
class DiscoveryExecutionReport:
    runs: list[JobCollectionRun]

    @property
    def run_ids(self) -> list[int]:
        return [run.id for run in self.runs]


class DiscoveryOrchestrationService:
    """Coordinate provider collection and downstream job processing."""

    def __init__(self, registry: ConnectorRegistry | None = None,
                 *, duplicate_detector: DuplicateDetectionService | None = None,
                 role_matcher: JobRoleMatchingService | None = None) -> None:
        self.registry = registry or ConnectorRegistry()
        self.duplicate_detector = duplicate_detector or DuplicateDetectionService()
        self.role_matcher = role_matcher or JobRoleMatchingService()

    def run_discovery(self, db: Session, *, country: str | None = None,
                      location: str | None = None) -> DiscoveryExecutionReport:
        requests = self._requests(db, country=country, location=location)
        sources = list(db.scalars(select(JobSource).where(JobSource.is_active.is_(True)).order_by(JobSource.id)).all())
        runs = [self._run_source(db, source, requests) for source in sources]
        return DiscoveryExecutionReport(runs)

    def _run_source(self, db: Session, source: JobSource, requests: list[DiscoveryRequest]) -> JobCollectionRun:
        run = JobCollectionRunService.create(db, source.id)
        providers_attempted: list[str] = []
        providers_skipped: dict[str, str] = {}
        errors: list[str] = []
        warnings: list[str] = []
        if not requests:
            providers_skipped[source.source_type] = "No active role search profile requests were found."
            return JobCollectionRunService.update_status(
                db, run.id, "skipped", completed_at=datetime.now(timezone.utc),
                skip_reason=providers_skipped[source.source_type], providers_skipped=providers_skipped,
            )
        eligible: list[DiscoveryRequest] = []
        for request in requests:
            check = ProviderCapabilityService.check_location(source, request.location, request.country)
            if check.supported:
                eligible.append(request)
            else:
                warnings.append(f"{request.country}/{request.location or '*'}: {check.reason or 'unsupported'}")
        if not eligible:
            reason = "No requested countries or locations are supported by this provider."
            providers_skipped[source.source_type] = reason
            return JobCollectionRunService.update_status(
                db, run.id, "skipped", completed_at=datetime.now(timezone.utc),
                skip_reason=reason, providers_skipped=providers_skipped, warnings=warnings,
            )
        credentials, credential_reason = self._credentials(db, source)
        if credential_reason:
            providers_skipped[source.source_type] = credential_reason
            return JobCollectionRunService.update_status(
                db, run.id, "skipped", completed_at=datetime.now(timezone.utc),
                skip_reason=credential_reason, providers_skipped=providers_skipped, warnings=warnings,
            )
        connector = self.registry.get(source.source_type)
        if connector is None:
            reason = "No connector is registered for this provider."
            providers_skipped[source.source_type] = reason
            return JobCollectionRunService.update_status(
                db, run.id, "skipped", completed_at=datetime.now(timezone.utc),
                skip_reason=reason, providers_skipped=providers_skipped, warnings=warnings,
            )

        providers_attempted.append(source.source_type)
        retrieved = normalized = listings_created = listings_updated = canonical_created = duplicates = matches = matches_updated = 0
        for request in eligible:
            try:
                response = connector.collect(source, country=request.country, location=request.location, credentials=credentials)
                payloads = list(self._payloads(response))
                retrieved += len(payloads)
                for payload in payloads:
                    try:
                        posting = payload if isinstance(payload, NormalizedJobPosting) else NormalizedJobPosting.model_validate(payload)
                        normalized += 1
                        result = JobImportService.import_posting(db, source.id, posting)
                        listings_created += int(result.listing_created)
                        listings_updated += int(not result.listing_created)
                        canonical_created += int(result.canonical_created)
                        reviews = self.duplicate_detector.detect_and_review(db, result.canonical_job.id)
                        duplicates += len(reviews)
                        existing_match_ids = set(db.scalars(select(JobRoleMatch.id).where(JobRoleMatch.canonical_job_id == result.canonical_job.id)).all())
                        match_results = self.role_matcher.match_job_against_all_roles(db, result.canonical_job.id)
                        matches += sum(1 for item in match_results if item.id not in existing_match_ids)
                        matches_updated += sum(1 for item in match_results if item.id in existing_match_ids)
                    except Exception as exc:
                        warnings.append(f"Invalid or unpersisted provider record ({type(exc).__name__}).")
            except Exception as exc:
                errors.append(f"Provider request failed ({type(exc).__name__}).")
                logger.warning("job_provider_collection_failed", extra={"provider": source.source_type, "error_type": type(exc).__name__})
        status = "failed" if errors and not normalized else "partial" if errors or warnings else "completed"
        return JobCollectionRunService.update_status(
            db, run.id, status, completed_at=datetime.now(timezone.utc),
            listings_found=retrieved, listings_created=listings_created, listings_updated=listings_updated,
            errors_count=len(errors), error_summary="; ".join(errors) if errors else None,
            providers_attempted=providers_attempted, providers_skipped=providers_skipped,
            jobs_retrieved=retrieved, jobs_normalized=normalized, canonical_jobs_created=canonical_created,
            duplicate_candidates=duplicates, role_matches_created=matches,
            role_matches_updated=matches_updated,
            errors=errors, warnings=warnings,
        )

    @staticmethod
    def _payloads(response: Any) -> Iterable[Any]:
        if isinstance(response, dict):
            for key in ("jobs", "listings", "results"):
                if isinstance(response.get(key), list):
                    return response[key]
            return [response]
        if isinstance(response, NormalizedJobPosting):
            return [response]
        if isinstance(response, (list, tuple)):
            return response
        return [response]

    @staticmethod
    def _credentials(db: Session, source: JobSource) -> tuple[dict[str, str], str | None]:
        authentication = source.authentication or {}
        names = authentication.get("credential_names", authentication.get("credentials", []))
        names = [names] if isinstance(names, str) else list(names)
        if not authentication.get("required", bool(names)):
            return {}, None
        credentials: dict[str, str] = {}
        for name in names:
            credential = db.scalar(select(ProviderCredential).where(
                ProviderCredential.provider_key == source.source_type,
                ProviderCredential.name == name,
            ))
            if credential is None:
                return {}, f"Required credential '{name}' is not configured."
            available, reason = CredentialService.availability(credential)
            if not available:
                return {}, reason
            value = CredentialService.resolve(credential)
            if value is None:
                return {}, f"Required credential '{name}' is unavailable."
            credentials[name] = value
        return credentials, None

    @staticmethod
    def _requests(db: Session, *, country: str | None, location: str | None) -> list[DiscoveryRequest]:
        if country:
            return [DiscoveryRequest(country=country, location=location)]
        roles = db.scalars(select(JobRole).options(
            selectinload(JobRole.search_profile).selectinload(RoleSearchProfile.search_terms)
        ).where(JobRole.is_active.is_(True))).all()
        requests: list[DiscoveryRequest] = []
        for role in roles:
            profile = role.search_profile
            if profile is None or not profile.is_enabled:
                continue
            countries = profile.preferred_countries or [""]
            locations = profile.preferred_locations or [profile.location]
            for requested_country in countries:
                for requested_location in locations:
                    request = DiscoveryRequest(str(requested_country), requested_location)
                    if request not in requests:
                        requests.append(request)
        return requests
