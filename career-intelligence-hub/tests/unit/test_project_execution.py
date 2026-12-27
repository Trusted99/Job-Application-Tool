from career_intelligence.domain.models import ProjectExecutionPlan
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.learning_paths import LearningPathService
from career_intelligence.modules.project_execution import ExecutionPlanConfig, ProjectExecutionService
from career_intelligence.modules.project_prioritization import ProjectPrioritizationService
from career_intelligence.modules.project_recommendations import ProjectRecommendationService


def selected_recommendation(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = JobImportService.import_posting(db, source.id, NormalizedJobPosting(
        external_id="one", title="Analyst", employer="Acme", country="GH", location="Accra",
        raw_payload={"description": "automation"})).canonical_job
    skill = JobAttributeService.attach_skill(db, job.id, "Python")
    problem = ProblemService.create_or_get(db, "Manual automation burden")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                skill_id=skill.skill_id, evidence_text="automation")
    recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    ProjectPrioritizationService.select_project(db, recommendation.id, rationale="Strong evidence")
    LearningPathService.generate_for_recommendation(db, recommendation.id)
    return recommendation


def test_execution_plan_requires_selection_and_integrates_learning(db):
    source = JobSourceService.create(db, "Provider", "provider")
    problem = ProblemService.create_or_get(db, "Unselected problem")
    assert ProjectRecommendationService.generate_for_problem(db, problem.id) is None
    recommendation = selected_recommendation(db)
    plan = ProjectExecutionService.create_plan(db, recommendation.id)
    assert plan.selection_id is not None
    assert len(plan.phases) == 3
    assert any(task.learning_objective_id for phase in plan.phases for task in phase.tasks)
    assert plan.test_activities
    assert plan.portfolio_evidence


def test_task_dependency_cycles_are_rejected(db):
    recommendation = selected_recommendation(db)
    try:
        ProjectExecutionService.create_plan(db, recommendation.id,
            config=ExecutionPlanConfig(task_dependencies={"deliverables": ["validate"], "validate": ["deliverables"]}))
    except ValueError as exc:
        assert "Circular" in str(exc)
    else:
        raise AssertionError("Circular task dependency should be rejected")


def test_execution_report_contains_testing_and_demonstration_plans(db):
    recommendation = selected_recommendation(db)
    plan = ProjectExecutionService.create_plan(db, recommendation.id,
        config=ExecutionPlanConfig(test_categories=["unit", "integration", "security"]))
    report = ProjectExecutionService.report(db, plan.id)
    assert {item["category"] for item in report["testing"]} == {"unit", "integration", "security"}
    assert report["portfolio_evidence"]
    assert "proposed planning" in report["interpretation"]["note"]


def test_plan_revisions_preserve_history(db):
    recommendation = selected_recommendation(db)
    first = ProjectExecutionService.create_plan(db, recommendation.id)
    second = ProjectExecutionService.create_plan(db, recommendation.id)
    assert second.version == 2
    assert second.is_current
    assert db.get(ProjectExecutionPlan, first.id).is_current is False
    assert db.query(ProjectExecutionPlan).count() == 2
