from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.learning_paths import LearningPathService
from career_intelligence.modules.project_execution import ProjectExecutionService
from career_intelligence.modules.project_prioritization import ProjectPrioritizationService
from career_intelligence.modules.project_recommendations import ProjectRecommendationService
from career_intelligence.modules.portfolio_alignment import PortfolioAlignmentService, PortfolioArtifactService


def plan(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = JobImportService.import_posting(db, source.id, NormalizedJobPosting(
        external_id="one", title="Analyst", employer="Acme", country="GH", location="Accra",
        raw_payload={"description": "automation"})).canonical_job
    skill = JobAttributeService.attach_skill(db, job.id, "Python")
    problem = ProblemService.create_or_get(db, "Manual automation burden")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                source_listing_id=job.source_listings[0].id, employer_id=job.employer_id,
                                skill_id=skill.skill_id, evidence_text="automation")
    rec = ProjectRecommendationService.generate_for_problem(db, problem.id)
    ProjectPrioritizationService.select_project(db, rec.id, rationale="market evidence")
    LearningPathService.generate_for_recommendation(db, rec.id)
    return ProjectExecutionService.create_plan(db, rec.id)


def test_artifact_lifecycle_requires_explicit_publication_and_verification(db):
    execution = plan(db)
    artifact = PortfolioArtifactService.create(db, execution.id, artifact_type="repository", title="Source repository", description="Project source")
    assert artifact.status == "planned"
    try:
        PortfolioArtifactService.transition(db, artifact.id, "published")
    except ValueError as exc:
        assert "produced" in str(exc) or "URL" in str(exc)
    else:
        raise AssertionError("Unproduced artifact should not be published")
    PortfolioArtifactService.transition(db, artifact.id, "in_progress")
    PortfolioArtifactService.transition(db, artifact.id, "produced")
    artifact.reference_url = "https://example.invalid/repo"
    db.commit()
    PortfolioArtifactService.transition(db, artifact.id, "published")
    try:
        PortfolioArtifactService.transition(db, artifact.id, "verified")
    except ValueError as exc:
        assert "verification" in str(exc)
    else:
        raise AssertionError("Verification must have explicit evidence")
    PortfolioArtifactService.transition(db, artifact.id, "verified", verification_reference="review-1")
    assert artifact.status == "verified"


def test_alignment_report_distinguishes_market_evidence_and_produced_artifacts(db):
    execution = plan(db)
    task = next(task for phase in execution.phases for task in phase.tasks if task.skill_id is not None)
    artifact = PortfolioArtifactService.create(db, execution.id, artifact_type="feature_demo", title="Demo", description="Walkthrough", task_id=task.id)
    report = PortfolioAlignmentService.report(db, execution.id)
    assert report["market_alignment"]["evidence_ids"]
    assert report["artifacts"][0]["status"] == "planned"
    assert report["demonstrated_by_produced_artifacts"]["skills"] == []
    PortfolioArtifactService.transition(db, artifact.id, "produced")
    report = PortfolioAlignmentService.report(db, execution.id)
    assert report["demonstrated_by_produced_artifacts"]["skills"]
    assert "do not prove" in report["interpretation"]["note"]


def test_readiness_reports_outstanding_deliverables(db):
    execution = plan(db)
    readiness = PortfolioAlignmentService.readiness(db, execution.id)
    assert readiness["outstanding_types"]
    assert readiness["indicators"]["implementation_evidence_produced"] is False
