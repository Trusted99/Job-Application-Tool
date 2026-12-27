"""Market-evidence-driven project recommendation services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob, CanonicalJobSkill, CanonicalJobTechnology, JobRole, Problem,
    ProblemEvidence, ProjectRecommendation, ProjectRecommendationEvidence, Skill, Technology,
)
from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod
from career_intelligence.modules.job_discovery.problem_intelligence import ProblemDemandService, normalize_problem_title


@dataclass(frozen=True)
class RecommendationConfig:
    minimum_jobs: int = 1
    minimum_employers: int = 1
    problem_weight: float = 0.35
    job_weight: float = 0.25
    employer_weight: float = 0.25
    attribute_weight: float = 0.15
    maximum_score: float = 1.0


class ProjectRecommendationService:
    @classmethod
    def generate_for_problem(cls, db: Session, problem_id: int, *, period: DemandPeriod | None = None,
                             config: RecommendationConfig | None = None) -> ProjectRecommendation | None:
        config = config or RecommendationConfig()
        problem = db.get(Problem, problem_id)
        if problem is None:
            raise ValueError("Problem not found.")
        frequency = ProblemDemandService.frequency(db, period=period, problem_id=problem_id)
        if not frequency or frequency[0]["job_count"] < config.minimum_jobs or frequency[0]["employer_count"] < config.minimum_employers:
            return None
        evidence = _problem_evidence(db, problem_id, period)
        if not evidence:
            return None
        job_ids = sorted({item.canonical_job_id for item in evidence if item.canonical_job_id is not None})
        employer_ids = sorted({item.employer_id for item in evidence if item.employer_id is not None})
        role_ids = sorted({item.job_role_id for item in evidence if item.job_role_id is not None})
        skill_links = _job_skills(db, job_ids)
        technology_links = _job_technologies(db, job_ids)
        direct_skills = {item.skill_id for item in evidence if item.skill_id is not None}
        direct_technologies = {item.technology_id for item in evidence if item.technology_id is not None}
        score, score_components = _score(problem, frequency[0], len(skill_links), len(technology_links), config)
        title = f"Build a solution for {problem.title}"
        normalized_title = normalize_problem_title(title)
        recommendation = db.scalar(select(ProjectRecommendation).where(ProjectRecommendation.normalized_title == normalized_title))
        rationale = _rationale(problem, frequency[0], job_ids, employer_ids, skill_links, technology_links)
        values = {
            "title": title, "normalized_title": normalized_title,
            "description": problem.description or f"A market-backed project addressing {problem.title}.",
            "project_category": problem.problem_category,
            "proposed_solution": f"Design and implement a measurable workflow or product that addresses {problem.title.lower()}.",
            "target_industry": problem.relevant_industry,
            "market_demand_indicators": {"problem_id": problem.id, "job_count": frequency[0]["job_count"],
                                          "employer_count": frequency[0]["employer_count"], "score_components": score_components},
            "recommendation_rationale": rationale,
            "expected_deliverables": ["Problem definition and assumptions", "Working implementation", "Evaluation against evidence-backed success measures"],
            "suggested_complexity": "medium" if score < 0.75 else "high",
            "estimated_effort": "2-4 weeks" if score < 0.75 else "4-8 weeks",
            "score": score, "status": "draft", "is_active": True,
            "last_refreshed_at": func.now(),
        }
        if recommendation is None:
            recommendation = ProjectRecommendation(**values)
            db.add(recommendation)
            db.flush()
        else:
            for key, value in values.items():
                setattr(recommendation, key, value)
        _add_evidence_links(db, recommendation, problem, evidence, job_ids, skill_links, technology_links,
                            direct_skills, direct_technologies)
        db.commit()
        db.refresh(recommendation)
        return recommendation

    @classmethod
    def generate_for_market(cls, db: Session, *, period: DemandPeriod | None = None, limit: int = 10,
                            config: RecommendationConfig | None = None) -> list[ProjectRecommendation]:
        recommendations = []
        for item in ProblemDemandService.frequency(db, period=period)[:limit]:
            recommendation = cls.generate_for_problem(db, item["problem_id"], period=period, config=config)
            if recommendation is not None:
                recommendations.append(recommendation)
        return recommendations

    @staticmethod
    def get(db: Session, recommendation_id: int) -> ProjectRecommendation | None:
        return db.get(ProjectRecommendation, recommendation_id)

    @staticmethod
    def report(db: Session, recommendation_id: int) -> dict[str, Any]:
        recommendation = db.get(ProjectRecommendation, recommendation_id)
        if recommendation is None:
            raise ValueError("Project recommendation not found.")
        evidence = list(recommendation.evidence)
        return {
            "recommendation": {"id": recommendation.id, "title": recommendation.title,
                               "description": recommendation.description, "category": recommendation.project_category,
                               "proposed_solution": recommendation.proposed_solution,
                               "target_industry": recommendation.target_industry,
                               "score": recommendation.score, "status": recommendation.status,
                               "complexity": recommendation.suggested_complexity,
                               "estimated_effort": recommendation.estimated_effort,
                               "rationale": recommendation.recommendation_rationale,
                               "deliverables": recommendation.expected_deliverables},
            "observed": {"market_demand_indicators": recommendation.market_demand_indicators,
                         "evidence": [{"id": item.id, "problem_id": item.problem_id, "job_id": item.canonical_job_id,
                                       "source_listing_id": item.source_listing_id, "employer_id": item.employer_id,
                                       "skill_id": item.skill_id, "technology_id": item.technology_id,
                                       "job_role_id": item.job_role_id, "career_track_id": item.career_track_id,
                                       "evidence_kind": item.evidence_kind,
                                       "requirement_reason": item.requirement_reason,
                                       "text": item.evidence_text} for item in evidence]},
            "interpretation": {"note": "Required skills and technologies are market evidence or explicitly marked inferred associations; candidate proficiency is not assessed."},
        }


def _problem_evidence(db: Session, problem_id: int, period: DemandPeriod | None) -> list[ProblemEvidence]:
    statement = select(ProblemEvidence).where(ProblemEvidence.problem_id == problem_id)
    if period and period.since:
        statement = statement.where(ProblemEvidence.observed_at >= period.since)
    if period and period.until:
        statement = statement.where(ProblemEvidence.observed_at <= period.until)
    return list(db.scalars(statement.order_by(ProblemEvidence.id)).all())


def _job_skills(db: Session, job_ids: list[int]) -> list[tuple[int, str, int]]:
    if not job_ids:
        return []
    return [(row[0], row[1], row[2]) for row in db.execute(
        select(Skill.id, Skill.name, CanonicalJobSkill.canonical_job_id)
        .join(CanonicalJobSkill, CanonicalJobSkill.skill_id == Skill.id)
        .where(CanonicalJobSkill.canonical_job_id.in_(job_ids)).distinct()
    ).all()]


def _job_technologies(db: Session, job_ids: list[int]) -> list[tuple[int, str, int]]:
    if not job_ids:
        return []
    return [(row[0], row[1], row[2]) for row in db.execute(
        select(Technology.id, Technology.name, CanonicalJobTechnology.canonical_job_id)
        .join(CanonicalJobTechnology, CanonicalJobTechnology.technology_id == Technology.id)
        .where(CanonicalJobTechnology.canonical_job_id.in_(job_ids)).distinct()
    ).all()]


def _score(problem: Problem, frequency: dict[str, Any], skill_count: int, technology_count: int,
           config: RecommendationConfig) -> tuple[float, dict[str, float]]:
    problem_signal = float(problem.confidence if problem.confidence is not None else min(1.0, frequency["evidence_count"] / 3))
    job_signal = min(1.0, frequency["job_count"] / max(config.minimum_jobs, 1))
    employer_signal = min(1.0, frequency["employer_count"] / max(config.minimum_employers, 1))
    attribute_signal = min(1.0, (skill_count + technology_count) / 4)
    components = {"problem": round(problem_signal * config.problem_weight, 4),
                  "jobs": round(job_signal * config.job_weight, 4),
                  "employers": round(employer_signal * config.employer_weight, 4),
                  "attributes": round(attribute_signal * config.attribute_weight, 4)}
    return min(config.maximum_score, round(sum(components.values()), 4)), components


def _rationale(problem: Problem, frequency: dict[str, Any], job_ids: list[int], employer_ids: list[int],
               skills: list[tuple[int, str, int]], technologies: list[tuple[int, str, int]]) -> str:
    skill_names = ", ".join(sorted({item[1] for item in skills})) or "no explicitly linked skills"
    technology_names = ", ".join(sorted({item[1] for item in technologies})) or "no explicitly linked technologies"
    return (f"This recommendation addresses '{problem.title}', observed in {len(job_ids)} job(s) "
            f"across {len(employer_ids)} employer(s). Relevant market associations include skills: {skill_names}; "
            f"technologies: {technology_names}. The proposal is justified by persisted problem and job evidence, "
            "not by assumptions about candidate proficiency.")


def _add_evidence_links(db: Session, recommendation: ProjectRecommendation, problem: Problem,
                        evidence: list[ProblemEvidence], job_ids: list[int],
                        skills: list[tuple[int, str, int]], technologies: list[tuple[int, str, int]],
                        direct_skills: set[int], direct_technologies: set[int]) -> None:
    existing = {(item.problem_id, item.canonical_job_id, item.skill_id, item.technology_id, item.evidence_kind)
                for item in recommendation.evidence}
    for item in evidence:
        key = (problem.id, item.canonical_job_id, item.skill_id, item.technology_id, item.evidence_kind)
        if key not in existing:
            db.add(ProjectRecommendationEvidence(
                recommendation_id=recommendation.id, problem_id=problem.id,
                canonical_job_id=item.canonical_job_id, source_listing_id=item.source_listing_id,
                employer_id=item.employer_id, skill_id=item.skill_id, technology_id=item.technology_id,
                job_role_id=item.job_role_id, career_track_id=item.career_track_id,
                evidence_kind=item.evidence_kind, requirement_reason="Directly observed in problem evidence.",
                evidence_text=item.evidence_text, source_payload=item.source_payload, confidence=item.confidence,
            ))
            existing.add(key)
    for skill_id, _name, job_id in skills:
        key = (problem.id, job_id, skill_id, None, "inferred")
        if key not in existing and skill_id not in direct_skills:
            db.add(ProjectRecommendationEvidence(recommendation_id=recommendation.id, problem_id=problem.id,
                canonical_job_id=job_id, skill_id=skill_id, evidence_kind="inferred",
                requirement_reason="Inferred from the skill association on a supporting canonical job."))
            existing.add(key)
    for technology_id, _name, job_id in technologies:
        key = (problem.id, job_id, None, technology_id, "inferred")
        if key not in existing and technology_id not in direct_technologies:
            db.add(ProjectRecommendationEvidence(recommendation_id=recommendation.id, problem_id=problem.id,
                canonical_job_id=job_id, technology_id=technology_id, evidence_kind="inferred",
                requirement_reason="Inferred from the technology association on a supporting canonical job."))
            existing.add(key)
