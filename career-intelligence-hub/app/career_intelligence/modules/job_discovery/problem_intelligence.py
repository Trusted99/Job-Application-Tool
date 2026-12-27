"""Evidence-first problem intelligence over collected job-market records."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob, Employer, JobRole, Problem, ProblemEvidence, Skill, Technology,
)
from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod


def normalize_problem_title(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.casefold())).strip()


class ProblemService:
    @staticmethod
    def create_or_get(db: Session, title: str, *, description: str | None = None,
                      problem_category: str | None = None, relevant_industry: str | None = None,
                      confidence: float | None = None, evidence_strength: str | None = None,
                      is_active: bool = True) -> Problem:
        clean = title.strip()
        if not clean:
            raise ValueError("Problem title cannot be empty.")
        normalized = normalize_problem_title(clean)
        problem = db.scalar(select(Problem).where(
            Problem.normalized_title == normalized,
            Problem.problem_category == problem_category,
        ))
        if problem is None:
            problem = Problem(title=clean, normalized_title=normalized, description=description,
                              problem_category=problem_category, relevant_industry=relevant_industry,
                              confidence=confidence, evidence_strength=evidence_strength,
                              is_active=is_active)
            db.add(problem)
        else:
            problem.last_observed_at = func.now()
            if problem.description is None and description:
                problem.description = description
            if problem.relevant_industry is None and relevant_industry:
                problem.relevant_industry = relevant_industry
            if confidence is not None and (problem.confidence is None or confidence > problem.confidence):
                problem.confidence = confidence
            if evidence_strength and not problem.evidence_strength:
                problem.evidence_strength = evidence_strength
        db.flush()
        return problem

    @staticmethod
    def add_evidence(db: Session, problem_id: int, *, canonical_job_id: int | None = None,
                     source_listing_id: int | None = None, employer_id: int | None = None,
                     skill_id: int | None = None, technology_id: int | None = None,
                     job_role_id: int | None = None, career_track_id: int | None = None,
                     evidence_text: str | None = None, evidence_kind: str = "observed",
                     source_payload: dict[str, Any] | None = None, confidence: float | None = None,
                     observed_at=None) -> ProblemEvidence:
        if evidence_kind not in {"observed", "interpreted"}:
            raise ValueError("evidence_kind must be 'observed' or 'interpreted'.")
        problem = db.get(Problem, problem_id)
        if problem is None:
            raise ValueError("Problem not found.")
        evidence = ProblemEvidence(problem_id=problem_id, canonical_job_id=canonical_job_id,
                                   source_listing_id=source_listing_id, employer_id=employer_id,
                                   skill_id=skill_id, technology_id=technology_id,
                                   job_role_id=job_role_id, career_track_id=career_track_id,
                                   evidence_text=evidence_text, evidence_kind=evidence_kind,
                                   source_payload=source_payload or {}, confidence=confidence)
        if observed_at is not None:
            evidence.observed_at = observed_at
        db.add(evidence)
        db.flush()
        if observed_at is not None:
            problem.last_observed_at = observed_at
        db.commit()
        db.refresh(evidence)
        return evidence


class ProblemDemandService:
    @staticmethod
    def frequency(db: Session, *, period: DemandPeriod | None = None,
                  problem_id: int | None = None) -> list[dict[str, Any]]:
        statement = (select(Problem.id, Problem.title,
                            func.count(distinct(ProblemEvidence.canonical_job_id)).label("job_count"),
                            func.count(ProblemEvidence.id).label("evidence_count"),
                            func.count(distinct(ProblemEvidence.employer_id)).label("employer_count"))
                     .join(ProblemEvidence, ProblemEvidence.problem_id == Problem.id)
                     .where(Problem.is_active.is_(True))
                     .group_by(Problem.id, Problem.title))
        statement = _evidence_period(statement, period)
        if problem_id is not None:
            statement = statement.where(Problem.id == problem_id)
        rows = db.execute(statement.order_by(func.count(distinct(ProblemEvidence.canonical_job_id)).desc(), Problem.title)).all()
        return [_frequency_result(db, row, period) for row in rows]

    @staticmethod
    def recurring_across_employers(db: Session, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        return [item for item in ProblemDemandService.frequency(db, period=period) if item["employer_count"] > 1]

    @staticmethod
    def by_employer(db: Session, employer_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        statement = select(Problem.id, Problem.title).join(ProblemEvidence).where(
            Problem.is_active.is_(True), ProblemEvidence.employer_id == employer_id
        ).distinct()
        statement = _evidence_period(statement, period)
        return [_frequency_result(db, row, period, employer_id=employer_id)
                for row in db.execute(statement.order_by(Problem.title)).all()]

    @staticmethod
    def by_role(db: Session, job_role_id: int, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        statement = select(Problem.id, Problem.title).join(ProblemEvidence).where(
            Problem.is_active.is_(True), ProblemEvidence.job_role_id == job_role_id
        ).distinct()
        statement = _evidence_period(statement, period)
        return [_frequency_result(db, row, period, job_role_id=job_role_id)
                for row in db.execute(statement.order_by(Problem.title)).all()]

    @staticmethod
    def by_location(db: Session, location: str, *, period: DemandPeriod | None = None) -> list[dict[str, Any]]:
        statement = (select(Problem.id, Problem.title).join(ProblemEvidence).join(
            CanonicalJob, CanonicalJob.id == ProblemEvidence.canonical_job_id
        ).where(Problem.is_active.is_(True), func.lower(CanonicalJob.location).contains(location.casefold())).distinct())
        statement = _evidence_period(statement, period)
        return [_frequency_result(db, row, period, location=location)
                for row in db.execute(statement.order_by(Problem.title)).all()]

    @staticmethod
    def associated_attributes(db: Session, problem_id: int, *, period: DemandPeriod | None = None) -> dict[str, list[dict[str, Any]]]:
        evidence = select(ProblemEvidence).where(ProblemEvidence.problem_id == problem_id)
        evidence = _evidence_period(evidence, period)
        rows = db.scalars(evidence).all()
        skill_ids = {row.skill_id for row in rows if row.skill_id is not None}
        technology_ids = {row.technology_id for row in rows if row.technology_id is not None}
        skills = db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(skill_ids))).all() if skill_ids else []
        technologies = db.execute(select(Technology.id, Technology.name).where(Technology.id.in_(technology_ids))).all() if technology_ids else []
        return {"skills": [{"id": row[0], "name": row[1]} for row in skills],
                "technologies": [{"id": row[0], "name": row[1]} for row in technologies]}

    @staticmethod
    def trend(db: Session, problem_id: int, current: DemandPeriod, previous: DemandPeriod) -> dict[str, Any]:
        current_result = ProblemDemandService.frequency(db, period=current, problem_id=problem_id)
        previous_result = ProblemDemandService.frequency(db, period=previous, problem_id=problem_id)
        current_count = current_result[0]["job_count"] if current_result else 0
        previous_count = previous_result[0]["job_count"] if previous_result else 0
        return {"problem_id": problem_id, "current_job_count": current_count,
                "previous_job_count": previous_count,
                "change": current_count - previous_count,
                "direction": "increasing" if current_count > previous_count else "decreasing" if current_count < previous_count else "unchanged"}


class ProblemReportService:
    @staticmethod
    def report(db: Session, problem_id: int, *, period: DemandPeriod | None = None) -> dict[str, Any]:
        problem = db.get(Problem, problem_id)
        if problem is None:
            raise ValueError("Problem not found.")
        evidence_query = select(ProblemEvidence).where(ProblemEvidence.problem_id == problem_id)
        evidence_query = _evidence_period(evidence_query, period)
        evidence = db.scalars(evidence_query.order_by(ProblemEvidence.observed_at)).all()
        frequency = ProblemDemandService.frequency(db, period=period, problem_id=problem_id)
        employer_ids = {item.employer_id for item in evidence if item.employer_id is not None}
        role_ids = {item.job_role_id for item in evidence if item.job_role_id is not None}
        job_ids = {item.canonical_job_id for item in evidence if item.canonical_job_id is not None}
        employers = db.execute(select(Employer.id, Employer.name).where(Employer.id.in_(employer_ids))).all() if employer_ids else []
        roles = db.execute(select(JobRole.id, JobRole.title).where(JobRole.id.in_(role_ids))).all() if role_ids else []
        locations = db.execute(select(CanonicalJob.location, func.count(distinct(CanonicalJob.id))).where(
            CanonicalJob.id.in_(job_ids), CanonicalJob.location.is_not(None)
        ).group_by(CanonicalJob.location)) .all() if job_ids else []
        return {
            "problem": {"id": problem.id, "title": problem.title, "category": problem.problem_category,
                        "industry": problem.relevant_industry, "confidence": problem.confidence,
                        "evidence_strength": problem.evidence_strength, "is_active": problem.is_active},
            "observed": {"frequency": frequency[0] if frequency else {"job_count": 0, "evidence_count": 0},
                         "attributes": ProblemDemandService.associated_attributes(db, problem_id, period=period),
                         "employers": [{"id": item[0], "name": item[1]} for item in employers],
                         "roles": [{"id": item[0], "title": item[1]} for item in roles],
                         "locations": [{"value": item[0], "job_count": item[1]} for item in locations],
                         "evidence": [{"id": item.id, "job_id": item.canonical_job_id,
                                       "source_listing_id": item.source_listing_id,
                                       "employer_id": item.employer_id, "evidence_kind": item.evidence_kind,
                                       "text": item.evidence_text} for item in evidence]},
            "interpretation": {"note": "Evidence is observed in job-market records; it does not prove an employer's internal problem.",
                               "period": {"since": period.since.isoformat() if period and period.since else None,
                                          "until": period.until.isoformat() if period and period.until else None}},
        }


def _evidence_period(statement, period: DemandPeriod | None):
    if period and period.since:
        statement = statement.where(ProblemEvidence.observed_at >= period.since)
    if period and period.until:
        statement = statement.where(ProblemEvidence.observed_at <= period.until)
    return statement


def _frequency_result(db: Session, row, period: DemandPeriod | None, *, employer_id: int | None = None,
                      job_role_id: int | None = None, location: str | None = None) -> dict[str, Any]:
    statement = select(ProblemEvidence).where(ProblemEvidence.problem_id == row[0])
    if employer_id is not None:
        statement = statement.where(ProblemEvidence.employer_id == employer_id)
    if job_role_id is not None:
        statement = statement.where(ProblemEvidence.job_role_id == job_role_id)
    if location is not None:
        statement = statement.join(CanonicalJob, CanonicalJob.id == ProblemEvidence.canonical_job_id).where(
            func.lower(CanonicalJob.location).contains(location.casefold())
        )
    statement = _evidence_period(statement, period)
    evidence = db.scalars(statement).all()
    return {"problem_id": row[0], "title": row[1],
            "job_count": len({item.canonical_job_id for item in evidence if item.canonical_job_id is not None}),
            "evidence_count": len(evidence),
            "employer_count": len({item.employer_id for item in evidence if item.employer_id is not None}),
            "job_ids": sorted({item.canonical_job_id for item in evidence if item.canonical_job_id is not None}),
            "employer_ids": sorted({item.employer_id for item in evidence if item.employer_id is not None}),
            "evidence_ids": [item.id for item in evidence]}
