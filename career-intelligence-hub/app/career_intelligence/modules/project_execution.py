"""Editable execution, testing and demonstration plans for selected projects."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    LearningPath, ProjectExecutionPhase, ProjectExecutionPlan, ProjectExecutionTask,
    ProjectPortfolioEvidence, ProjectRecommendation, ProjectSelection, ProjectTaskDependency,
    ProjectTestActivity,
)


@dataclass(frozen=True)
class ExecutionPlanConfig:
    test_categories: list[str] = field(default_factory=lambda: ["unit", "integration", "data_validation"])
    task_dependencies: dict[str, list[str]] = field(default_factory=dict)
    target_users: list[str] = field(default_factory=list)
    scope_exclusions: list[str] = field(default_factory=lambda: ["External provider integration beyond the recommendation evidence"])
    non_functional_requirements: list[str] = field(default_factory=lambda: ["Documented assumptions", "Reproducible validation"])


class ProjectExecutionService:
    @classmethod
    def create_plan(cls, db: Session, recommendation_id: int, *, config: ExecutionPlanConfig | None = None,
                    start_date: date | None = None, target_date: date | None = None) -> ProjectExecutionPlan:
        config = config or ExecutionPlanConfig()
        recommendation = db.get(ProjectRecommendation, recommendation_id)
        if recommendation is None:
            raise ValueError("Project recommendation not found.")
        selection = db.scalar(select(ProjectSelection).where(
            ProjectSelection.recommendation_id == recommendation_id,
            ProjectSelection.status.in_(["selected", "reconsidered"]),
        ).order_by(ProjectSelection.selected_at.desc(), ProjectSelection.id.desc()))
        if selection is None:
            raise ValueError("A selected recommendation is required before creating an execution plan.")
        graph = _validate_task_graph(config.task_dependencies)
        current = db.scalar(select(ProjectExecutionPlan).where(ProjectExecutionPlan.recommendation_id == recommendation_id, ProjectExecutionPlan.is_current.is_(True)))
        version = (current.version + 1) if current else 1
        if current:
            current.is_current = False
            current.status = "superseded"
        plan = ProjectExecutionPlan(
            recommendation_id=recommendation_id, selection_id=selection.id, version=version, status="planned",
            project_overview=recommendation.description,
            problem_statement=recommendation.recommendation_rationale,
            target_users=config.target_users,
            scope_inclusions=["Market-backed problem and solution scope", *recommendation.expected_deliverables],
            scope_exclusions=config.scope_exclusions,
            functional_requirements=list(recommendation.expected_deliverables),
            non_functional_requirements=config.non_functional_requirements,
            architecture_decisions=[{"decision": "Proposed architecture is to be validated during design.", "basis": "Recommendation context; not an observed employer requirement."}],
            technology_choices=_technology_choices(recommendation),
            expected_deliverables=recommendation.expected_deliverables,
            start_date=start_date, target_date=target_date, is_current=True,
        )
        db.add(plan)
        db.flush()
        learning_path = db.scalar(select(LearningPath).where(LearningPath.recommendation_id == recommendation_id))
        phases = [
            ProjectExecutionPhase(plan_id=plan.id, name="Discovery and design", description="Clarify the evidence-backed problem and proposed design.", order_index=1, estimated_effort="2-4 days", expected_output="Problem brief and design decision record."),
            ProjectExecutionPhase(plan_id=plan.id, name="Build and learn", description="Implement the solution while applying relevant learning objectives.", order_index=2, estimated_effort="1-3 weeks", expected_output="Working increments and documented learning outputs."),
            ProjectExecutionPhase(plan_id=plan.id, name="Validate and demonstrate", description="Validate behavior and preserve demonstration evidence.", order_index=3, estimated_effort="3-7 days", expected_output="Test results and portfolio demonstration package."),
        ]
        db.add_all(phases)
        db.flush()
        tasks: dict[str, ProjectExecutionTask] = {}
        for objective in (learning_path.objectives if learning_path else []):
            if not objective.is_active:
                continue
            key = f"learn:{objective.id}"
            tasks[key] = ProjectExecutionTask(phase_id=phases[1].id, learning_objective_id=objective.id,
                skill_id=objective.skill_id, technology_id=objective.technology_id, title=objective.title,
                description=objective.rationale, acceptance_criteria=[objective.completion_criteria],
                estimated_effort=objective.estimated_effort, priority=objective.priority,
                expected_output=objective.expected_output, project_application=objective.project_application,
                demonstration_criteria=objective.demonstration_criteria)
        tasks["deliverables"] = ProjectExecutionTask(phase_id=phases[1].id, title="Implement project deliverables",
            description="Build the recommendation deliverables while learning in context.", acceptance_criteria=["Each scoped deliverable is demonstrably usable"],
            estimated_effort=recommendation.estimated_effort, priority=1, expected_output="Working project increment",
            project_application=recommendation.proposed_solution, demonstration_criteria="Explain the implementation and its evidence-backed purpose.")
        tasks["validate"] = ProjectExecutionTask(phase_id=phases[2].id, title="Validate and package demonstration evidence",
            description="Run relevant tests and preserve outputs for demonstration.", acceptance_criteria=["Relevant test results are recorded", "Demonstration checklist is complete"],
            estimated_effort="3-5 days", priority=1, expected_output="Validation report and portfolio evidence", demonstration_criteria="Demonstrate requirements, decisions and test results.")
        db.add_all(tasks.values())
        db.flush()
        _add_task_dependencies(db, tasks, graph)
        for category in config.test_categories:
            db.add(ProjectTestActivity(plan_id=plan.id, category=category,
                objective=f"Validate the project through {category} testing.",
                acceptance_criteria=[f"{category.capitalize()} criteria are documented and pass for the scoped behavior."],
                expected_evidence=[f"{category} test results", "Relevant logs or screenshots"], is_relevant=True))
        for evidence_type, description, output, guidance in (
            ("feature_demo", "Demonstrate the core feature solving the documented problem.", "Recorded walkthrough or screenshots", "Capture the input, process and measurable output."),
            ("architecture", "Explain key architecture and technology decisions.", "Architecture decision record", "Document alternatives considered and the evidence basis."),
            ("testing", "Preserve validation results.", "Test report with results", "Include scope, outcomes and known limitations."),
            ("repository", "Preserve reproducible source history.", "Repository link and README", "Document setup, assumptions and run instructions."),
        ):
            db.add(ProjectPortfolioEvidence(plan_id=plan.id, evidence_type=evidence_type, description=description, planned_output=output, capture_guidance=guidance))
        db.commit()
        db.refresh(plan)
        return plan

    @staticmethod
    def add_task_dependency(db: Session, task_id: int, prerequisite_task_id: int) -> ProjectTaskDependency:
        if task_id == prerequisite_task_id:
            raise ValueError("A task cannot depend on itself.")
        tasks = list(db.scalars(select(ProjectExecutionTask).join(ProjectExecutionPhase).where(ProjectExecutionPhase.plan_id == db.scalar(select(ProjectExecutionPhase.plan_id).where(ProjectExecutionTask.id == task_id)))).all())
        graph = {item.id: [dependency.prerequisite_task_id for dependency in item.dependencies] for item in tasks}
        graph.setdefault(task_id, []).append(prerequisite_task_id)
        _validate_id_graph(graph)
        dependency = ProjectTaskDependency(task_id=task_id, prerequisite_task_id=prerequisite_task_id)
        db.add(dependency)
        db.commit()
        db.refresh(dependency)
        return dependency

    @staticmethod
    def report(db: Session, plan_id: int) -> dict[str, Any]:
        plan = db.get(ProjectExecutionPlan, plan_id)
        if plan is None:
            raise ValueError("Execution plan not found.")
        return {"plan": {"id": plan.id, "recommendation_id": plan.recommendation_id, "selection_id": plan.selection_id,
                          "version": plan.version, "status": plan.status, "overview": plan.project_overview,
                          "problem_statement": plan.problem_statement, "target_users": plan.target_users,
                          "scope_inclusions": plan.scope_inclusions, "scope_exclusions": plan.scope_exclusions,
                          "functional_requirements": plan.functional_requirements, "non_functional_requirements": plan.non_functional_requirements,
                          "architecture_decisions": plan.architecture_decisions, "technology_choices": plan.technology_choices,
                          "expected_deliverables": plan.expected_deliverables, "is_current": plan.is_current},
                "phases": [{"id": phase.id, "name": phase.name, "order": phase.order_index, "status": phase.status,
                            "tasks": [{"id": task.id, "title": task.title, "status": task.status, "learning_objective_id": task.learning_objective_id,
                                       "skill_id": task.skill_id, "technology_id": task.technology_id,
                                       "acceptance_criteria": task.acceptance_criteria, "expected_output": task.expected_output,
                                       "project_application": task.project_application, "demonstration_criteria": task.demonstration_criteria,
                                       "dependency_ids": [item.prerequisite_task_id for item in task.dependencies]} for task in phase.tasks]} for phase in plan.phases],
                "testing": [{"category": item.category, "objective": item.objective, "acceptance_criteria": item.acceptance_criteria,
                             "expected_evidence": item.expected_evidence, "status": item.status} for item in plan.test_activities],
                "portfolio_evidence": [{"type": item.evidence_type, "description": item.description, "planned_output": item.planned_output,
                                        "capture_guidance": item.capture_guidance, "status": item.status, "actual_evidence": item.actual_evidence} for item in plan.portfolio_evidence],
                "interpretation": {"note": "Architecture decisions and task details are proposed planning artifacts; they are not presented as observed employer requirements."}}


def _technology_choices(recommendation: ProjectRecommendation) -> list[str]:
    return [f"technology:{item.technology_id}" for item in recommendation.evidence if item.technology_id is not None]


def _validate_task_graph(graph: dict[str, list[str]]) -> dict[str, list[str]]:
    all_keys = set(graph) | {value for values in graph.values() for value in values}
    normalized = {key: list(graph.get(key, [])) for key in all_keys}
    _validate_id_graph(normalized)
    return normalized


def _validate_id_graph(graph: dict[Any, list[Any]]) -> None:
    state: dict[Any, int] = {}

    def visit(node: Any) -> None:
        if state.get(node) == 1:
            raise ValueError("Circular task dependency detected.")
        if state.get(node) == 2:
            return
        state[node] = 1
        for dependency in graph.get(node, []):
            visit(dependency)
        state[node] = 2

    for node in graph:
        visit(node)


def _add_task_dependencies(db: Session, tasks: dict[str, ProjectExecutionTask], graph: dict[str, list[str]]) -> None:
    for key, prerequisites in graph.items():
        task = tasks.get(key)
        if task is None:
            continue
        for prerequisite in prerequisites:
            prerequisite_task = tasks.get(prerequisite)
            if prerequisite_task is not None:
                db.add(ProjectTaskDependency(task_id=task.id, prerequisite_task_id=prerequisite_task.id))
