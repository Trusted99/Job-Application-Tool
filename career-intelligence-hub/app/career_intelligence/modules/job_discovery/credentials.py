import os
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from career_intelligence.domain.models import ProviderCredential


class CredentialService:
    """Manage references to credentials held in the process environment."""

    @staticmethod
    def create(db: Session, provider_key: str, name: str, credential_type: str,
               environment_variable: str, *, authentication: dict[str, Any] | None = None,
               is_enabled: bool = True) -> ProviderCredential:
        values = (provider_key.strip(), name.strip(), credential_type.strip(), environment_variable.strip())
        if any(not value for value in values):
            raise ValueError("Provider, credential name, type, and environment variable are required.")
        if any(character in values[3] for character in "= \t\r\n"):
            raise ValueError("Environment variable reference is invalid.")
        item = ProviderCredential(provider_key=values[0], name=values[1], credential_type=values[2],
                                  environment_variable=values[3], authentication=authentication or {},
                                  is_enabled=is_enabled)
        db.add(item)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ValueError("A credential with this provider and name already exists.") from exc
        db.refresh(item)
        return item

    @staticmethod
    def get(db: Session, credential_id: int) -> ProviderCredential | None:
        return db.get(ProviderCredential, credential_id)

    @staticmethod
    def list(db: Session, provider_key: str | None = None) -> list[ProviderCredential]:
        statement = select(ProviderCredential).order_by(ProviderCredential.provider_key, ProviderCredential.name)
        if provider_key is not None:
            statement = statement.where(ProviderCredential.provider_key == provider_key)
        return list(db.scalars(statement).all())

    @staticmethod
    def update(db: Session, credential_id: int, *, environment_variable: str | None = None,
               authentication: dict[str, Any] | None = None,
               is_enabled: bool | None = None,
               credential_type: str | None = None) -> ProviderCredential:
        item = db.get(ProviderCredential, credential_id)
        if item is None:
            raise ValueError("Credential not found.")
        if environment_variable is not None:
            value = environment_variable.strip()
            if not value or any(character in value for character in "= \t\r\n"):
                raise ValueError("Environment variable reference is invalid.")
            item.environment_variable = value
        if authentication is not None:
            item.authentication = authentication
        if credential_type is not None:
            value = credential_type.strip()
            if not value:
                raise ValueError("Credential type cannot be empty.")
            item.credential_type = value
        if is_enabled is not None:
            item.is_enabled = is_enabled
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def disable(db: Session, credential_id: int) -> ProviderCredential:
        return CredentialService.update(db, credential_id, is_enabled=False)

    @staticmethod
    def availability(credential: ProviderCredential) -> tuple[bool, str]:
        if not credential.is_enabled:
            return False, "Credential is disabled."
        if not os.getenv(credential.environment_variable):
            return False, f"Credential environment variable {credential.environment_variable} is not set."
        return True, "available"

    @staticmethod
    def is_available(credential: ProviderCredential) -> bool:
        return CredentialService.availability(credential)[0]

    @staticmethod
    def check_availability(db: Session, credential_id: int) -> tuple[bool, str]:
        credential = db.get(ProviderCredential, credential_id)
        if credential is None:
            return False, "Credential not found."
        return CredentialService.availability(credential)

    update_credential = update
    disable_credential = disable

    @staticmethod
    def resolve(credential: ProviderCredential) -> str | None:
        """Resolve a value for connector use without persisting or logging it."""
        available, _ = CredentialService.availability(credential)
        return os.getenv(credential.environment_variable) if available else None
