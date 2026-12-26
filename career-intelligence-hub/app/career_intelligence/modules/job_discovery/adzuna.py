from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import JobSource, ProviderCredential
from career_intelligence.modules.job_discovery.credentials import CredentialService
from career_intelligence.modules.job_discovery.service import JobSourceService


ADZUNA_PROVIDER_KEY = "adzuna"
ADZUNA_APP_ID_ENV = "ADZUNA_APP_ID"
ADZUNA_APP_KEY_ENV = "ADZUNA_APP_KEY"


@dataclass(frozen=True)
class AdzunaCredentialStatus:
    """Safe credential status that contains no credential values."""

    available: bool
    missing: tuple[str, ...] = ()
    disabled: tuple[str, ...] = ()


def register_adzuna(db: Session, *, supported_countries: list[str] | None = None) -> JobSource:
    """Register Adzuna metadata and environment-backed credential references.

    This function is idempotent. It does not read, persist, print, or log either
    credential value, and it performs no network requests.
    """
    source = db.scalar(select(JobSource).where(JobSource.source_type == ADZUNA_PROVIDER_KEY))
    if source is None:
        source = JobSourceService.create(
            db,
            "Adzuna",
            ADZUNA_PROVIDER_KEY,
            base_url="https://api.adzuna.com/v1/api",
            supported_countries=supported_countries or [],
            authentication={"required": True, "credential_names": ["app_id", "app_key"]},
            pagination_supported=True,
            available_job_fields=["id", "title", "company", "location", "description", "redirect_url", "created"],
        )
    elif supported_countries is not None:
        JobSourceService.update_capabilities(db, source.id, supported_countries=supported_countries)

    _ensure_credential(db, "app_id", "api_id", ADZUNA_APP_ID_ENV)
    _ensure_credential(db, "app_key", "api_key", ADZUNA_APP_KEY_ENV)
    return source


def check_adzuna_credentials(db: Session) -> AdzunaCredentialStatus:
    """Check both Adzuna environment references without revealing their values."""
    missing: list[str] = []
    disabled: list[str] = []
    for name in ("app_id", "app_key"):
        credential = db.scalar(select(ProviderCredential).where(
            ProviderCredential.provider_key == ADZUNA_PROVIDER_KEY,
            ProviderCredential.name == name,
        ))
        if credential is None:
            missing.append(name)
            continue
        available, reason = CredentialService.availability(credential)
        if not available:
            if not credential.is_enabled:
                disabled.append(name)
            else:
                missing.append(name)
    return AdzunaCredentialStatus(
        available=not missing and not disabled,
        missing=tuple(missing),
        disabled=tuple(disabled),
    )


def _ensure_credential(db: Session, name: str, credential_type: str, environment_variable: str) -> ProviderCredential:
    credential = db.scalar(select(ProviderCredential).where(
        ProviderCredential.provider_key == ADZUNA_PROVIDER_KEY,
        ProviderCredential.name == name,
    ))
    if credential is None:
        return CredentialService.create(
            db,
            ADZUNA_PROVIDER_KEY,
            name,
            credential_type,
            environment_variable,
            authentication={"scheme": "query_parameter"},
        )
    if credential.environment_variable != environment_variable or credential.credential_type != credential_type:
        return CredentialService.update(
            db,
            credential.id,
            environment_variable=environment_variable,
            authentication={"scheme": "query_parameter"},
            credential_type=credential_type,
        )
    return credential
