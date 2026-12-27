"""Dynamic learning paths derived from project recommendation requirements."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    LearningObjective, LearningObjectiveDependency, LearningPath,
    ProjectRecommendation, ProjectRecommendationEvidence, Skill, Technology,
)


@dataclass(frozen=True)
class LearningPathConfig:
    prerequisites: dict[str, list[str]] = field(default_factory=dict)
    default_effort: str = "2-4 weeks"


class LearningPathService:
    @classmethod
    def generate_for_recommendation(cls, db: Session, recommendation_id: int, *,
                                    config: LearningPathConfig | None = None) -> LearningPath:
        config = config or LearningPathConfig()
        recommendation = db.get(ProjectRecommendation, recommendation_id)
        if recommendation is None:
            raise ValueError("Project recommendation not found.")
        requirements = _requirements(db, recommendation)
        keys = set(requirements)
        graph, missing = _validated_graph(config.prerequisites, keys)
        order = _topological_order(graph)
        path = db.scalar(select(LearningPath).where(LearningPath.recommendation_id == recommendation_id))
        if path is None:
            path = LearningPath(recommendation_id=recommendation_id,
                                title=f"Learning path: {recommendation.title}",
                                description=f"A practical sequence for completing {recommendation.title}.",
                                status="draft", estimated_effort=config.default_effort)
            db.add(path)
            db.flush()
        else:
            path.last_refreshed_at = func.now()
            path.estimated_effort = config.default_effort
        path.generation_metadata = {"missing_prerequisites": missing, "requirement_count": len(requirements)}
        active_by_key: dict[str, LearningObjective] = {}
        for objective in path.objectives:
            if objective.is_active:
                active_by_key[_objective_key(objective)] = objective
                objective.is_active = False
        for key, requirement in requirements.items():
            objective = active_by_key.get(key)
            if objective is None:
                objective = LearningObjective(learning_path_id=path.id, skill_id=requirement["skill_id"],
                    technology_id=requirement["technology_id"], title=f"Learn {requirement['name']}",
                    rationale=requirement["rationale"], requirement_kind=requirement["kind"],
                    priority=requirement["priority"], practical_exercise=f"Build a small exercise using {requirement['name']}.",
                    expected_output=f"A working {requirement['name']} exercise with documented decisions.",
                    demonstration_criteria=f"Explain and demonstrate the {requirement['name']} implementation and trade-offs.",
                    project_application=f"Apply {requirement['name']} to the recommended project deliverables.",
                    completion_criteria="Exercise runs, is documented, and can be demonstrated independently.",
                    estimated_effort="3-5 days", evidence_ids=requirement["evidence_ids"], is_active=True)
                db.add(objective)
                db.flush()
            else:
                objective.is_active = True
                objective.rationale = requirement["rationale"]
                objective.requirement_kind = requirement["kind"]
                objective.priority = requirement["priority"]
                objective.evidence_ids = requirement["evidence_ids"]
            objective.stage_order = order.get(key, 1)
        db.flush()
        db.execute(delete(LearningObjectiveDependency).where(
            LearningObjectiveDependency.objective_id.in_([item.id for item in path.objectives])
        ))
        active_objectives = list(db.scalars(select(LearningObjective).where(
            LearningObjective.learning_path_id == path.id, LearningObjective.is_active.is_(True)
        )).all())
        by_key = {_objective_key(item): item for item in active_objectives}
        for key, prerequisites in graph.items():
            objective = by_key.get(key)
            if objective is None:
                continue
            for prerequisite in prerequisites:
                prerequisite_objective = by_key.get(prerequisite)
                if prerequisite_objective is not None:
                    db.add(LearningObjectiveDependency(objective_id=objective.id, prerequisite_id=prerequisite_objective.id))
        db.commit()
        db.refresh(path)
        return path

    @staticmethod
    def report(db: Session, learning_path_id: int) -> dict[str, Any]:
        path = db.get(LearningPath, learning_path_id)
        if path is None:
            raise ValueError("Learning path not found.")
        return {"learning_path": {"id": path.id, "recommendation_id": path.recommendation_id,
                                  "title": path.title, "description": path.description,
                                  "status": path.status, "estimated_effort": path.estimated_effort,
                                  "generation_metadata": path.generation_metadata},
                "objectives": [{"id": objective.id, "title": objective.title,
                                "skill_id": objective.skill_id, "technology_id": objective.technology_id,
                                "requirement_kind": objective.requirement_kind,
                                "priority": objective.priority, "stage_order": objective.stage_order,
                                "rationale": objective.rationale, "evidence_ids": objective.evidence_ids,
                                "prerequisite_ids": [item.prerequisite_id for item in objective.prerequisites],
                                "practical_exercise": objective.practical_exercise,
                                "expected_output": objective.expected_output,
                                "demonstration_criteria": objective.demonstration_criteria,
                                "project_application": objective.project_application,
                                "completion_criteria": objective.completion_criteria,
                                "estimated_effort": objective.estimated_effort,
                                "is_active": objective.is_active} for objective in path.objectives],
                "interpretation": {"note": "Objectives are plans for learning and demonstration; no completion or proficiency is inferred."}}


def _requirements(db: Session, recommendation: ProjectRecommendation) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for evidence in recommendation.evidence:
        if evidence.skill_id is None and evidence.technology_id is None:
            continue
        key = f"skill:{evidence.skill_id}" if evidence.skill_id is not None else f"technology:{evidence.technology_id}"
        if key not in grouped:
            if evidence.skill_id is not None:
                name = db.scalar(select(Skill.name).where(Skill.id == evidence.skill_id)) or f"skill {evidence.skill_id}"
            else:
                name = db.scalar(select(Technology.name).where(Technology.id == evidence.technology_id)) or f"technology {evidence.technology_id}"
            grouped[key] = {"skill_id": evidence.skill_id, "technology_id": evidence.technology_id,
                            "name": name, "kind": evidence.evidence_kind, "priority": 1,
                            "evidence_ids": [], "rationale": evidence.requirement_reason or "Required by the market-backed project recommendation."}
        item = grouped[key]
        item["evidence_ids"].append(evidence.id)
        item["priority"] += 1
        if evidence.evidence_kind == "observed":
            item["kind"] = "observed"
    return grouped


def _validated_graph(prerequisites: dict[str, list[str]], keys: set[str]) -> tuple[dict[str, list[str]], list[str]]:
    graph = {key: list(prerequisites.get(key, [])) for key in keys}
    missing = sorted({item for values in graph.values() for item in values if item not in keys})
    graph = {key: [item for item in values if item in keys] for key, values in graph.items()}
    states: dict[str, int] = {}

    def visit(key: str) -> None:
        if states.get(key) == 1:
            raise ValueError("Circular learning prerequisite dependency detected.")
        if states.get(key) == 2:
            return
        states[key] = 1
        for prerequisite in graph[key]:
            visit(prerequisite)
        states[key] = 2

    for key in graph:
        visit(key)
    return graph, missing


def _topological_order(graph: dict[str, list[str]]) -> dict[str, int]:
    memo: dict[str, int] = {}

    def depth(key: str) -> int:
        if key not in memo:
            memo[key] = 1 + max((depth(item) for item in graph[key]), default=0)
        return memo[key]

    for key in graph:
        depth(key)
    return memo


def _objective_key(objective: LearningObjective) -> str:
    return f"skill:{objective.skill_id}" if objective.skill_id is not None else f"technology:{objective.technology_id}"
