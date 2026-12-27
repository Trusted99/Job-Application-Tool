from career_intelligence.domain.models import ProjectRecommendation
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.market_intelligence import JobAttributeService
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.modules.project_recommendations import (
    ProjectRecommendationService, RecommendationConfig,
)


def imported(db, source, external_id, employer):
    return JobImportService.import_posting(
        db, source.id, NormalizedJobPosting(external_id=external_id, title="Analyst",
                                            employer=employer, country="GH", location="Accra",
                                            raw_payload={"description": "manual reporting"}),
    ).canonical_job


def test_recommendation_is_derived_from_problem_and_multiple_employers(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = imported(db, source, "one", "Acme")
    second = imported(db, source, "two", "Beta")
    skill = JobAttributeService.attach_skill(db, first.id, "SQL")
    technology = JobAttributeService.attach_technology(db, first.id, "PostgreSQL")
    problem = ProblemService.create_or_get(db, "Manual reporting burden", confidence=.8,
                                           problem_category="operations")
    for job in (first, second):
        ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                    source_listing_id=job.source_listings[0].id,
                                    employer_id=job.employer_id, evidence_text="manual reporting")
    recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    assert recommendation is not None
    assert recommendation.score > 0
    assert recommendation.target_industry is None
    assert "Manual reporting burden" in recommendation.title
    assert len(recommendation.evidence) >= 2
    assert any(item.skill_id == skill.skill_id for item in recommendation.evidence)
    assert any(item.technology_id == technology.technology_id for item in recommendation.evidence)


def test_recommendation_report_preserves_traceability_and_requirement_kind(db):
    source = JobSourceService.create(db, "Provider", "provider")
    job = imported(db, source, "one", "Acme")
    JobAttributeService.attach_skill(db, job.id, "Python")
    problem = ProblemService.create_or_get(db, "Data quality issue")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=job.id,
                                source_listing_id=job.source_listings[0].id,
                                employer_id=job.employer_id, evidence_text="quality issue")
    recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    report = ProjectRecommendationService.report(db, recommendation.id)
    assert report["observed"]["evidence"]
    assert any(item["job_id"] == job.id for item in report["observed"]["evidence"])
    assert any(item["evidence_kind"] == "inferred" for item in report["observed"]["evidence"])
    assert "candidate proficiency" in report["interpretation"]["note"]


def test_insufficient_evidence_does_not_create_unsupported_recommendation(db):
    problem = ProblemService.create_or_get(db, "Unsubstantiated concern")
    result = ProjectRecommendationService.generate_for_problem(
        db, problem.id, config=RecommendationConfig(minimum_jobs=1, minimum_employers=1)
    )
    assert result is None
    assert db.query(ProjectRecommendation).count() == 0


def test_repeated_generation_updates_one_recommendation_without_duplicate_evidence(db):
    source = JobSourceService.create(db, "Provider", "provider")
    first = imported(db, source, "one", "Acme")
    problem = ProblemService.create_or_get(db, "Slow reconciliation")
    ProblemService.add_evidence(db, problem.id, canonical_job_id=first.id,
                                employer_id=first.employer_id, evidence_text="reconciliation")
    first_recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    first_count = len(first_recommendation.evidence)
    second_recommendation = ProjectRecommendationService.generate_for_problem(db, problem.id)
    assert second_recommendation.id == first_recommendation.id
    assert len(second_recommendation.evidence) == first_count
    assert db.query(ProjectRecommendation).count() == 1


def test_market_generation_skips_problems_without_evidence(db):
    problem = ProblemService.create_or_get(db, "No evidence problem")
    assert ProjectRecommendationService.generate_for_market(db) == []
