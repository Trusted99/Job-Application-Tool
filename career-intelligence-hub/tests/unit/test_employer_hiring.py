from datetime import datetime, timedelta, timezone

from career_intelligence.domain.models import JobRole, JobRoleMatch
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.employer_hiring import EmployerHiringService
from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod, JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobSourceService


def import_job(db, source, external_id, title, *, employer="Acme", country="GH", location="Accra"):
    return JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(
            external_id=external_id, title=title, employer=employer,
            country=country, location=location,
            raw_payload={"title": title},
        ),
    ).canonical_job


def test_employer_activity_counts_status_roles_and_geography(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = import_job(db, source, "one", "Data Analyst")
    second = import_job(db, source, "two", "Data Analyst", location="Kumasi")
    second.is_active = False
    db.commit()

    report = EmployerHiringService.activity(db, first.employer_id)
    assert report["total_known_jobs"] == 2
    assert report["active_jobs"] == 1
    assert report["inactive_jobs"] == 1
    assert report["unknown_status_jobs"] == 0
    assert report["distinct_roles"] == 0
    assert {item["value"] for item in report["locations"]} == {"Accra", "Kumasi"}


def test_employer_skill_technology_demand_preserves_evidence_traceability(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = import_job(db, source, "one", "Data Analyst")
    listing_id = job.source_listings[0].id
    JobAttributeService.attach_skill(db, job.id, "SQL", evidence_text="Required SQL", source_listing_id=listing_id)
    JobAttributeService.attach_technology(db, job.id, "PostgreSQL", evidence_text="PostgreSQL experience", source_listing_id=listing_id)

    skills = EmployerHiringService.skill_demand(db, job.employer_id)
    technologies = EmployerHiringService.technology_demand(db, job.employer_id)
    assert skills[0]["name"] == "SQL"
    assert skills[0]["job_ids"] == [job.id]
    assert len(skills[0]["evidence_ids"]) == 1
    assert technologies[0]["name"] == "PostgreSQL"
    assert technologies[0]["job_ids"] == [job.id]


def test_repeated_roles_and_role_specific_skills_are_reported(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = import_job(db, source, "one", "Data Analyst")
    second = import_job(db, source, "two", "Data Analyst")
    role_id = db.info["role_id"]
    db.add_all([
        JobRoleMatch(canonical_job_id=first.id, job_role_id=role_id, score=.9, classification="strong_match", matching_signals={}, matched_terms={}, exclusion_reasons=[], explanation="title"),
        JobRoleMatch(canonical_job_id=second.id, job_role_id=role_id, score=.9, classification="strong_match", matching_signals={}, matched_terms={}, exclusion_reasons=[], explanation="title"),
    ])
    db.commit()
    JobAttributeService.attach_skill(db, first.id, "SQL")
    JobAttributeService.attach_skill(db, second.id, "SQL")
    repeated = EmployerHiringService.repeated_roles(db, first.employer_id)
    assert repeated[0]["job_count"] == 2
    assert repeated[0]["job_ids"] == [first.id, second.id]
    role_skills = EmployerHiringService.role_skill_demand(db, first.employer_id)
    assert role_skills[0]["skill_name"] == "SQL"
    assert role_skills[0]["job_count"] == 2


def test_period_and_missing_dates_are_not_overstated(db):
    source = JobSourceService.create(db, "Provider", "provider")
    recent = import_job(db, source, "recent", "Analyst")
    old = import_job(db, source, "old", "Analyst")
    recent.date_posted = datetime.now(timezone.utc) - timedelta(days=2)
    old.date_posted = datetime.now(timezone.utc) - timedelta(days=90)
    db.commit()
    result = EmployerHiringService.activity(db, recent.employer_id, period=DemandPeriod.days(30))
    assert result["total_known_jobs"] == 1
    assert result["job_ids"] == [recent.id]
    # A posting without a date is not silently counted as recent.
    old.date_posted = None
    db.commit()
    result = EmployerHiringService.activity(db, recent.employer_id, period=DemandPeriod.days(30))
    assert result["total_known_jobs"] == 1


def test_structured_report_separates_observations_from_interpretation(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = import_job(db, source, "one", "Analyst")
    report = EmployerHiringService.report(db, job.employer_id)
    assert report["observed"]["activity"]["job_ids"] == [job.id]
    assert "basis" in report["interpretation"]


def test_shared_skills_combinations_and_period_change_are_observed(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = import_job(db, source, "one", "Analyst")
    second = import_job(db, source, "two", "Engineer")
    role_a = db.info["role_id"]
    role_b = JobRole(career_track_id=db.get(JobRole, role_a).career_track_id, title="Data Engineer")
    db.add(role_b)
    db.flush()
    db.add_all([
        JobRoleMatch(canonical_job_id=first.id, job_role_id=role_a, score=.9, classification="strong_match", matching_signals={}, matched_terms={}, exclusion_reasons=[], explanation="title"),
        JobRoleMatch(canonical_job_id=second.id, job_role_id=role_b.id, score=.9, classification="strong_match", matching_signals={}, matched_terms={}, exclusion_reasons=[], explanation="title"),
    ])
    db.commit()
    for job in (first, second):
        JobAttributeService.attach_skill(db, job.id, "SQL")
        JobAttributeService.attach_skill(db, job.id, "Python")
    shared = EmployerHiringService.shared_skills(db, first.employer_id)
    assert {item["skill_name"] for item in shared} == {"SQL", "Python"}
    assert EmployerHiringService.skill_combinations(db, first.employer_id)[0]["job_count"] == 2
    current = DemandPeriod(datetime.now(timezone.utc) - timedelta(days=30))
    previous = DemandPeriod(datetime.now(timezone.utc) - timedelta(days=90), datetime.now(timezone.utc) - timedelta(days=30))
    first.date_posted = datetime.now(timezone.utc) - timedelta(days=5)
    second.date_posted = datetime.now(timezone.utc) - timedelta(days=60)
    db.commit()
    assert EmployerHiringService.compare_periods(db, first.employer_id, current, previous)["change"] == 0
