from career_intelligence.domain.models import (
    LearningPath, ProjectExecutionPlan, ProjectRecommendationEvidence, ProjectSelection,
)
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.learning_paths import LearningPathService
from career_intelligence.modules.portfolio_alignment import PortfolioAlignmentService, PortfolioArtifactService
from career_intelligence.modules.project_execution import ProjectExecutionService
from career_intelligence.modules.project_prioritization import ProjectPrioritizationService
from career_intelligence.modules.project_recommendations import ProjectRecommendationService


def test_milestone4_market_to_portfolio_workflow(db):
    source = JobSourceService.create(db, "Controlled Provider", "fixture")
    jobs = []
    for external_id, employer in (("job-1", "Acme"), ("job-2", "Beta")):
        jobs.append(JobImportService.import_posting(
            db, source.id, NormalizedJobPosting(external_id=external_id, title="Data Analyst",
                                                employer=employer, country="GH", location="Accra",
                                                raw_payload={"description": "manual reconciliation"}),
        ).canonical_job)
    for job in jobs:
        JobAttributeService.attach_skill(db, job.id, "Python", evidence_text="Python required")
        JobAttributeService.attach_technology(db, job.id, "PostgreSQL", evidence_text="PostgreSQL required")

    problem = ProblemService.create_or_get(db, "Manual reconciliation burden", confidence=.8)
    for job in jobs:
        ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                    source_listing_id=job.source_listings[0].id,
                                    employer_id=job.employer_id,
                                    evidence_text="Manual reconciliation is required.")

    recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    assert recommendation is not None
    assert {item.canonical_job_id for item in recommendation.evidence} == {job.id for job in jobs}
    assert any(item.evidence_kind == "inferred" and item.skill_id is not None for item in recommendation.evidence)

    learning_path = LearningPathService.generate_for_recommendation(db, recommendation.id)
    assert db.get(LearningPath, learning_path.id) is not None
    assert learning_path.objectives

    evaluation = ProjectPrioritizationService.evaluate(db, recommendation.id)
    ranked = ProjectPrioritizationService.rank(db, [recommendation.id])
    assert evaluation.overall_score is not None
    assert ranked[0]["market_evidence_ids"]
    selection = ProjectPrioritizationService.select_project(db, recommendation.id, rationale="Best controlled evidence coverage")
    assert db.get(ProjectSelection, selection.id).status == "selected"

    plan = ProjectExecutionService.create_plan(db, recommendation.id)
    assert plan.is_current
    assert any(task.learning_objective_id for phase in plan.phases for task in phase.tasks)
    first_plan_id = plan.id
    revised = ProjectExecutionService.create_plan(db, recommendation.id)
    assert revised.version == 2
    assert revised.is_current
    assert db.get(ProjectExecutionPlan, first_plan_id).is_current is False

    task = next(task for phase in revised.phases for task in phase.tasks if task.skill_id is not None)
    artifact = PortfolioArtifactService.create(db, revised.id, artifact_type="feature_demo",
                                               title="Reconciliation demo", description="Walkthrough", task_id=task.id)
    before = PortfolioAlignmentService.report(db, revised.id)
    assert before["artifacts"][0]["status"] == "planned"
    assert before["readiness"]["indicators"]["implementation_evidence_produced"] is False

    PortfolioArtifactService.transition(db, artifact.id, "in_progress")
    PortfolioArtifactService.transition(db, artifact.id, "produced")
    artifact.reference_url = "https://example.invalid/demo"
    db.commit()
    PortfolioArtifactService.transition(db, artifact.id, "published")
    PortfolioArtifactService.transition(db, artifact.id, "verified", verification_reference="fixture-review")
    after = PortfolioAlignmentService.report(db, revised.id)
    assert after["artifacts"][0]["status"] == "verified"
    assert after["demonstrated_by_produced_artifacts"]["skills"]
    assert after["readiness"]["indicators"]["demonstration_available"] is True
    assert "do not prove" in after["interpretation"]["note"]
    assert after["market_alignment"]["observed_vs_inferred"]["inferred"] > 0

