from dataclasses import dataclass
from typing import Any

from career_intelligence.domain.models import JobSource


@dataclass(frozen=True)
class CapabilityCheck:
    supported: bool
    partial: bool = False
    reason: str | None = None
    restrictions: tuple[str, ...] = ()


class ProviderCapabilityService:
    """Evaluate a source's declarative country and API capabilities."""

    @staticmethod
    def check_country(source: JobSource, country: str) -> CapabilityCheck:
        requested = country.strip().casefold()
        if not requested:
            return CapabilityCheck(False, reason="A country is required for discovery.")
        if not source.api_available:
            return CapabilityCheck(False, reason="Provider API is currently unavailable.")
        restrictions: dict[str, Any] = source.country_restrictions or {}
        entry = next((value for key, value in restrictions.items() if key.casefold() == requested), None)
        if isinstance(entry, dict):
            if entry.get("supported") is False:
                return CapabilityCheck(False, reason=str(entry.get("reason") or "Provider does not support this country."))
            restriction_values = tuple(str(item) for item in entry.get("restrictions", []))
            partial = bool(entry.get("partial", False) or entry.get("locations"))
        else:
            restriction_values = ()
            partial = False
        countries = {str(value).casefold() for value in (source.supported_countries or [])}
        if requested not in countries:
            return CapabilityCheck(False, reason="Provider does not support the requested country.")
        return CapabilityCheck(True, partial=partial, restrictions=restriction_values)

    @staticmethod
    def check_location(source: JobSource, location: str | None, country: str) -> CapabilityCheck:
        country_check = ProviderCapabilityService.check_country(source, country)
        if not country_check.supported or not location:
            return country_check
        requested = location.strip().casefold()
        restrictions = source.country_restrictions or {}
        entry = next((value for key, value in restrictions.items() if key.casefold() == country.strip().casefold()), None)
        allowed = entry.get("locations") if isinstance(entry, dict) else None
        if allowed and requested not in {str(value).casefold() for value in allowed}:
            return CapabilityCheck(False, reason="Provider does not support the requested location in this country.")
        locations = {str(value).casefold() for value in (source.supported_locations or [])}
        if locations and requested not in locations:
            return CapabilityCheck(False, reason="Provider does not support the requested location.")
        return country_check
