from typing import Any, Protocol

from career_intelligence.integrations.job_discovery.schemas import (
    NormalizedJobPosting,
    ParsedProviderResponse,
    RawProviderResponse,
)


class ProviderResponseParser(Protocol):
    """Provider-specific parsing boundary."""

    def parse(self, response: RawProviderResponse) -> ParsedProviderResponse: ...


def normalize_jobs(response: RawProviderResponse, records: list[dict[str, Any]]) -> ParsedProviderResponse:
    """Build normalized records while retaining the original response."""
    return ParsedProviderResponse(
        raw_response=response,
        jobs=[NormalizedJobPosting(**record) for record in records],
    )
