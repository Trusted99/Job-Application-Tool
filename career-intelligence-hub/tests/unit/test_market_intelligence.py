from decimal import Decimal

from career_intelligence.domain.models import CanonicalJob, JobAttributeEvidence, JobRoleMatch, RoleSearchProfile
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import (
    DemandPeriod, JobAttributeService, JobDemandService, MarketIntelligenceReportService,
)
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobSourceService


def imported_job(db, external_id, title, *, country="GH", location="Accra", employer="Acme", salary=None):
    source = JobSourceService.create(db, f"Provider {external_id}", f"provider-{external_id}")
    values = dict(external_id=external_id, title=title, country=country, location=location, employer=employer, raw_payload={"text": title})
    if salary:
        values.update(salary)
    return JobImportService.import_posting(db, source.id, NormalizedJobPosting(**values)).canonical_job


def test_skills_and_technologies_are_normalized_and_unique(db):
    job = imported_job(db, "one", "Analyst")
    first = JobAttributeService.attach_skill(db, job.id, " SQL ", category="language")
    second = JobAttributeService.attach_skill(db, job.id, "sql", category="language")
    technology = JobAttributeService.attach_technology(db, job.id, "Power BI")
    assert first.skill_id == second.skill_id
    assert technology.technology.normalized_name == "power bi"


def test_evidence_preserves_text_payload_and_source_link(db):
    job = imported_job(db, "one", "Analyst")
    source_listing = job.source_listings[0]
    JobAttributeService.attach_skill(db, job.id, "SQL", evidence_text="Required: SQL", original_payload={"description": "Required: SQL"}, source_listing_id=source_listing.id)
    evidence = db.query(JobAttributeEvidence).one()
    assert evidence.evidence_text == "Required: SQL"
    assert evidence.original_payload["description"] == "Required: SQL"
    assert evidence.source_listing_id == source_listing.id


def test_demand_counts_distinct_jobs_and_supports_filters(db):
    first = imported_job(db, "one", "Analyst")
    second = imported_job(db, "two", "Engineer")
    JobAttributeService.attach_skill(db, first.id, "Python")
    JobAttributeService.attach_skill(db, second.id, "Python")
    JobAttributeService.attach_skill(db, first.id, "SQL")
    demand = JobDemandService.skill_demand(db, country="GH")
    assert demand[0]["name"] == "Python"
    assert demand[0]["demand_count"] == 2
    assert JobDemandService.skill_demand(db, country="NG") == []


def test_role_and_technology_reports_are_available(db):
    job = imported_job(db, "one", "Analyst")
    JobAttributeService.attach_technology(db, job.id, "PostgreSQL")
    role_id = db.info["role_id"]
    profile = RoleSearchProfile(job_role_id=role_id)
    db.add(profile)
    db.commit()
    db.add(JobRoleMatch(canonical_job_id=job.id, job_role_id=role_id, score=0.8, classification="strong_match", matching_signals={}, matched_terms={}, exclusion_reasons=[], explanation="match"))
    db.commit()
    assert MarketIntelligenceReportService.most_demanded_technologies(db)[0]["name"] == "PostgreSQL"
    assert MarketIntelligenceReportService.most_demanded_roles(db)[0]["id"] == role_id


def test_salary_values_preserve_currency_period_and_original_text(db):
    job = imported_job(db, "one", "Analyst", salary={"salary_min": Decimal("1000.00"), "salary_max": Decimal("1500.00"), "salary_currency": "GHS", "salary_period": "month", "salary_original": "GHS 1,000-1,500 monthly"})
    assert job.salary_min == Decimal("1000.00")
    assert job.salary_currency == "GHS"
    assert job.salary_period == "month"
    assert job.salary_original == "GHS 1,000-1,500 monthly"
