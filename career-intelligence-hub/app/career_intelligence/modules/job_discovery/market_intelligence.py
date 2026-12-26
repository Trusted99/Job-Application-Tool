from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass
from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from career_intelligence.domain.models import (
    CanonicalJob, CanonicalJobSkill, CanonicalJobTechnology, JobAttributeEvidence,
    JobRole, JobRoleMatch, Skill, Technology,
)


def normalize_attribute_name(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#.]+", " ", value.casefold())).strip()


class JobAttributeService:
    @staticmethod
    def get_or_create_skill(db: Session, name: str, *, category: str | None = None) -> Skill:
        return _get_or_create(db, Skill, name, category)

    @staticmethod
    def get_or_create_technology(db: Session, name: str, *, category: str | None = None) -> Technology:
        return _get_or_create(db, Technology, name, category)

    @staticmethod
    def attach_skill(db: Session, canonical_job_id: int, name: str, *, category: str | None = None,
                     evidence_text: str | None = None, original_payload: dict[str, Any] | None = None,
                     source_listing_id: int | None = None) -> CanonicalJobSkill:
        skill = JobAttributeService.get_or_create_skill(db, name, category=category)
        link = db.scalar(select(CanonicalJobSkill).where(CanonicalJobSkill.canonical_job_id == canonical_job_id, CanonicalJobSkill.skill_id == skill.id))
        if link is None:
            link = CanonicalJobSkill(canonical_job_id=canonical_job_id, skill_id=skill.id)
            db.add(link)
            db.flush()
        if evidence_text:
            db.add(JobAttributeEvidence(canonical_job_id=canonical_job_id, skill_id=skill.id, source_listing_id=source_listing_id, attribute_kind="skill", evidence_text=evidence_text, original_payload=original_payload or {}))
        db.commit()
        db.refresh(link)
        return link

    @staticmethod
    def attach_technology(db: Session, canonical_job_id: int, name: str, *, category: str | None = None,
                          evidence_text: str | None = None, original_payload: dict[str, Any] | None = None,
                          source_listing_id: int | None = None) -> CanonicalJobTechnology:
        technology = JobAttributeService.get_or_create_technology(db, name, category=category)
        link = db.scalar(select(CanonicalJobTechnology).where(CanonicalJobTechnology.canonical_job_id == canonical_job_id, CanonicalJobTechnology.technology_id == technology.id))
        if link is None:
            link = CanonicalJobTechnology(canonical_job_id=canonical_job_id, technology_id=technology.id)
            db.add(link)
            db.flush()
        if evidence_text:
            db.add(JobAttributeEvidence(canonical_job_id=canonical_job_id, technology_id=technology.id, source_listing_id=source_listing_id, attribute_kind="technology", evidence_text=evidence_text, original_payload=original_payload or {}))
        db.commit()
        db.refresh(link)
        return link


@dataclass(frozen=True)
class DemandPeriod:
    since: datetime | None = None
    until: datetime | None = None

    @classmethod
    def days(cls, days: int) -> "DemandPeriod":
        return cls(datetime.now(timezone.utc) - timedelta(days=days))


class JobDemandService:
    @staticmethod
    def skill_demand(db: Session, *, period: DemandPeriod | None = None, country: str | None = None, location: str | None = None, employer_id: int | None = None, job_role_id: int | None = None) -> list[dict[str, Any]]:
        statement = select(Skill.id, Skill.name, func.count(distinct(CanonicalJobSkill.canonical_job_id)).label("demand_count")).join(CanonicalJobSkill, CanonicalJobSkill.skill_id == Skill.id).join(CanonicalJob, CanonicalJob.id == CanonicalJobSkill.canonical_job_id).where(CanonicalJob.is_active.is_(True)).group_by(Skill.id, Skill.name)
        statement = _job_filters(statement, period=period, country=country, location=location, employer_id=employer_id, job_role_id=job_role_id)
        return [{"id": row.id, "name": row.name, "demand_count": row.demand_count} for row in db.execute(statement.order_by(func.count(distinct(CanonicalJobSkill.canonical_job_id)).desc(), Skill.name)).all()]

    @staticmethod
    def technology_demand(db: Session, **filters: Any) -> list[dict[str, Any]]:
        period = filters.pop("period", None)
        statement = select(Technology.id, Technology.name, func.count(distinct(CanonicalJobTechnology.canonical_job_id)).label("demand_count")).join(CanonicalJobTechnology, CanonicalJobTechnology.technology_id == Technology.id).join(CanonicalJob, CanonicalJob.id == CanonicalJobTechnology.canonical_job_id).where(CanonicalJob.is_active.is_(True)).group_by(Technology.id, Technology.name)
        statement = _job_filters(statement, period=period, **filters)
        return [{"id": row.id, "name": row.name, "demand_count": row.demand_count} for row in db.execute(statement.order_by(func.count(distinct(CanonicalJobTechnology.canonical_job_id)).desc(), Technology.name)).all()]

    @staticmethod
    def role_demand(db: Session, *, period: DemandPeriod | None = None, country: str | None = None, location: str | None = None, employer_id: int | None = None) -> list[dict[str, Any]]:
        statement = select(JobRole.id, JobRole.title, func.count(distinct(CanonicalJob.id)).label("demand_count")).join(JobRoleMatch, JobRoleMatch.job_role_id == JobRole.id).join(CanonicalJob, CanonicalJob.id == JobRoleMatch.canonical_job_id).where(CanonicalJob.is_active.is_(True)).group_by(JobRole.id, JobRole.title)
        statement = _job_filters(statement, period=period, country=country, location=location, employer_id=employer_id)
        return [{"id": row.id, "title": row.title, "demand_count": row.demand_count} for row in db.execute(statement.order_by(func.count(distinct(CanonicalJob.id)).desc(), JobRole.title)).all()]


class MarketIntelligenceReportService:
    @staticmethod
    def most_demanded_skills(db: Session, limit: int = 10, **filters: Any) -> list[dict[str, Any]]:
        return JobDemandService.skill_demand(db, **filters)[:limit]

    @staticmethod
    def most_demanded_technologies(db: Session, limit: int = 10, **filters: Any) -> list[dict[str, Any]]:
        return JobDemandService.technology_demand(db, **filters)[:limit]

    @staticmethod
    def most_demanded_roles(db: Session, limit: int = 10, **filters: Any) -> list[dict[str, Any]]:
        return JobDemandService.role_demand(db, **filters)[:limit]


def _get_or_create(db: Session, model: type[Skill] | type[Technology], name: str, category: str | None):
    clean = name.strip()
    if not clean:
        raise ValueError("Attribute name cannot be empty.")
    normalized = normalize_attribute_name(clean)
    item = db.scalar(select(model).where(model.normalized_name == normalized))
    if item is None:
        item = model(name=clean, normalized_name=normalized, category=category)
        db.add(item)
    elif item.category is None and category:
        item.category = category
    db.flush()
    return item


def _job_filters(statement, *, period: DemandPeriod | None = None, country: str | None = None, location: str | None = None, employer_id: int | None = None, job_role_id: int | None = None):
    if period and period.since:
        statement = statement.where(CanonicalJob.date_posted.is_(None) | (CanonicalJob.date_posted >= period.since))
    if period and period.until:
        statement = statement.where(CanonicalJob.date_posted.is_(None) | (CanonicalJob.date_posted <= period.until))
    if country:
        statement = statement.where(func.lower(CanonicalJob.country) == country.casefold())
    if location:
        statement = statement.where(func.lower(CanonicalJob.location).contains(location.casefold()))
    if employer_id is not None:
        statement = statement.where(CanonicalJob.employer_id == employer_id)
    if job_role_id is not None:
        statement = statement.join(JobRoleMatch, JobRoleMatch.canonical_job_id == CanonicalJob.id).where(JobRoleMatch.job_role_id == job_role_id)
    return statement
