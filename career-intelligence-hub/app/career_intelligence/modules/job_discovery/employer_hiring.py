"""Employer-level hiring intelligence derived only from observed job records."""

from __future__ import annotations

from typing import Any
from itertools import combinations

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob,
    CanonicalJobSkill,
    CanonicalJobTechnology,
    Employer,
    JobAttributeEvidence,
    JobRole,
    JobRoleMatch,
    Skill,
    SourceListing,
    Technology,
)
from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod


class EmployerHiringService:
    """Read-only aggregations over an employer's persisted hiring evidence."""

    @staticmethod
    def activity(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> dict[str, Any]:
        jobs = list(db.scalars(_jobs_query(employer_id, period=period)).all())
        job_ids = [job.id for job in jobs]
        recent_ids = _recent_job_ids(db, job_ids, period)
        role_rows = db.execute(
            select(JobRole.id, JobRole.title, func.count(distinct(JobRoleMatch.canonical_job_id)), JobRole.career_track_id)
            .join(JobRoleMatch, JobRoleMatch.job_role_id == JobRole.id)
            .where(JobRoleMatch.canonical_job_id.in_(job_ids))
            .group_by(JobRole.id, JobRole.title)
            .order_by(func.count(distinct(JobRoleMatch.canonical_job_id)).desc(), JobRole.title)
        ).all() if job_ids else []
        return {
            "employer_id": employer_id,
            "total_known_jobs": len(jobs),
            "active_jobs": sum(job.is_active for job in jobs),
            "inactive_jobs": sum(not job.is_active for job in jobs),
            "unknown_status_jobs": 0,
            "job_ids": job_ids,
            "recent_job_ids": recent_ids,
            "distinct_roles": len(role_rows),
            "roles": [{"id": row[0], "title": row[1], "job_count": row[2], "career_track_id": row[3]} for row in role_rows],
            "countries": _dimension(db, CanonicalJob.country, job_ids),
            "locations": _dimension(db, CanonicalJob.location, job_ids),
        }

    @staticmethod
    def skill_demand(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        job_filter = _jobs_query(employer_id, period=period).subquery()
        rows = db.execute(
            select(Skill.id, Skill.name, func.count(distinct(CanonicalJobSkill.canonical_job_id)))
            .join(CanonicalJobSkill, CanonicalJobSkill.skill_id == Skill.id)
            .join(job_filter, job_filter.c.id == CanonicalJobSkill.canonical_job_id)
            .group_by(Skill.id, Skill.name)
            .order_by(func.count(distinct(CanonicalJobSkill.canonical_job_id)).desc(), Skill.name)
        ).all()
        return [_attribute_result(db, "skill", row, employer_id, period) for row in rows]

    @staticmethod
    def technology_demand(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        job_filter = _jobs_query(employer_id, period=period).subquery()
        rows = db.execute(
            select(Technology.id, Technology.name, func.count(distinct(CanonicalJobTechnology.canonical_job_id)))
            .join(CanonicalJobTechnology, CanonicalJobTechnology.technology_id == Technology.id)
            .join(job_filter, job_filter.c.id == CanonicalJobTechnology.canonical_job_id)
            .group_by(Technology.id, Technology.name)
            .order_by(func.count(distinct(CanonicalJobTechnology.canonical_job_id)).desc(), Technology.name)
        ).all()
        return [_attribute_result(db, "technology", row, employer_id, period) for row in rows]

    @staticmethod
    def repeated_roles(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        job_filter = _jobs_query(employer_id, period=period).subquery()
        rows = db.execute(
            select(JobRole.id, JobRole.title, func.count(distinct(JobRoleMatch.canonical_job_id)), JobRole.career_track_id)
            .join(JobRoleMatch, JobRoleMatch.job_role_id == JobRole.id)
            .join(job_filter, job_filter.c.id == JobRoleMatch.canonical_job_id)
            .group_by(JobRole.id, JobRole.title)
            .order_by(func.count(distinct(JobRoleMatch.canonical_job_id)).desc(), JobRole.title)
        ).all()
        return [{"id": row[0], "title": row[1], "career_track_id": row[3], "job_count": row[2],
                 "job_ids": _role_job_ids(db, employer_id, row[0], period)} for row in rows]

    @staticmethod
    def role_skill_demand(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        """Return role-specific skill counts; repeated skills are visible across role rows."""
        job_filter = _jobs_query(employer_id, period=period).subquery()
        rows = db.execute(
            select(JobRole.id, JobRole.title, Skill.id, Skill.name,
                   func.count(distinct(CanonicalJobSkill.canonical_job_id)))
            .join(JobRoleMatch, JobRoleMatch.job_role_id == JobRole.id)
            .join(job_filter, job_filter.c.id == JobRoleMatch.canonical_job_id)
            .join(CanonicalJobSkill, CanonicalJobSkill.canonical_job_id == JobRoleMatch.canonical_job_id)
            .join(Skill, Skill.id == CanonicalJobSkill.skill_id)
            .group_by(JobRole.id, JobRole.title, Skill.id, Skill.name)
            .order_by(JobRole.title, func.count(distinct(CanonicalJobSkill.canonical_job_id)).desc(), Skill.name)
        ).all()
        return [{"role_id": row[0], "role_title": row[1], "skill_id": row[2],
                 "skill_name": row[3], "job_count": row[4],
                 "job_ids": _role_skill_job_ids(db, employer_id, row[0], row[2], period)} for row in rows]

    @staticmethod
    def shared_skills(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        """Skills observed in more than one matched career role for this employer."""
        job_filter = _jobs_query(employer_id, period=period).subquery()
        rows = db.execute(
            select(Skill.id, Skill.name,
                   func.count(distinct(JobRoleMatch.job_role_id)),
                   func.count(distinct(CanonicalJobSkill.canonical_job_id)))
            .join(CanonicalJobSkill, CanonicalJobSkill.skill_id == Skill.id)
            .join(job_filter, job_filter.c.id == CanonicalJobSkill.canonical_job_id)
            .join(JobRoleMatch, JobRoleMatch.canonical_job_id == CanonicalJobSkill.canonical_job_id)
            .group_by(Skill.id, Skill.name)
            .having(func.count(distinct(JobRoleMatch.job_role_id)) > 1)
            .order_by(func.count(distinct(JobRoleMatch.job_role_id)).desc(), Skill.name)
        ).all()
        return [{"skill_id": row[0], "skill_name": row[1], "role_count": row[2], "job_count": row[3],
                 "job_ids": _attribute_result(db, "skill", (row[0], row[1], row[3]), employer_id, period)["job_ids"]}
                for row in rows]

    @staticmethod
    def skill_combinations(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        """Return recurring pairs of skills; this is an observed co-occurrence, not a causal claim."""
        jobs = list(db.scalars(_jobs_query(employer_id, period=period)).all())
        counts: dict[tuple[int, int], list[int]] = {}
        names: dict[int, str] = {}
        for job in jobs:
            links = db.scalars(select(CanonicalJobSkill).where(CanonicalJobSkill.canonical_job_id == job.id)).all()
            skill_ids = sorted({link.skill_id for link in links})
            for link in links:
                names[link.skill_id] = link.skill.name
            for pair in combinations(skill_ids, 2):
                counts.setdefault(pair, []).append(job.id)
        return [{"skills": [names[pair[0]], names[pair[1]]], "job_count": len(ids), "job_ids": sorted(ids)}
                for pair, ids in sorted(counts.items(), key=lambda item: (-len(item[1]), item[0]))]

    @staticmethod
    def compare_periods(db: Session, employer_id: int, current: DemandPeriod,
                        previous: DemandPeriod) -> dict[str, Any]:
        current_count = EmployerHiringService.activity(db, employer_id, period=current)["total_known_jobs"]
        previous_count = EmployerHiringService.activity(db, employer_id, period=previous)["total_known_jobs"]
        return {"current_job_count": current_count, "previous_job_count": previous_count,
                "change": current_count - previous_count}

    @staticmethod
    def report(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> dict[str, Any]:
        employer = db.get(Employer, employer_id)
        if employer is None:
            raise ValueError(f"Employer {employer_id} was not found.")
        return {
            "employer": {"id": employer.id, "name": employer.name, "country": employer.country,
                         "website_domain": employer.website_domain},
            "observed": {
                "activity": EmployerHiringService.activity(db, employer_id, period=period),
                "skills": EmployerHiringService.skill_demand(db, employer_id, period=period),
                "technologies": EmployerHiringService.technology_demand(db, employer_id, period=period),
                "roles": EmployerHiringService.repeated_roles(db, employer_id, period=period),
                "role_skills": EmployerHiringService.role_skill_demand(db, employer_id, period=period),
                "shared_skills": EmployerHiringService.shared_skills(db, employer_id, period=period),
                "skill_combinations": EmployerHiringService.skill_combinations(db, employer_id, period=period),
            },
            "interpretation": {
                "basis": "Aggregations of persisted canonical jobs, role matches and attribute evidence; no causation inferred.",
                "period": {"since": period.since.isoformat() if period and period.since else None,
                           "until": period.until.isoformat() if period and period.until else None},
            },
        }


def _jobs_query(employer_id: int, *, period: DemandPeriod | None = None):
    statement = select(CanonicalJob).where(CanonicalJob.employer_id == employer_id)
    if period and period.since:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted >= period.since)
    if period and period.until:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted <= period.until)
    return statement


def _recent_job_ids(db: Session, job_ids: list[int], period: DemandPeriod | None) -> list[int]:
    if not job_ids:
        return []
    statement = select(SourceListing.canonical_job_id).where(
        SourceListing.canonical_job_id.in_(job_ids), SourceListing.date_last_seen.is_not(None)
    )
    if period and period.since:
        statement = statement.where(SourceListing.date_last_seen >= period.since)
    if period and period.until:
        statement = statement.where(SourceListing.date_last_seen <= period.until)
    return list(db.scalars(statement.distinct().order_by(SourceListing.canonical_job_id)).all())


def _dimension(db: Session, column, job_ids: list[int]) -> list[dict[str, Any]]:
    if not job_ids:
        return []
    rows = db.execute(
        select(column.label("value"), func.count(distinct(CanonicalJob.id)))
        .where(CanonicalJob.id.in_(job_ids), column.is_not(None))
        .group_by(column).order_by(func.count(distinct(CanonicalJob.id)).desc(), column)
    ).all()
    return [{"value": row[0], "job_count": row[1],
             "job_ids": list(db.scalars(select(CanonicalJob.id).where(CanonicalJob.id.in_(job_ids), column == row[0]).order_by(CanonicalJob.id)).all())}
            for row in rows]


def _attribute_result(db: Session, kind: str, row, employer_id: int, period: DemandPeriod | None) -> dict[str, Any]:
    column = CanonicalJobSkill.skill_id if kind == "skill" else CanonicalJobTechnology.technology_id
    association = CanonicalJobSkill if kind == "skill" else CanonicalJobTechnology
    statement = select(CanonicalJob.id).join(association, association.canonical_job_id == CanonicalJob.id).where(
        CanonicalJob.employer_id == employer_id, column == row[0]
    )
    statement = _apply_period(statement, period)
    job_ids = list(db.scalars(statement.distinct().order_by(CanonicalJob.id)).all())
    evidence = db.scalars(select(JobAttributeEvidence.id).where(
        JobAttributeEvidence.canonical_job_id.in_(job_ids),
        (JobAttributeEvidence.skill_id == row[0]) if kind == "skill" else (JobAttributeEvidence.technology_id == row[0])
    ).order_by(JobAttributeEvidence.id)).all()
    return {"id": row[0], "name": row[1], "job_count": row[2], "job_ids": job_ids,
            "evidence_ids": [item for item in evidence]}


def _role_job_ids(db: Session, employer_id: int, role_id: int, period: DemandPeriod | None) -> list[int]:
    statement = select(JobRoleMatch.canonical_job_id).join(CanonicalJob, CanonicalJob.id == JobRoleMatch.canonical_job_id).where(
        CanonicalJob.employer_id == employer_id, JobRoleMatch.job_role_id == role_id
    )
    return list(db.scalars(_apply_period(statement, period).order_by(JobRoleMatch.canonical_job_id)).all())


def _role_skill_job_ids(db: Session, employer_id: int, role_id: int, skill_id: int, period: DemandPeriod | None) -> list[int]:
    statement = select(CanonicalJobSkill.canonical_job_id).join(CanonicalJob, CanonicalJob.id == CanonicalJobSkill.canonical_job_id).join(
        JobRoleMatch, JobRoleMatch.canonical_job_id == CanonicalJob.id
    ).where(CanonicalJob.employer_id == employer_id, JobRoleMatch.job_role_id == role_id,
            CanonicalJobSkill.skill_id == skill_id)
    return list(db.scalars(_apply_period(statement, period).distinct().order_by(CanonicalJobSkill.canonical_job_id)).all())


def _apply_period(statement, period: DemandPeriod | None):
    if period and period.since:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted >= period.since)
    if period and period.until:
        statement = statement.where(CanonicalJob.date_posted.is_not(None), CanonicalJob.date_posted <= period.until)
    return statement
