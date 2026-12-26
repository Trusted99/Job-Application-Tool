from career_intelligence.domain.models import (
    CanonicalJob,
    Employer,
    EmployerIdentityReview,
    EmployerObservation,
)
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.employers import EmployerResolutionService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobSourceService


def test_create_employer_and_match_by_normalized_name(db):
    first = EmployerResolutionService.resolve_or_register(db, "Acme, Inc.")
    second = EmployerResolutionService.resolve_or_register(db, " acme inc ")
    assert first.created
    assert second.employer.id == first.employer.id
    assert db.query(Employer).count() == 1


def test_verified_domain_resolves_employer(db):
    created = EmployerResolutionService.resolve_or_register(
        db, "Acme Holdings", website="https://www.acme.example/about", domain_verified=True
    )
    resolved = EmployerResolutionService.resolve_or_register(
        db, "Different Display Name", website="http://acme.example/jobs", domain_verified=False
    )
    assert resolved.employer.id == created.employer.id


def test_similar_names_remain_separate(db):
    first = EmployerResolutionService.resolve_or_register(db, "Acme Health")
    second = EmployerResolutionService.resolve_or_register(db, "Acme Healthcare")
    assert first.employer.id != second.employer.id
    assert db.query(Employer).count() == 2


def test_missing_employer_information_is_supported_in_job_persistence(db):
    source = JobSourceService.create(db, "Provider", "provider")
    posting = NormalizedJobPosting(external_id="one", title="Analyst", raw_payload={"id": "one"})
    result = JobImportService.import_posting(db, source.id, posting)
    assert result.canonical_job.employer_id is None
    assert db.query(Employer).count() == 0


def test_multiple_jobs_resolve_to_one_employer(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(external_id="one", title="Analyst", employer="Acme Inc", raw_payload={})
    )
    second = JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(external_id="two", title="Engineer", employer="Acme Inc", raw_payload={})
    )
    assert first.canonical_job.employer_id == second.canonical_job.employer_id
    assert db.query(Employer).count() == 1
    assert db.query(CanonicalJob).filter(CanonicalJob.employer_id == first.canonical_job.employer_id).count() == 2


def test_ambiguous_identity_is_flagged_without_automatic_merge(db):
    EmployerResolutionService.resolve_or_register(db, "Acme", website="acme-one.example", domain_verified=True)
    EmployerResolutionService.resolve_or_register(db, "Acme Group", website="acme-two.example", domain_verified=True)
    result = EmployerResolutionService.resolve_or_register(db, "Acme", website="acme-two.example")
    assert result.ambiguous
    assert result.employer is None
    assert db.query(EmployerIdentityReview).count() == 1


def test_update_fills_missing_information_without_overwriting_verified_domain(db):
    created = EmployerResolutionService.resolve_or_register(
        db, "Acme", website="https://acme.example", domain_verified=True
    )
    updated = EmployerResolutionService.resolve_or_register(
        db, "Acme", website="https://other.example", industry="Technology"
    )
    assert updated.employer.id == created.employer.id
    assert updated.employer.website_domain == "acme.example"
    assert updated.employer.industry == "Technology"


def test_persistence_links_employer_and_records_observation(db):
    source = JobSourceService.create(db, "Provider", "provider")
    result = JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(
            external_id="one", title="Analyst", employer="Acme", raw_payload={"id": "one"}
        )
    )
    assert result.canonical_job.employer_id is not None
    observation = db.query(EmployerObservation).one()
    assert observation.employer_id == result.canonical_job.employer_id
    assert observation.source_listing_id == result.source_listing.id
