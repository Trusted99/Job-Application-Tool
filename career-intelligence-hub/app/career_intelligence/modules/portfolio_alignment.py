"""Portfolio artifact lifecycle and evidence-backed opportunity alignment."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob, Employer, JobRole, PortfolioArtifact, Problem, ProjectExecutionPlan,
    ProjectExecutionTask, ProjectPortfolioEvidence, ProjectRecommendationEvidence,
    Skill, Technology,
)


STATUSES = {"planned", "in_progress", "produced", "published", "verified"}
_ORDER = {status: index for index, status in enumerate(("planned", "in_progress", "produced", "published", "verified"))}


class PortfolioArtifactService:
    @staticmethod
    def create(db: Session, plan_id: int, *, artifact_type: str, title: str, description: str,
               reference_url: str | None = None, task_id: int | None = None,
               portfolio_evidence_id: int | None = None, artifact_metadata: dict[str, Any] | None = None) -> PortfolioArtifact:
        plan = db.get(ProjectExecutionPlan, plan_id)
        if plan is None:
            raise ValueError("Execution plan not found.")
        if task_id is not None and db.get(ProjectExecutionTask, task_id) is None:
            raise ValueError("Execution task not found.")
        artifact = PortfolioArtifact(plan_id=plan.id, recommendation_id=plan.recommendation_id,
            task_id=task_id, portfolio_evidence_id=portfolio_evidence_id, artifact_type=artifact_type,
            title=title, description=description, reference_url=reference_url,
            artifact_metadata=artifact_metadata or {}, status="planned")
        db.add(artifact)
        db.commit()
        db.refresh(artifact)
        return artifact

    @staticmethod
    def transition(db: Session, artifact_id: int, status: str, *, status_note: str | None = None,
                   verification_reference: str | None = None) -> PortfolioArtifact:
        if status not in STATUSES:
            raise ValueError(f"Unknown artifact status: {status}")
        artifact = db.get(PortfolioArtifact, artifact_id)
        if artifact is None:
            raise ValueError("Portfolio artifact not found.")
        if _ORDER[status] < _ORDER[artifact.status]:
            raise ValueError("Artifact statuses cannot move backwards.")
        if status == "published" and not artifact.reference_url:
            raise ValueError("A reference URL is required before publishing an artifact.")
        if status in {"published", "verified"} and artifact.status not in {"produced", "published", "verified"}:
            raise ValueError("An artifact must be produced before publication or verification.")
        if status == "verified" and not verification_reference:
            raise ValueError("Explicit verification reference is required.")
        now = datetime.now(timezone.utc)
        artifact.status = status
        artifact.status_note = status_note
        if status == "produced" and artifact.produced_at is None:
            artifact.produced_at = now
        if status == "published" and artifact.published_at is None:
            artifact.published_at = now
        if status == "verified":
            artifact.verified_at = now
            artifact.verification_reference = verification_reference
        db.commit()
        db.refresh(artifact)
        return artifact


class PortfolioAlignmentService:
    @staticmethod
    def readiness(db: Session, plan_id: int) -> dict[str, Any]:
        artifacts = list(db.scalars(select(PortfolioArtifact).where(PortfolioArtifact.plan_id == plan_id)).all())
        produced = [item for item in artifacts if item.status in {"produced", "published", "verified"}]
        counts = {artifact_type: {status: sum(item.artifact_type == artifact_type and item.status == status for item in artifacts)
                                  for status in STATUSES} for artifact_type in sorted({item.artifact_type for item in artifacts})}
        required_types = {"feature_demo", "architecture", "testing", "repository"}
        present = {item.artifact_type for item in produced}
        return {"plan_id": plan_id, "indicators": {
            "implementation_evidence_produced": any(item.artifact_type in {"feature_demo", "source_code"} for item in produced),
            "tests_evidence_produced": any(item.artifact_type == "testing" for item in produced),
            "documentation_produced": any(item.artifact_type in {"documentation", "architecture"} for item in produced),
            "repository_published": any(item.artifact_type == "repository" and item.status in {"published", "verified"} for item in artifacts),
            "demonstration_available": any(item.artifact_type in {"feature_demo", "walkthrough", "deployment"} and item.status in {"published", "verified"} for item in artifacts),
            "architecture_documented": any(item.artifact_type == "architecture" and item.status in {"produced", "published", "verified"} for item in artifacts),
        }, "artifact_counts": counts, "outstanding_types": sorted(required_types - present),
        "artifact_ids": [item.id for item in artifacts]}

    @staticmethod
    def report(db: Session, plan_id: int) -> dict[str, Any]:
        plan = db.get(ProjectExecutionPlan, plan_id)
        if plan is None:
            raise ValueError("Execution plan not found.")
        evidence = list(db.scalars(select(ProjectRecommendationEvidence).where(
            ProjectRecommendationEvidence.recommendation_id == plan.recommendation_id)).all())
        artifacts = list(db.scalars(select(PortfolioArtifact).where(PortfolioArtifact.plan_id == plan_id)).all())
        jobs = _rows(db, CanonicalJob, {item.canonical_job_id for item in evidence if item.canonical_job_id}, "id", "title")
        employers = _rows(db, Employer, {item.employer_id for item in evidence if item.employer_id}, "id", "name")
        roles = _rows(db, JobRole, {item.job_role_id for item in evidence if item.job_role_id}, "id", "title")
        problems = _rows(db, Problem, {item.problem_id for item in evidence if item.problem_id}, "id", "title")
        skills = _rows(db, Skill, {item.skill_id for item in evidence if item.skill_id}, "id", "name")
        technologies = _rows(db, Technology, {item.technology_id for item in evidence if item.technology_id}, "id", "name")
        produced_ids = {item.id for item in artifacts if item.status in {"produced", "published", "verified"}}
        task_ids = {item.task_id for item in artifacts if item.id in produced_ids and item.task_id}
        task_rows = list(db.scalars(select(ProjectExecutionTask).where(ProjectExecutionTask.id.in_(task_ids))).all()) if task_ids else []
        demonstrated_skills = _rows(db, Skill, {item.skill_id for item in task_rows if item.skill_id}, "id", "name")
        demonstrated_technologies = _rows(db, Technology, {item.technology_id for item in task_rows if item.technology_id}, "id", "name")
        outstanding = list(db.scalars(select(ProjectPortfolioEvidence).where(
            ProjectPortfolioEvidence.plan_id == plan_id,
            ProjectPortfolioEvidence.status == "planned",
        )).all())
        return {"plan": {"id": plan.id, "recommendation_id": plan.recommendation_id, "version": plan.version, "status": plan.status},
                "market_alignment": {"roles": roles, "jobs": jobs, "employers": employers, "problems": problems,
                                     "skills": skills, "technologies": technologies,
                                     "evidence_ids": [item.id for item in evidence],
                                     "observed_vs_inferred": {"observed": sum(item.evidence_kind == "observed" for item in evidence),
                                                              "inferred": sum(item.evidence_kind == "inferred" for item in evidence)}},
                "artifacts": [{"id": item.id, "type": item.artifact_type, "title": item.title, "status": item.status,
                               "reference_url": item.reference_url, "verified_at": item.verified_at} for item in artifacts],
                "demonstrated_by_produced_artifacts": {"skills": demonstrated_skills, "technologies": demonstrated_technologies},
                "outstanding_deliverables": [{"id": item.id, "type": item.evidence_type, "description": item.description} for item in outstanding],
                "readiness": PortfolioAlignmentService.readiness(db, plan_id),
                "interpretation": {"note": "Produced artifacts demonstrate project outputs only; they do not prove candidate proficiency, readiness or employability."}}


def _rows(db: Session, model, ids: set[int], id_field: str, name_field: str) -> list[dict[str, Any]]:
    if not ids:
        return []
    return [{"id": getattr(row, id_field), "name": getattr(row, name_field)} for row in db.scalars(select(model).where(getattr(model, id_field).in_(ids))).all()]
