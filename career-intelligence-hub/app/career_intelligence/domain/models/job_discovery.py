from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from career_intelligence.core.base import Base
from career_intelligence.domain.models.mixins import TimestampMixin


class JobSource(Base, TimestampMixin):
    """An external source from which job listings can be collected."""

    __tablename__ = "job_sources"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    supported_countries: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supported_locations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    authentication: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    pagination_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    available_job_fields: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    rate_limits: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    api_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    country_restrictions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    source_listings: Mapped[list["SourceListing"]] = relationship(
        back_populates="job_source", passive_deletes=True
    )
    collection_runs: Mapped[list["JobCollectionRun"]] = relationship(
        back_populates="job_source", passive_deletes=True
    )


class CanonicalJob(Base, TimestampMixin):
    """One employment opportunity independent of its advertising sources."""

    __tablename__ = "canonical_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    company_website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    employment_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    seniority: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    date_posted: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    source_listings: Mapped[list["SourceListing"]] = relationship(
        back_populates="canonical_job", passive_deletes=True
    )


class SourceListing(Base, TimestampMixin):
    """A source's original representation of a vacancy."""

    __tablename__ = "source_listings"
    __table_args__ = (
        UniqueConstraint("job_source_id", "external_id", name="uq_source_listings_source_external_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_source_id: Mapped[int] = mapped_column(
        ForeignKey("job_sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    date_discovered: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    date_last_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    canonical_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("canonical_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )

    job_source: Mapped["JobSource"] = relationship(back_populates="source_listings")
    canonical_job: Mapped["CanonicalJob | None"] = relationship(back_populates="source_listings")


class JobCollectionRun(Base, TimestampMixin):
    """One execution of a collection process for a job source."""

    __tablename__ = "job_collection_runs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_source_id: Mapped[int] = mapped_column(
        ForeignKey("job_sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="running", nullable=False, index=True)
    listings_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    listings_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    listings_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    skip_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    job_source: Mapped["JobSource"] = relationship(back_populates="collection_runs")


class ProviderCredential(Base, TimestampMixin):
    """A reference to a provider credential stored outside the database.

    Only the environment-variable name and provider authentication metadata are
    stored. The value is resolved at runtime and is never persisted here.
    """

    __tablename__ = "provider_credentials"
    __table_args__ = (
        UniqueConstraint("provider_key", "name", name="uq_provider_credentials_provider_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    provider_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    credential_type: Mapped[str] = mapped_column(String(50), nullable=False)
    environment_variable: Mapped[str] = mapped_column(String(255), nullable=False)
    authentication: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Common vocabulary aliases retained without storing duplicate values.
    provider = synonym("provider_key")
    env_var_name = synonym("environment_variable")


# A concise alias for callers that do not need the provider-specific prefix.
Credential = ProviderCredential
JobProviderCredential = ProviderCredential
