from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from career_intelligence.domain.models import CanonicalJob, JobSource, SourceListing
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobSourceService


def make_source(db, name="Provider"):
    return JobSourceService.create(db, name, name.casefold())


def make_posting(**overrides):
    values = {
        "external_id": "external-1",
        "title": "Data Analyst",
        "company_name": "Acme",
        "location": "Accra",
        "country": "GH",
        "description": "Analyze data",
        "application_url": "https://jobs.example/apply/1",
        "raw_payload": {"id": "external-1", "provider_field": "kept"},
    }
    values.update(overrides)
    return NormalizedJobPosting(**values)


def test_first_import_creates_canonical_and_source_listing(db):
    source = make_source(db)
    result = JobImportService.import_posting(db, source.id, make_posting())
    assert result.listing_created
    assert result.canonical_created
    assert result.source_listing.external_id == "external-1"
    assert result.source_listing.job_source_id == source.id
    assert result.canonical_job.title == "Data Analyst"
    assert result.canonical_job.company_name == "Acme"
    assert result.source_listing.canonical_job_id == result.canonical_job.id


def test_repeated_import_updates_same_source_listing(db):
    source = make_source(db)
    first = JobImportService.import_posting(db, source.id, make_posting())
    second = JobImportService.import_posting(
        db, source.id, make_posting(application_url="https://jobs.example/apply/updated", raw_payload={"id": "external-1", "version": 2})
    )
    assert not second.listing_created
    assert second.source_listing.id == first.source_listing.id
    assert second.source_listing.external_url.endswith("updated")
    assert second.source_listing.raw_payload == {"id": "external-1", "version": 2}
    assert db.scalar(select(SourceListing.id).where(SourceListing.job_source_id == source.id)) == first.source_listing.id


def test_updated_listing_refreshes_known_canonical_fields_without_erasing_optional_data(db):
    source = make_source(db)
    first = JobImportService.import_posting(db, source.id, make_posting(company_website="https://acme.example"))
    second = JobImportService.import_posting(db, source.id, make_posting(title="Senior Data Analyst", company_website=None, location=None))
    assert second.canonical_job.id == first.canonical_job.id
    assert second.canonical_job.title == "Senior Data Analyst"
    assert second.canonical_job.company_website == "https://acme.example"
    assert second.canonical_job.location == "Accra"


def test_multiple_sources_can_be_explicitly_linked_to_one_canonical_job(db):
    first_source = make_source(db, "Provider One")
    second_source = make_source(db, "Provider Two")
    first = JobImportService.import_posting(db, first_source.id, make_posting())
    second = JobImportService.import_posting(
        db, second_source.id, make_posting(external_id="other-id", application_url="https://other.example/job"),
        canonical_job_id=first.canonical_job.id,
    )
    assert second.canonical_job.id == first.canonical_job.id
    assert len(second.canonical_job.source_listings) == 2


def test_missing_optional_fields_are_persisted_as_nullable_values(db):
    source = make_source(db)
    posting = make_posting(company_name=None, location=None, country=None, description=None, application_url=None)
    result = JobImportService.import_posting(db, source.id, posting)
    assert result.canonical_job.company_name is None
    assert result.canonical_job.location is None
    assert result.source_listing.external_url is None


def test_invalid_job_data_is_rejected_before_persistence(db):
    source = make_source(db)
    with pytest.raises(ValidationError):
        make_posting(title=None)
    assert db.scalar(select(SourceListing.id).where(SourceListing.job_source_id == source.id)) is None


def test_batch_failure_rolls_back_all_imports(db):
    source = make_source(db)
    valid = make_posting()
    with pytest.raises(TypeError):
        JobImportService.import_postings(db, source.id, [valid, object()])  # type: ignore[list-item]
    assert db.scalar(select(SourceListing.id).where(SourceListing.job_source_id == source.id)) is None
    assert db.scalar(select(CanonicalJob.id).where(CanonicalJob.title == valid.title)) is None


def test_raw_payload_is_preserved_while_sensitive_fields_and_query_values_are_redacted(db):
    source = make_source(db)
    posting = make_posting(raw_payload={
        "id": "external-1",
        "description": "safe",
        "api_key": "secret-value",
        "request_url": "https://provider.example/jobs?api_key=secret-value&page=1",
    })
    result = JobImportService.import_posting(db, source.id, posting)
    assert result.source_listing.raw_payload["description"] == "safe"
    assert "api_key" not in result.source_listing.raw_payload
    assert "secret-value" not in str(result.source_listing.raw_payload)
    assert "page=1" in result.source_listing.raw_payload["request_url"]
