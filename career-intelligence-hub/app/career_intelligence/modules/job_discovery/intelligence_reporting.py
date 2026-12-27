"""Unified, evidence-traceable reporting across the intelligence services."""

from __future__ import annotations

from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob, CanonicalJobSkill, CanonicalJobTechnology, CareerTrack, Employer,
    JobRole, JobRoleMatch, Problem, ProblemEvidence, Skill, Technology,
)
from career_intelligence.modules.job_discovery.employer_hiring import EmployerHiringService
from career_intelligence.modules.job_discovery.market_intelligence import (
    DemandPeriod, JobDemandService, MarketIntelligenceReportService,
)
from career_intelligence.modules.job_discovery.problem_intelligence import (
    ProblemDemandService, ProblemReportService,
)


class UnifiedIntelligenceReportService:
    """Composes existing domain services; it does not duplicate their calculations."""

    @staticmethod
    def market(db: Session, *, period: DemandPeriod | None = None, limit: int = 10) -> dict[str, Any]:
        total_jobs = db.scalar(select(func.count(distinct(CanonicalJob.id))).where(CanonicalJob.is_active.is_(True))) or 0
        return {
            "observed": {
                "job_count": total_jobs,
                "skills": MarketIntelligenceReportService.most_demanded_skills(db, limit, period=period),
                "technologies": MarketIntelligenceReportService.most_demanded_technologies(db, limit, period=period),
                "roles": MarketIntelligenceReportService.most_demanded_roles(db, limit, period=period),
                "employers": MarketIntelligenceReportService.most_demanded_employers(db, limit, period=period),
                "countries": MarketIntelligenceReportService.most_demanded_countries(db, limit, period=period),
                "locations": MarketIntelligenceReportService.most_demanded_locations(db, limit, period=period),
                "problems": ProblemDemandService.frequency(db, period=period)[:limit],
                "missing_data": JobDemandService.missing_data_counts(db, period=period),
            },
            "interpretation": {"basis": "Aggregations of persisted jobs, matches and evidence; no causal claims are made."},
        }

    @staticmethod
    def career_track(db: Session, track_id: int, *, period: DemandPeriod | None = None, limit: int = 10) -> dict[str, Any]:
        track = db.get(CareerTrack, track_id)
        if track is None:
            raise ValueError("Career track not found.")
        roles = list(db.scalars(select(JobRole).where(JobRole.career_track_id == track_id, JobRole.is_active.is_(True))).all())
        role_ids = [role.id for role in roles]
        role_demand = []
        skills: dict[int, dict[str, Any]] = {}
        technologies: dict[int, dict[str, Any]] = {}
        for role in roles:
            role_demand.extend(JobDemandService.role_demand(db, period=period, job_role_id=role.id))
            for item in JobDemandService.skill_demand(db, period=period, job_role_id=role.id):
                _merge_demand(skills, item)
            for item in JobDemandService.technology_demand(db, period=period, job_role_id=role.id):
                _merge_demand(technologies, item)
        job_ids = _track_job_ids(db, role_ids, period)
        employers = _employer_rows(db, job_ids)
        problems = _track_problems(db, role_ids, period)
        return {
            "observed": {
                "career_track": {"id": track.id, "name": track.name},
                "roles": [{"id": role.id, "title": role.title} for role in roles],
                "role_demand": role_demand[:limit],
                "skills": sorted(skills.values(), key=lambda item: (-item["demand_count"], item["name"]))[:limit],
                "technologies": sorted(technologies.values(), key=lambda item: (-item["demand_count"], item["name"]))[:limit],
                "employers": employers,
                "problems": problems[:limit],
                "countries": _job_dimension(db, CanonicalJob.country, job_ids),
                "locations": _job_dimension(db, CanonicalJob.location, job_ids),
                "job_ids": job_ids,
            },
            "interpretation": {"basis": "Role matches and persisted problem evidence associated with this configured career track."},
        }

    @staticmethod
    def employer(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> dict[str, Any]:
        employer = db.get(Employer, employer_id)
        if employer is None:
            raise ValueError("Employer not found.")
        hiring = EmployerHiringService.report(db, employer_id, period=period)
        problems = ProblemDemandService.by_employer(db, employer_id, period=period)
        hiring["observed"]["problems"] = problems
        hiring["observed"]["problem_evidence_ids"] = _problem_evidence_ids(db, employer_id, period)
        return hiring

    @staticmethod
    def problem(db: Session, problem_id: int, *, period: DemandPeriod | None = None) -> dict[str, Any]:
        return ProblemReportService.report(db, problem_id, period=period)

    @staticmethod
    def opportunity(db: Session, canonical_job_id: int) -> dict[str, Any]:
        job = db.get(CanonicalJob, canonical_job_id)
        if job is None:
            raise ValueError("Canonical job not found.")
        role_rows = db.execute(select(JobRole.id, JobRole.title).join(JobRoleMatch).where(
            JobRoleMatch.canonical_job_id == canonical_job_id
        )).all()
        skills = db.execute(select(Skill.id, Skill.name).join(CanonicalJobSkill).where(
            CanonicalJobSkill.canonical_job_id == canonical_job_id
        )).all()
        technologies = db.execute(select(Technology.id, Technology.name).join(CanonicalJobTechnology).where(
            CanonicalJobTechnology.canonical_job_id == canonical_job_id
        )).all()
        evidence = db.scalars(select(ProblemEvidence).where(ProblemEvidence.canonical_job_id == canonical_job_id)).all()
        problem_ids = {item.problem_id for item in evidence}
        return {
            "observed": {
                "job": {"id": job.id, "title": job.title, "employer_id": job.employer_id,
                        "location": job.location, "country": job.country},
                "roles": [{"id": row[0], "title": row[1]} for row in role_rows],
                "skills": [{"id": row[0], "name": row[1]} for row in skills],
                "technologies": [{"id": row[0], "name": row[1]} for row in technologies],
                "problems": [ProblemReportService.report(db, item, period=None)["problem"] for item in problem_ids],
                "problem_evidence_ids": [item.id for item in evidence],
                "evidence_strength": _evidence_strength(evidence),
            },
            "interpretation": {"basis": "Opportunity summary assembled from one canonical job and its persisted associations."},
        }


def _merge_demand(target: dict[int, dict[str, Any]], item: dict[str, Any]) -> None:
    current = target.get(item["id"])
    if current is None:
        target[item["id"]] = dict(item)
    else:
        current["demand_count"] += item["demand_count"]
        current["job_ids"] = sorted(set(current["job_ids"]) | set(item["job_ids"]))


def _track_job_ids(db: Session, role_ids: list[int], period: DemandPeriod | None) -> list[int]:
    if not role_ids:
        return []
    statement = select(CanonicalJob.id).join(JobRoleMatch).where(
        JobRoleMatch.job_role_id.in_(role_ids), CanonicalJob.is_active.is_(True)
    )
    if period and period.since:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted >= period.since)
    if period and period.until:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted <= period.until)
    return list(db.scalars(statement.distinct().order_by(CanonicalJob.id)).all())


def _employer_rows(db: Session, job_ids: list[int]) -> list[dict[str, Any]]:
    if not job_ids:
        return []
    return [{"id": row[0], "name": row[1], "job_ids": list(db.scalars(select(CanonicalJob.id).where(CanonicalJob.employer_id == row[0], CanonicalJob.id.in_(job_ids))).all())}
            for row in db.execute(select(Employer.id, Employer.name).join(CanonicalJob).where(CanonicalJob.id.in_(job_ids)).distinct().order_by(Employer.name)).all()]


def _track_problems(db: Session, role_ids: list[int], period: DemandPeriod | None) -> list[dict[str, Any]]:
    if not role_ids:
        return []
    statement = select(Problem.id).join(ProblemEvidence).where(ProblemEvidence.job_role_id.in_(role_ids)).distinct()
    if period and period.since:
        statement = statement.where(ProblemEvidence.observed_at >= period.since)
    if period and period.until:
        statement = statement.where(ProblemEvidence.observed_at <= period.until)
    return [item for problem_id in db.scalars(statement).all() for item in ProblemDemandService.frequency(db, period=period, problem_id=problem_id)]


def _job_dimension(db: Session, column, job_ids: list[int]) -> list[dict[str, Any]]:
    if not job_ids:
        return []
    return [{"value": row[0], "job_count": row[1], "job_ids": list(db.scalars(select(CanonicalJob.id).where(CanonicalJob.id.in_(job_ids), column == row[0])).all())}
            for row in db.execute(select(column, func.count(distinct(CanonicalJob.id))).where(CanonicalJob.id.in_(job_ids), column.is_not(None)).group_by(column).order_by(func.count(distinct(CanonicalJob.id)).desc())).all()]


def _problem_evidence_ids(db: Session, employer_id: int, period: DemandPeriod | None) -> list[int]:
    statement = select(ProblemEvidence.id).where(ProblemEvidence.employer_id == employer_id)
    if period and period.since:
        statement = statement.where(ProblemEvidence.observed_at >= period.since)
    if period and period.until:
        statement = statement.where(ProblemEvidence.observed_at <= period.until)
    return list(db.scalars(statement.order_by(ProblemEvidence.id)).all())


def _evidence_strength(evidence: list[ProblemEvidence]) -> str:
    if not evidence:
        return "none"
    observed = sum(item.evidence_kind == "observed" for item in evidence)
    return "strong" if observed >= 2 else "moderate" if observed == 1 else "interpreted"
