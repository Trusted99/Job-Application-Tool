from datetime import datetime, timedelta, timezone

from career_intelligence.domain.models import Problem, ProblemEvidence
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService, DemandPeriod
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import (
    ProblemDemandService, ProblemReportService, ProblemService, normalize_problem_title,
)
from career_intelligence.modules.job_discovery.service import JobSourceService


def import_job(db, source, external_id, *, employer, location="Accra"):
    return JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(external_id=external_id, title="Analyst",
                                            employer=employer, country="GH", location=location,
                                            raw_payload={"description": "evidence"}),
    ).canonical_job


def test_problem_creation_normalizes_exact_identity_without_merging_similar_titles(db):
    assert normalize_problem_title("  Slow  reporting / process ") == "slow reporting process"
    first = ProblemService.create_or_get(db, "Slow Reporting Process", problem_category="operations")
    same = ProblemService.create_or_get(db, " slow reporting process ", problem_category="operations")
    distinct = ProblemService.create_or_get(db, "Slow Reporting Pipeline", problem_category="operations")
    assert first.id == same.id
    assert distinct.id != first.id
    assert db.query(Problem).count() == 2


def test_evidence_preserves_job_source_and_attribute_links(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = import_job(db, source, "one", employer="Acme")
    listing = job.source_listings[0]
    skill = JobAttributeService.attach_skill(db, job.id, "SQL")
    problem = ProblemService.create_or_get(db, "Manual reporting burden", evidence_strength="strong")
    evidence = ProblemService.add_evidence(
        db, problem.id, canonical_job_id=job.id, source_listing_id=listing.id,
        employer_id=job.employer_id, skill_id=skill.skill_id,
        evidence_text="Automate manual reporting", source_payload={"text": "..."},
    )
    assert evidence.id is not None
    assert evidence.evidence_text == "Automate manual reporting"
    assert evidence.source_listing_id == listing.id
    assert evidence.skill_id == skill.skill_id


def test_problem_frequency_and_recurring_employers_are_traceable(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = import_job(db, source, "one", employer="Acme")
    second = import_job(db, source, "two", employer="Beta")
    problem = ProblemService.create_or_get(db, "Manual reporting burden")
    for job in (first, second):
        ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                    source_listing_id=job.source_listings[0].id,
                                    employer_id=job.employer_id, evidence_text="manual reporting")
    frequency = ProblemDemandService.frequency(db)[0]
    assert frequency["job_count"] == 2
    assert set(frequency["job_ids"]) == {first.id, second.id}
    assert frequency["employer_count"] == 2
    assert len(ProblemDemandService.recurring_across_employers(db)) == 1


def test_role_location_attributes_and_missing_evidence(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = import_job(db, source, "one", employer="Acme", location="Accra")
    problem = ProblemService.create_or_get(db, "Data quality issue")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                employer_id=job.employer_id, job_role_id=db.info["role_id"])
    assert ProblemDemandService.by_role(db, db.info["role_id"])[0]["job_ids"] == [job.id]
    assert ProblemDemandService.by_location(db, "accra")[0]["job_ids"] == [job.id]
    report = ProblemReportService.report(db, problem.id)
    assert report["observed"]["evidence"][0]["text"] is None
    assert "does not prove" in report["interpretation"]["note"]


def test_problem_trend_uses_observation_dates_and_distinguishes_direction(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = import_job(db, source, "one", employer="Acme")
    problem = ProblemService.create_or_get(db, "Legacy system burden")
    now = datetime.now(timezone.utc)
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                observed_at=now - timedelta(days=5), evidence_text="recent")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                observed_at=now - timedelta(days=60), evidence_text="old")
    current = DemandPeriod(now - timedelta(days=30), now)
    previous = DemandPeriod(now - timedelta(days=90), now - timedelta(days=31))
    trend = ProblemDemandService.trend(db, problem.id, current, previous)
    assert trend["current_job_count"] == 1
    assert trend["previous_job_count"] == 1
    assert trend["direction"] == "unchanged"


def test_interpreted_evidence_is_labeled_and_invalid_kind_rejected(db):
    problem = ProblemService.create_or_get(db, "Possible process bottleneck")
    evidence = ProblemService.add_evidence(db, problem.id, evidence_kind="interpreted",
                                           evidence_text="Possible bottleneck")
    assert evidence.evidence_kind == "interpreted"
    try:
        ProblemService.add_evidence(db, problem.id, evidence_kind="guess")
    except ValueError as error:
        assert "evidence_kind" in str(error)
    else:
        raise AssertionError("Invalid evidence kind should be rejected")
