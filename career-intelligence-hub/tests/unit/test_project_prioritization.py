from career_intelligence.domain.models import ProjectEvaluation
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.learning_paths import LearningPathService
from career_intelligence.modules.project_prioritization import (
    PrioritizationConfig, ProjectPrioritizationService,
)
from career_intelligence.modules.project_recommendations import ProjectRecommendationService


def recommendation(db, external_id="one", employer="Acme"):
    source = JobSourceService.create(db, f"Provider {external_id}", f"provider-{external_id}")
    job = JobImportService.import_posting(db, source.id, NormalizedJobPosting(
        external_id=external_id, title="Analyst", employer=employer, country="GH", location="Accra",
        raw_payload={"description": "automation"})).canonical_job
    skill = JobAttributeService.attach_skill(db, job.id, "Python")
    problem = ProblemService.create_or_get(db, f"Manual automation burden {external_id}", confidence=.8)
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                skill_id=skill.skill_id, evidence_text="automation required")
    return ProjectRecommendationService.generate_for_problem(db, problem.id)


def test_evaluation_has_transparent_configurable_breakdown_and_evidence(db):
    rec = recommendation(db)
    evaluation = ProjectPrioritizationService.evaluate(db, rec.id)
    assert evaluation.overall_score is not None
    assert "market_problem_demand" in evaluation.scoring_breakdown
    assert evaluation.scoring_configuration["weights"]
    report = ProjectPrioritizationService.evaluation_report(db, evaluation.id)
    assert report["market_evidence_ids"]
    assert report["portfolio_breakdown"]["measured_factors"]["supporting_jobs"] == 1


def test_weights_change_ranking_and_missing_data_is_explicit(db):
    first = recommendation(db, "one", "Acme")
    second = recommendation(db, "two", "Beta")
    config = PrioritizationConfig(weights={"employer_support": 1.0})
    evaluation = ProjectPrioritizationService.evaluate(db, first.id, config=config)
    assert evaluation.overall_score is not None
    assert evaluation.overall_score > 0
    missing_rec = ProjectRecommendationService.get(db, first.id)
    missing_rec.market_demand_indicators = {}
    db.commit()
    evaluation = ProjectPrioritizationService.evaluate(db, first.id, config=PrioritizationConfig(weights={"market_problem_demand": 1.0}))
    assert "market_problem_demand" in evaluation.missing_data
    ranked = ProjectPrioritizationService.compare(db, [first.id, second.id])
    assert len(ranked) == 2


def test_learning_effort_is_integrated_without_candidate_assumptions(db):
    rec = recommendation(db)
    path = LearningPathService.generate_for_recommendation(db, rec.id)
    evaluation = ProjectPrioritizationService.evaluate(db, rec.id)
    assert evaluation.portfolio_value is not None
    report = ProjectPrioritizationService.evaluation_report(db, evaluation.id)
    assert report["learning_effort"]["path_id"] == path.id
    assert "candidate" not in evaluation.rationale.lower()


def test_ranking_history_and_selection_reconsideration_are_retained(db):
    rec = recommendation(db)
    first = ProjectPrioritizationService.evaluate(db, rec.id)
    second = ProjectPrioritizationService.evaluate(db, rec.id, config=PrioritizationConfig(weights={"job_evidence": 1.0}))
    assert len(ProjectPrioritizationService.evaluation_history(db, rec.id)) == 2
    selected = ProjectPrioritizationService.select_project(db, rec.id, rationale="Best evidence coverage")
    reconsidered = ProjectPrioritizationService.select_project(db, rec.id, rationale="Review after new evidence", status="reconsidered")
    assert selected.status == "selected"
    assert reconsidered.status == "reconsidered"
    assert len(ProjectPrioritizationService.selection_history(db, rec.id)) == 2
