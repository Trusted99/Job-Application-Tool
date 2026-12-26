from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class NormalizedJobPosting(BaseModel):
    """Provider-neutral representation of a job returned by an API."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    external_id: str | None = None
    title: str = Field(validation_alias=AliasChoices("title", "job_title"))
    company_name: str | None = Field(
        default=None, validation_alias=AliasChoices("company_name", "employer")
    )
    company_website: str | None = Field(
        default=None, validation_alias=AliasChoices("company_website", "employer_website")
    )
    location: str | None = None
    country: str | None = None
    employment_type: str | None = None
    seniority: str | None = None
    description: str | None = None
    application_url: str | None = None
    date_posted: datetime | None = Field(
        default=None, validation_alias=AliasChoices("date_posted", "posting_date")
    )
    date_expires: datetime | None = Field(
        default=None, validation_alias=AliasChoices("date_expires", "expiry_date")
    )
    raw_source_payload: dict[str, Any] = Field(
        default_factory=dict, validation_alias=AliasChoices("raw_source_payload", "raw_payload")
    )
    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    salary_original: str | None = None

    @property
    def employer(self) -> str | None:
        return self.company_name

    @property
    def employer_website(self) -> str | None:
        return self.company_website

    @property
    def job_title(self) -> str:
        return self.title

    @property
    def posting_date(self) -> datetime | None:
        return self.date_posted

    @property
    def expiry_date(self) -> datetime | None:
        return self.date_expires

    @property
    def raw_payload(self) -> dict[str, Any]:
        return self.raw_source_payload


class RawProviderResponse(BaseModel):
    """Transport-level response retained before provider-specific parsing."""

    model_config = ConfigDict(extra="forbid")

    status_code: int
    payload: Any
    headers: dict[str, str] = Field(default_factory=dict)
    provider: str | None = None


class ParsedProviderResponse(BaseModel):
    """Boundary object between a provider parser and persistence."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    raw_response: RawProviderResponse
    jobs: list[NormalizedJobPosting] = Field(default_factory=list)
    next_page: Any = None
