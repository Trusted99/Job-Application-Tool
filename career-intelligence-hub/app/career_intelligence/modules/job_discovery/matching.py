from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from career_intelligence.domain.models import CanonicalJob, JobRole, JobRoleMatch, RoleSearchProfile


STRONG_MATCH = "strong_match"
POSSIBLE_MATCH = "possible_match"
WEAK_MATCH = "weak_match"
EXCLUDED = "excluded"


@dataclass(frozen=True)
class RoleMatchingConfig:
    strong_threshold: float = 0.75
    possible_threshold: float = 0.50
    weights: dict[str, float] = field(default_factory=lambda: {
        "title_similarity": 0.25,
        "alternative_title": 0.15,
        "required_skills": 0.25,
        "keywords": 0.15,
        "location": 0.10,
        "country": 0.05,
        "employment_type": 0.05,
    })


@dataclass(frozen=True)
class RoleMatchEvaluation:
    job_id: int
    role_id: int
    score: float
    classification: str
    matching_signals: dict[str, Any]
    matched_terms: dict[str, list[str]]
    exclusion_reasons: list[str]
    explanation: str


class JobRoleMatchingService:
    """Deterministically match canonical jobs to active role search profiles."""

    def __init__(self, config: RoleMatchingConfig | None = None) -> None:
        self.config = config or RoleMatchingConfig()

    def match_job_against_all_roles(self, db: Session, canonical_job_id: int) -> list[JobRoleMatch]:
        job = db.get(CanonicalJob, canonical_job_id)
        if job is None:
            raise ValueError("Canonical job not found.")
        roles = self._active_roles(db)
        try:
            with db.begin_nested():
                results = [self._upsert_match(db, job, role) for role in roles]
            db.commit()
            return results
        except Exception:
            db.rollback()
            raise

    def match_all_jobs(self, db: Session) -> list[JobRoleMatch]:
        jobs = list(db.scalars(select(CanonicalJob).where(CanonicalJob.is_active.is_(True))).all())
        roles = self._active_roles(db)
        try:
            with db.begin_nested():
                results = [self._upsert_match(db, job, role) for job in jobs for role in roles]
            db.commit()
            return results
        except Exception:
            db.rollback()
            raise

    def get_matches_for_role(self, db: Session, job_role_id: int, *, include_excluded: bool = True) -> list[JobRoleMatch]:
        statement = select(JobRoleMatch).options(selectinload(JobRoleMatch.canonical_job)).where(
            JobRoleMatch.job_role_id == job_role_id
        ).order_by(JobRoleMatch.score.desc(), JobRoleMatch.id)
        if not include_excluded:
            statement = statement.where(JobRoleMatch.classification != EXCLUDED)
        return list(db.scalars(statement).all())

    def get_matching_roles_for_job(self, db: Session, canonical_job_id: int, *, include_excluded: bool = True) -> list[JobRoleMatch]:
        statement = select(JobRoleMatch).options(selectinload(JobRoleMatch.job_role)).where(
            JobRoleMatch.canonical_job_id == canonical_job_id
        ).order_by(JobRoleMatch.score.desc(), JobRoleMatch.id)
        if not include_excluded:
            statement = statement.where(JobRoleMatch.classification != EXCLUDED)
        return list(db.scalars(statement).all())

    def refresh_matches(self, db: Session, *, canonical_job_id: int | None = None,
                        job_role_id: int | None = None) -> list[JobRoleMatch]:
        if canonical_job_id is None and job_role_id is None:
            return self.match_all_jobs(db)
        if canonical_job_id is not None and job_role_id is None:
            return self.match_job_against_all_roles(db, canonical_job_id)
        role = db.scalar(select(JobRole).options(
            selectinload(JobRole.search_profile).selectinload(RoleSearchProfile.search_terms)
        ).where(JobRole.id == job_role_id, JobRole.is_active.is_(True)).execution_options(populate_existing=True))
        if role is None:
            raise ValueError("Active job role not found.")
        jobs_statement = select(CanonicalJob).where(CanonicalJob.is_active.is_(True))
        if canonical_job_id is not None:
            jobs_statement = jobs_statement.where(CanonicalJob.id == canonical_job_id)
        jobs = list(db.scalars(jobs_statement).all())
        try:
            with db.begin_nested():
                results = [self._upsert_match(db, job, role) for job in jobs]
            db.commit()
            return results
        except Exception:
            db.rollback()
            raise

    def evaluate(self, job: CanonicalJob, role: JobRole) -> RoleMatchEvaluation:
        profile = role.search_profile
        if profile is None:
            raise ValueError("Job role has no search profile.")
        title = _normalize(job.title)
        searchable_text = _normalize(" ".join(value for value in (job.title, job.description) if value))
        alternative_titles = [term.term for term in profile.search_terms if term.term_type == "alternative_title"]
        required_skills = [term.term for term in profile.search_terms if term.term_type == "required_skill"]
        keywords = [term.term for term in profile.search_terms if term.term_type == "keyword"]
        exclusions = [term.term for term in profile.search_terms if term.term_type == "exclusion"]
        matched_terms = {
            "alternative_titles": [term for term in alternative_titles if _contains(title, term)],
            "required_skills": [term for term in required_skills if _contains(searchable_text, term)],
            "keywords": [term for term in keywords if _contains(searchable_text, term)],
        }
        exclusion_reasons = [f"Excluded term matched: {term}" for term in exclusions if _contains(searchable_text, term)]
        signals = {
            "title_similarity": _similarity(job.title, role.title),
            "alternative_title": _ratio(matched_terms["alternative_titles"], alternative_titles),
            "required_skills": _ratio(matched_terms["required_skills"], required_skills),
            "keywords": _ratio(matched_terms["keywords"], keywords),
            "location": _preference_match(job.location, [profile.location, *profile.preferred_locations]),
            "country": _preference_match(job.country, profile.preferred_countries),
            "employment_type": _preference_match(job.employment_type, [profile.employment_type, *profile.employment_types]),
        }
        active_signals = {"title_similarity"}
        if alternative_titles:
            active_signals.add("alternative_title")
        if required_skills:
            active_signals.add("required_skills")
        if keywords:
            active_signals.add("keywords")
        if profile.location or profile.preferred_locations:
            active_signals.add("location")
        if profile.preferred_countries:
            active_signals.add("country")
        if profile.employment_type or profile.employment_types:
            active_signals.add("employment_type")
        total_weight = sum(self.config.weights.get(key, 0.0) for key in active_signals)
        score = (
            sum(signals[key] * self.config.weights.get(key, 0.0) for key in active_signals) / total_weight
            if total_weight else 0.0
        )
        signals["active_signals"] = sorted(active_signals)
        classification = EXCLUDED if exclusion_reasons else _classify(score, self.config)
        explanation = _explain(classification, score, signals, matched_terms, exclusion_reasons)
        return RoleMatchEvaluation(job.id, role.id, score, classification, signals, matched_terms, exclusion_reasons, explanation)

    def _upsert_match(self, db: Session, job: CanonicalJob, role: JobRole) -> JobRoleMatch:
        evaluation = self.evaluate(job, role)
        match = db.scalar(select(JobRoleMatch).where(
            JobRoleMatch.canonical_job_id == job.id,
            JobRoleMatch.job_role_id == role.id,
        ))
        values = {
            "score": evaluation.score,
            "classification": evaluation.classification,
            "matching_signals": evaluation.matching_signals,
            "matched_terms": evaluation.matched_terms,
            "exclusion_reasons": evaluation.exclusion_reasons,
            "explanation": evaluation.explanation,
            "evaluated_at": datetime.now(timezone.utc),
        }
        if match is None:
            match = JobRoleMatch(canonical_job_id=job.id, job_role_id=role.id, **values)
            db.add(match)
        else:
            for key, value in values.items():
                setattr(match, key, value)
        db.flush()
        return match

    @staticmethod
    def _active_roles(db: Session) -> list[JobRole]:
        roles = list(db.scalars(select(JobRole).options(
            selectinload(JobRole.search_profile).selectinload(RoleSearchProfile.search_terms)
        ).where(JobRole.is_active.is_(True)).execution_options(populate_existing=True)).all())
        return [role for role in roles if role.search_profile is not None and role.search_profile.is_enabled]


def _normalize(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()


def _contains(text: str, term: str) -> bool:
    normalized = _normalize(term)
    return bool(normalized) and normalized in text


def _similarity(first: str | None, second: str | None) -> float:
    return SequenceMatcher(None, _normalize(first), _normalize(second)).ratio() if first and second else 0.0


def _ratio(matched: list[str], available: list[str]) -> float:
    return len(matched) / len(available) if available else 1.0


def _preference_match(value: str | None, preferences: list[str] | None) -> float:
    usable = [_normalize(item) for item in (preferences or []) if item]
    if not usable:
        return 1.0
    normalized = _normalize(value)
    if not normalized:
        return 0.0
    return 1.0 if any(item in normalized or normalized in item for item in usable) else 0.0


def _classify(score: float, config: RoleMatchingConfig) -> str:
    if score >= config.strong_threshold:
        return STRONG_MATCH
    if score >= config.possible_threshold:
        return POSSIBLE_MATCH
    return WEAK_MATCH


def _explain(classification: str, score: float, signals: dict[str, Any], matched_terms: dict[str, list[str]], exclusions: list[str]) -> str:
    parts = [f"{classification} with score {score:.3f}"]
    for name, value in signals.items():
        if isinstance(value, (int, float)):
            parts.append(f"{name}={value:.3f}")
    terms = [term for values in matched_terms.values() for term in values]
    if terms:
        parts.append("matched terms: " + ", ".join(terms))
    if exclusions:
        parts.append("exclusions: " + ", ".join(exclusions))
    return "; ".join(parts)
