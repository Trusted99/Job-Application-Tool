"""Configurable, explainable prioritisation of market-backed projects."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    LearningPath, ProjectEvaluation, ProjectRecommendation, ProjectSelection,
)


DEFAULT_WEIGHTS = {
    "market_problem_demand": 0.20,
    "employer_support": 0.15,
    "job_evidence": 0.15,
    "role_track_relevance": 0.12,
    "skill_technology_value": 0.12,
    "learning_effort": 0.08,
    "evidence_strength": 0.10,
    "demonstration_potential": 0.08,
}


@dataclass(frozen=True)
class PrioritizationConfig:
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))


class ProjectPrioritizationService:
    @classmethod
    def evaluate(cls, db: Session, recommendation_id: int, *, config: PrioritizationConfig | None = None) -> ProjectEvaluation:
        config = config or PrioritizationConfig()
        recommendation = db.get(ProjectRecommendation, recommendation_id)
        if recommendation is None:
            raise ValueError("Project recommendation not found.")
        metrics, missing, portfolio = _metrics(recommendation, db)
        weights = {key: value for key, value in config.weights.items() if key in metrics and metrics[key] is not None}
        total_weight = sum(weights.values())
        score = round(sum(metrics[key] * weight for key, weight in weights.items()) / total_weight, 4) if total_weight else None
        breakdown = {key: {"value": metrics[key], "weight": config.weights.get(key, 0.0),
                           "contribution": round(metrics[key] * config.weights.get(key, 0.0) / total_weight, 4) if total_weight and metrics[key] is not None else None,
                           "available": metrics[key] is not None} for key in config.weights}
        strengths = [key for key, value in metrics.items() if value is not None and value >= .7]
        weaknesses = [key for key, value in metrics.items() if value is not None and value < .5]
        rationale = _rationale(score, strengths, weaknesses, missing)
        evaluation = ProjectEvaluation(recommendation_id=recommendation_id, overall_score=score,
            scoring_configuration={"weights": config.weights}, scoring_breakdown=breakdown,
            strengths=strengths, weaknesses=weaknesses, missing_data=missing,
            portfolio_value=portfolio["estimated_value"], portfolio_breakdown=portfolio,
            rationale=rationale)
        db.add(evaluation)
        db.commit()
        db.refresh(evaluation)
        return evaluation

    @classmethod
    def rank(cls, db: Session, recommendation_ids: list[int] | None = None, *, config: PrioritizationConfig | None = None) -> list[dict[str, Any]]:
        if recommendation_ids is None:
            recommendation_ids = list(db.scalars(select(ProjectRecommendation.id).where(ProjectRecommendation.is_active.is_(True))).all())
        ranked = []
        for recommendation_id in recommendation_ids:
            evaluation = cls.evaluate(db, recommendation_id, config=config)
            ranked.append(cls.evaluation_report(db, evaluation.id))
        return sorted(ranked, key=lambda item: item["overall_score"] if item["overall_score"] is not None else -1, reverse=True)

    @staticmethod
    def compare(db: Session, recommendation_ids: list[int], *, config: PrioritizationConfig | None = None) -> list[dict[str, Any]]:
        return ProjectPrioritizationService.rank(db, recommendation_ids, config=config)

    @staticmethod
    def select_project(db: Session, recommendation_id: int, *, rationale: str, status: str = "selected") -> ProjectSelection:
        if status not in {"selected", "unselected", "reconsidered"}:
            raise ValueError("Selection status must be selected, unselected, or reconsidered.")
        if db.get(ProjectRecommendation, recommendation_id) is None:
            raise ValueError("Project recommendation not found.")
        selection = ProjectSelection(recommendation_id=recommendation_id, status=status, rationale=rationale)
        db.add(selection)
        db.commit()
        db.refresh(selection)
        return selection

    @staticmethod
    def evaluation_history(db: Session, recommendation_id: int) -> list[ProjectEvaluation]:
        return list(db.scalars(select(ProjectEvaluation).where(ProjectEvaluation.recommendation_id == recommendation_id)
                    .order_by(ProjectEvaluation.evaluated_at, ProjectEvaluation.id)).all())

    @staticmethod
    def evaluation_report(db: Session, evaluation_id: int) -> dict[str, Any]:
        evaluation = db.get(ProjectEvaluation, evaluation_id)
        if evaluation is None:
            raise ValueError("Project evaluation not found.")
        return {"evaluation_id": evaluation.id, "recommendation_id": evaluation.recommendation_id,
                "overall_score": evaluation.overall_score, "scoring_breakdown": evaluation.scoring_breakdown,
                "strengths": evaluation.strengths, "weaknesses": evaluation.weaknesses,
                "missing_data": evaluation.missing_data, "portfolio_value": evaluation.portfolio_value,
                "portfolio_breakdown": evaluation.portfolio_breakdown, "rationale": evaluation.rationale,
                "market_evidence_ids": _recommendation_evidence_ids(db, evaluation.recommendation_id),
                "learning_effort": _learning_effort(db, evaluation.recommendation_id)}

    @staticmethod
    def selection_history(db: Session, recommendation_id: int) -> list[ProjectSelection]:
        return list(db.scalars(select(ProjectSelection).where(ProjectSelection.recommendation_id == recommendation_id)
                    .order_by(ProjectSelection.selected_at, ProjectSelection.id)).all())


def _metrics(recommendation: ProjectRecommendation, db: Session) -> tuple[dict[str, float | None], list[str], dict[str, Any]]:
    indicators = recommendation.market_demand_indicators or {}
    evidence = list(recommendation.evidence)
    jobs = {item.canonical_job_id for item in evidence if item.canonical_job_id is not None}
    employers = {item.employer_id for item in evidence if item.employer_id is not None}
    roles = {item.job_role_id for item in evidence if item.job_role_id is not None}
    tracks = {item.career_track_id for item in evidence if item.career_track_id is not None}
    skills = {item.skill_id for item in evidence if item.skill_id is not None}
    technologies = {item.technology_id for item in evidence if item.technology_id is not None}
    observed = sum(item.evidence_kind == "observed" for item in evidence)
    metrics: dict[str, float | None] = {
        "market_problem_demand": _normalized_count(indicators.get("job_count")),
        "employer_support": _normalized_count(len(employers) if employers else None),
        "job_evidence": _normalized_count(len(jobs) if jobs else None),
        "role_track_relevance": _normalized_count((len(roles) + len(tracks)) if roles or tracks else None),
        "skill_technology_value": _normalized_count((len(skills) + len(technologies)) if skills or technologies else None),
        "learning_effort": _learning_effort_value(db, recommendation.id),
        "evidence_strength": (observed / len(evidence)) if evidence else None,
        "demonstration_potential": None,
    }
    portfolio = _portfolio_value(recommendation, len(skills), len(technologies), len(jobs), len(employers), len(roles), len(evidence))
    metrics["demonstration_potential"] = portfolio["estimated_value"]
    missing = [key for key, value in metrics.items() if value is None]
    return metrics, missing, portfolio


def _portfolio_value(recommendation: ProjectRecommendation, skills: int, technologies: int, jobs: int,
                     employers: int, roles: int, evidence: int) -> dict[str, Any]:
    measured = {
        "distinct_skills": skills, "distinct_technologies": technologies,
        "supporting_jobs": jobs, "supporting_employers": employers,
        "supporting_roles": roles, "deliverables": len(recommendation.expected_deliverables or []),
    }
    factors = [min(1.0, skills / 3) if skills else None, min(1.0, technologies / 2) if technologies else None,
               min(1.0, jobs / 3) if jobs else None, min(1.0, employers / 2) if employers else None,
               min(1.0, roles / 2) if roles else None,
               min(1.0, measured["deliverables"] / 3) if measured["deliverables"] else None]
    available = [item for item in factors if item is not None]
    return {"measured_factors": measured, "estimated_value": round(sum(available) / len(available), 4) if available else None,
            "missing_factors": [name for name, value in zip(("skills", "technologies", "jobs", "employers", "roles", "deliverables"), factors) if value is None],
            "evidence_count": evidence}


def _normalized_count(value: int | float | None) -> float | None:
    return min(1.0, float(value) / 3) if value is not None and value > 0 else None


def _learning_effort_value(db: Session, recommendation_id: int) -> float | None:
    path = db.scalar(select(LearningPath).where(LearningPath.recommendation_id == recommendation_id))
    if path is None:
        return None
    count = sum(objective.is_active for objective in path.objectives)
    return max(0.0, 1.0 - min(1.0, count / 10)) if count else None


def _recommendation_evidence_ids(db: Session, recommendation_id: int) -> list[int]:
    from career_intelligence.domain.models import ProjectRecommendationEvidence
    return list(db.scalars(select(ProjectRecommendationEvidence.id).where(ProjectRecommendationEvidence.recommendation_id == recommendation_id)).all())


def _learning_effort(db: Session, recommendation_id: int) -> dict[str, Any] | None:
    path = db.scalar(select(LearningPath).where(LearningPath.recommendation_id == recommendation_id))
    return {"path_id": path.id, "estimated_effort": path.estimated_effort,
            "objective_count": sum(objective.is_active for objective in path.objectives)} if path else None


def _rationale(score: float | None, strengths: list[str], weaknesses: list[str], missing: list[str]) -> str:
    return (f"Weighted score: {score if score is not None else 'unavailable'}. "
            f"Strengths: {', '.join(strengths) or 'none measured'}. "
            f"Weaknesses: {', '.join(weaknesses) or 'none measured'}. "
            f"Missing data: {', '.join(missing) or 'none'}."
            )
