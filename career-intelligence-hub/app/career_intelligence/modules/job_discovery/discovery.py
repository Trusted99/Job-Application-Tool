from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import JobCollectionRun, JobSource, ProviderCredential, RoleSearchProfile
from career_intelligence.modules.job_discovery.capabilities import CapabilityCheck, ProviderCapabilityService
from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry, InvalidCredentialsError
from career_intelligence.modules.job_discovery.credentials import CredentialService
from career_intelligence.modules.job_discovery.service import JobCollectionRunService


@dataclass(frozen=True)
class DiscoveryOutcome:
    source_id: int
    run_id: int
    status: str
    listings_found: int = 0
    reason: str | None = None


class JobDiscoveryService:
    """Orchestrate capability checks and connector calls without provider logic."""

    def __init__(self, registry: ConnectorRegistry | None = None) -> None:
        self.registry = registry or ConnectorRegistry()

    @staticmethod
    def _required_credential_names(source: JobSource) -> list[str]:
        authentication = source.authentication or {}
        names = authentication.get("credential_names", authentication.get("credentials", []))
        if isinstance(names, str):
            return [names]
        return [str(value) for value in names]

    @staticmethod
    def _credential_values(db: Session, source: JobSource) -> tuple[dict[str, str], str | None]:
        authentication = source.authentication or {}
        names = JobDiscoveryService._required_credential_names(source)
        if not authentication.get("required", bool(names)):
            return {}, None
        values: dict[str, str] = {}
        for name in names:
            credential = db.scalar(select(ProviderCredential).where(
                func.lower(ProviderCredential.provider_key) == source.source_type.casefold(),
                func.lower(ProviderCredential.name) == name.casefold(),
            ))
            if credential is None:
                return {}, f"Required credential '{name}' is not configured."
            available, reason = CredentialService.availability(credential)
            if not available:
                return {}, reason
            value = CredentialService.resolve(credential)
            if value is None:
                return {}, f"Required credential '{name}' is unavailable."
            values[name] = value
        return values, None

    def collect_for_source(self, db: Session, source: JobSource, *, country: str,
                           location: str | None = None) -> DiscoveryOutcome:
        run = JobCollectionRunService.create(db, source.id)
        check = ProviderCapabilityService.check_location(source, location, country)
        if not check.supported:
            return self._skip(db, run, check.reason or "Provider does not support this search.")
        credentials, credential_reason = self._credential_values(db, source)
        if credential_reason:
            return self._skip(db, run, credential_reason)
        connector = self.registry.get(source.source_type)
        if connector is None:
            return self._skip(db, run, "No connector is registered for this provider.")
        try:
            result = connector.collect(source, country=country, location=location, credentials=credentials)
        except InvalidCredentialsError:
            return self._fail(db, run, "Provider rejected the configured credentials.")
        except Exception as exc:
            return self._fail(db, run, f"Provider collection failed: {type(exc).__name__}.")
        count = self._count_result(result)
        JobCollectionRunService.update_status(db, run.id, "completed", completed_at=datetime.now(timezone.utc),
                                              listings_found=count)
        return DiscoveryOutcome(source.id, run.id, "completed", listings_found=count)

    def collect(self, db: Session, *, country: str, location: str | None = None,
                sources: Iterable[JobSource] | None = None) -> list[DiscoveryOutcome]:
        selected = list(sources) if sources is not None else list(db.scalars(
            select(JobSource).where(JobSource.is_active.is_(True)).order_by(JobSource.id)
        ).all())
        return [self.collect_for_source(db, source, country=country, location=location) for source in selected]

    def collect_for_profile(self, db: Session, profile_id: int) -> list[DiscoveryOutcome]:
        profile = db.scalar(select(RoleSearchProfile).options(selectinload(RoleSearchProfile.job_role)).where(
            RoleSearchProfile.id == profile_id
        ))
        if profile is None:
            raise ValueError("Search profile not found.")
        countries = profile.preferred_countries or []
        country = str(countries[0]) if countries else ""
        locations = profile.preferred_locations or []
        location = str(locations[0]) if locations else profile.location
        return self.collect(db, country=country, location=location)

    @staticmethod
    def _count_result(result: Any) -> int:
        if isinstance(result, dict):
            return int(result.get("listings_found", result.get("count", 0)))
        if isinstance(result, int):
            return result
        try:
            return len(result)
        except TypeError:
            return 0

    @staticmethod
    def _skip(db: Session, run: JobCollectionRun, reason: str) -> DiscoveryOutcome:
        JobCollectionRunService.update_status(db, run.id, "skipped", completed_at=datetime.now(timezone.utc),
                                              error_summary=reason, skip_reason=reason)
        return DiscoveryOutcome(run.job_source_id, run.id, "skipped", reason=reason)

    @staticmethod
    def _fail(db: Session, run: JobCollectionRun, reason: str) -> DiscoveryOutcome:
        JobCollectionRunService.update_status(db, run.id, "failed", completed_at=datetime.now(timezone.utc),
                                              errors_count=1, error_summary=reason)
        return DiscoveryOutcome(run.job_source_id, run.id, "failed", reason=reason)


DiscoveryService = JobDiscoveryService
