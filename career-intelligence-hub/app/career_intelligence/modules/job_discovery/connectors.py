from collections.abc import Callable
from typing import Any, Protocol

from career_intelligence.domain.models import JobSource


class InvalidCredentialsError(Exception):
    """Raised by a connector when a configured credential is rejected."""


class JobSourceConnector(Protocol):
    def collect(self, source: JobSource, *, country: str, location: str | None,
                credentials: dict[str, str]) -> Any: ...


class ConnectorRegistry:
    """Runtime registry. Provider modules register connectors at startup."""

    def __init__(self) -> None:
        self._connectors: dict[str, JobSourceConnector] = {}

    def register(self, source_type: str, connector: JobSourceConnector) -> None:
        key = source_type.strip().casefold()
        if not key:
            raise ValueError("Connector source type cannot be empty.")
        self._connectors[key] = connector

    def get(self, source_type: str) -> JobSourceConnector | None:
        return self._connectors.get(source_type.casefold())


ConnectorFactory = Callable[[], JobSourceConnector]
