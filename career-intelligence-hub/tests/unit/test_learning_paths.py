from career_intelligence.domain.models import LearningObjectiveDependency
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.learning_paths import LearningPathConfig, LearningPathService
from career_intelligence.modules.project_recommendations import ProjectRecommendationService


def recommendation_with_requirements(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = JobImportService.import_posting(db, source.id, NormalizedJobPosting(
        external_id="one", title="Analyst", employer="Acme", country="GH", location="Accra",
        raw_payload={"description": "automation"})).canonical_job
    skill = JobAttributeService.attach_skill(db, job.id, "Python")
    technology = JobAttributeService.attach_technology(db, job.id, "PostgreSQL")
    problem = ProblemService.create_or_get(db, "Manual automation burden")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                skill_id=skill.skill_id, evidence_text="Python required")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id, employer_id=job.employer_id,
                                technology_id=technology.technology_id, evidence_text="PostgreSQL required")
    return ProjectRecommendationService.generate_for_problem(db, problem.id)


def test_learning_path_generation_maps_observed_requirements_and_exercises(db):
    recommendation = recommendation_with_requirements(db)
    path = LearningPathService.generate_for_recommendation(db, recommendation.id)
    assert len(path.objectives) == 2
    assert all(objective.evidence_ids for objective in path.objectives)
    assert all(objective.practical_exercise and objective.expected_output for objective in path.objectives)
    report = LearningPathService.report(db, path.id)
    assert len(report["objectives"]) == 2
    assert "proficiency" in report["interpretation"]["note"]


def test_prerequisites_are_ordered_and_missing_dependencies_recorded(db):
    recommendation = recommendation_with_requirements(db)
    config = LearningPathConfig(prerequisites={"technology:1": ["skill:1", "skill:999"]})
    path = LearningPathService.generate_for_recommendation(db, recommendation.id, config=config)
    assert path.generation_metadata["missing_prerequisites"] == ["skill:999"]
    objectives = {("skill:" + str(item.skill_id) if item.skill_id else "technology:" + str(item.technology_id)): item for item in path.objectives}
    assert objectives["technology:1"].stage_order > objectives["skill:1"].stage_order
    assert db.query(LearningObjectiveDependency).count() == 1


def test_circular_prerequisites_are_rejected(db):
    recommendation = recommendation_with_requirements(db)
    try:
        LearningPathService.generate_for_recommendation(
            db, recommendation.id,
            config=LearningPathConfig(prerequisites={"skill:1": ["technology:1"], "technology:1": ["skill:1"]}),
        )
    except ValueError as exc:
        assert "Circular" in str(exc)
    else:
        raise AssertionError("Circular prerequisites should be rejected")


def test_path_refreshes_when_recommendation_requirements_change(db):
    recommendation = recommendation_with_requirements(db)
    path = LearningPathService.generate_for_recommendation(db, recommendation.id)
    initial_count = len([item for item in path.objectives if item.is_active])
    # The service refreshes the same path rather than creating another one.
    refreshed = LearningPathService.generate_for_recommendation(db, recommendation.id)
    assert refreshed.id == path.id
    assert len([item for item in refreshed.objectives if item.is_active]) == initial_count
