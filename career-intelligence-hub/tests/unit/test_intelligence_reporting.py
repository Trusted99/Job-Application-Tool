from career_intelligence.domain.models import JobRole, JobRoleMatch
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.intelligence_reporting import UnifiedIntelligenceReportService
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from typer.testing import CliRunner
from career_intelligence.cli.main import app


def imported(db, source, external_id, employer="Acme"):
    return JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(external_id=external_id, title="Data Analyst",
                                            employer=employer, country="GH", location="Accra",
                                            raw_payload={"description": "reporting"}),
    ).canonical_job


def add_match(db, job_id, role_id):
    db.add(JobRoleMatch(canonical_job_id=job_id, job_role_id=role_id, score=.9,
                        classification="strong_match", matching_signals={}, matched_terms={},
                        exclusion_reasons=[], explanation="title match"))
    db.commit()


def test_unified_market_report_composes_existing_demand_and_problem_services(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = imported(db, source, "one")
    JobAttributeService.attach_skill(db, job.id, "SQL")
    problem = ProblemService.create_or_get(db, "Manual reporting burden")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                evidence_text="manual reporting")
    report = UnifiedIntelligenceReportService.market(db)
    assert report["observed"]["job_count"] == 1
    assert report["observed"]["skills"][0]["job_ids"] == [job.id]
    assert report["observed"]["problems"][0]["job_ids"] == [job.id]


def test_career_track_report_includes_roles_employers_geography_and_evidence(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = imported(db, source, "one")
    role_id = db.info["role_id"]
    add_match(db, job.id, role_id)
    JobAttributeService.attach_skill(db, job.id, "Python")
    problem = ProblemService.create_or_get(db, "Data quality issue")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                job_role_id=role_id, evidence_text="quality issue")
    report = UnifiedIntelligenceReportService.career_track(db, db.get(JobRole, role_id).career_track_id)
    assert report["observed"]["job_ids"] == [job.id]
    assert report["observed"]["roles"][0]["id"] == role_id
    assert report["observed"]["employers"][0]["job_ids"] == [job.id]
    assert report["observed"]["problems"][0]["job_ids"] == [job.id]


def test_employer_profile_and_opportunity_are_traceable(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = imported(db, source, "one")
    role_id = db.info["role_id"]
    add_match(db, job.id, role_id)
    JobAttributeService.attach_technology(db, job.id, "PostgreSQL")
    problem = ProblemService.create_or_get(db, "Legacy system burden")
    evidence = ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                           source_listing_id=job.source_listings[0].id,
                                           employer_id=job.employer_id, evidence_text="legacy system")
    employer_report = UnifiedIntelligenceReportService.employer(db, job.employer_id)
    opportunity = UnifiedIntelligenceReportService.opportunity(db, job.id)
    assert employer_report["observed"]["problems"][0]["job_ids"] == [job.id]
    assert evidence.id in employer_report["observed"]["problem_evidence_ids"]
    assert opportunity["observed"]["technologies"][0]["name"] == "PostgreSQL"
    assert opportunity["observed"]["problem_evidence_ids"] == [evidence.id]


def test_reports_handle_missing_data_and_unknown_ids(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = imported(db, source, "one", employer="")
    report = UnifiedIntelligenceReportService.opportunity(db, job.id)
    assert report["observed"]["job"]["employer_id"] is None
    try:
        UnifiedIntelligenceReportService.employer(db, 99999)
    except ValueError as exc:
        assert "Employer" in str(exc)
    else:
        raise AssertionError("Unknown employer should fail clearly")


def test_intelligence_cli_exposes_reporting_commands():
    result = CliRunner().invoke(app, ["intelligence", "--help"])
    assert result.exit_code == 0
    assert "market" in result.stdout
    assert "opportunity" in result.stdout
