from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from career_intelligence.domain.models import CanonicalJob, DuplicateReview, SourceListing


PENDING = "pending"
CONFIRMED_DUPLICATE = "confirmed_duplicate"
NOT_DUPLICATE = "not_duplicate"


@dataclass(frozen=True)
class DuplicateMatchingConfig:
    near_duplicate_threshold: float = 0.75
    exact_description_match: bool = True
    weights: dict[str, float] = field(default_factory=lambda: {
        "title": 0.30,
        "employer": 0.20,
        "location": 0.10,
        "country": 0.10,
        "application_url": 0.20,
        "description": 0.10,
    })


@dataclass(frozen=True)
class DuplicateCandidate:
    canonical_job_id_a: int
    canonical_job_id_b: int
    similarity_score: float
    matching_signals: dict[str, Any]
    exact: bool = False


class DuplicateDetectionService:
    """Find duplicate candidates. It never merges canonical jobs."""

    def __init__(self, config: DuplicateMatchingConfig | None = None) -> None:
        self.config = config or DuplicateMatchingConfig()

    def find_exact_duplicates(self, db: Session, canonical_job_id: int) -> list[DuplicateCandidate]:
        job = self._get_job(db, canonical_job_id)
        candidates: list[DuplicateCandidate] = []
        for other in self._other_jobs(db, canonical_job_id):
            signals = self._signals(db, job, other)
            if self._is_exact(signals):
                candidates.append(self._candidate(job.id, other.id, 1.0, signals, exact=True))
        return candidates

    def find_near_duplicates(self, db: Session, canonical_job_id: int) -> list[DuplicateCandidate]:
        job = self._get_job(db, canonical_job_id)
        candidates: list[DuplicateCandidate] = []
        for other in self._other_jobs(db, canonical_job_id):
            score, signals = self._score(db, job, other)
            if signals.get("eligible") and score >= self.config.near_duplicate_threshold:
                candidates.append(self._candidate(job.id, other.id, score, signals))
        return sorted(candidates, key=lambda item: item.similarity_score, reverse=True)

    def detect_and_review(self, db: Session, canonical_job_id: int) -> list[DuplicateReview]:
        """Create pending review records for exact and near candidates."""
        candidates = self.find_exact_duplicates(db, canonical_job_id)
        known = {(item.canonical_job_id_a, item.canonical_job_id_b) for item in candidates}
        for item in self.find_near_duplicates(db, canonical_job_id):
            if (item.canonical_job_id_a, item.canonical_job_id_b) not in known:
                candidates.append(item)
        return [DuplicateReviewService.create_pending(db, item) for item in candidates]

    def _score(self, db: Session, first: CanonicalJob, second: CanonicalJob) -> tuple[float, dict[str, Any]]:
        signals = self._signals(db, first, second)
        if any(signals[key] is False for key in ("employer_match", "location_match", "country_match")):
            signals["eligible"] = False
            return 0.0, signals
        values = {
            "title": _text_similarity(first.title, second.title),
            "employer": 1.0 if signals["employer_match"] else 0.0,
            "location": 1.0 if signals["location_match"] else 0.0,
            "country": 1.0 if signals["country_match"] else 0.0,
            "application_url": 1.0 if signals["application_url_match"] else 0.0,
            "description": _text_similarity(first.description, second.description),
        }
        signals["similarity_components"] = values
        return sum(values[key] * self.config.weights.get(key, 0.0) for key in values), signals

    def _is_exact(self, signals: dict[str, Any]) -> bool:
        if signals["same_provider_external_id"]:
            return True
        identity = all(signals[key] for key in ("title_match", "employer_match", "location_match", "country_match"))
        return identity and (
            signals["application_url_match"]
            or (self.config.exact_description_match and signals["description_exact"])
        )

    @staticmethod
    def _candidate(first_id: int, second_id: int, score: float, signals: dict[str, Any], *, exact: bool = False) -> DuplicateCandidate:
        ordered = sorted((first_id, second_id))
        return DuplicateCandidate(ordered[0], ordered[1], score, signals, exact=exact)

    @staticmethod
    def _get_job(db: Session, job_id: int) -> CanonicalJob:
        job = db.get(CanonicalJob, job_id)
        if job is None:
            raise ValueError("Canonical job not found.")
        return job

    @staticmethod
    def _other_jobs(db: Session, job_id: int) -> list[CanonicalJob]:
        return list(db.scalars(select(CanonicalJob).where(
            CanonicalJob.id != job_id,
            CanonicalJob.merged_into_canonical_job_id.is_(None),
        )).all())

    @staticmethod
    def _signals(db: Session, first: CanonicalJob, second: CanonicalJob) -> dict[str, Any]:
        first_listings = db.scalars(select(SourceListing).where(SourceListing.canonical_job_id == first.id)).all()
        second_listings = db.scalars(select(SourceListing).where(SourceListing.canonical_job_id == second.id)).all()
        same_external_id = any(
            left.job_source_id == right.job_source_id
            and left.external_id is not None
            and left.external_id == right.external_id
            for left in first_listings for right in second_listings
        )
        first_employer = _normalize(first.company_name)
        second_employer = _normalize(second.company_name)
        first_location = _normalize(first.location)
        second_location = _normalize(second.location)
        first_country = _normalize(first.country)
        second_country = _normalize(second.country)
        first_url = _normalize_url(first.application_url)
        second_url = _normalize_url(second.application_url)
        return {
            "same_provider_external_id": same_external_id,
            "title_match": _normalize(first.title) == _normalize(second.title),
            "employer_match": first_employer == second_employer if first_employer and second_employer else None,
            "location_match": first_location == second_location if first_location and second_location else None,
            "country_match": first_country == second_country if first_country and second_country else None,
            "application_url_match": first_url == second_url if first_url and second_url else False,
            "description_exact": bool(first.description and second.description and _normalize(first.description) == _normalize(second.description)),
            "eligible": True,
        }


class DuplicateReviewService:
    """Manage review decisions and controlled canonical-job merges."""

    @staticmethod
    def create_pending(db: Session, candidate: DuplicateCandidate) -> DuplicateReview:
        first, second = sorted((candidate.canonical_job_id_a, candidate.canonical_job_id_b))
        if first == second:
            raise ValueError("A job cannot be reviewed against itself.")
        if db.get(CanonicalJob, first) is None or db.get(CanonicalJob, second) is None:
            raise ValueError("Both reviewed canonical jobs must exist.")
        review = db.scalar(select(DuplicateReview).where(
            DuplicateReview.canonical_job_id_a == first,
            DuplicateReview.canonical_job_id_b == second,
        ))
        if review is None:
            review = DuplicateReview(
                canonical_job_id_a=first,
                canonical_job_id_b=second,
                similarity_score=candidate.similarity_score,
                matching_signals=candidate.matching_signals,
                status=PENDING,
            )
            db.add(review)
        else:
            review.similarity_score = candidate.similarity_score
            review.matching_signals = candidate.matching_signals
        db.commit()
        db.refresh(review)
        return review

    @staticmethod
    def decide(db: Session, review_id: int, decision: str) -> DuplicateReview:
        if decision not in (CONFIRMED_DUPLICATE, NOT_DUPLICATE):
            raise ValueError("Decision must be confirmed_duplicate or not_duplicate.")
        review = db.get(DuplicateReview, review_id)
        if review is None:
            raise ValueError("Duplicate review not found.")
        review.status = decision
        review.decision = decision
        review.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(review)
        return review

    @staticmethod
    def merge_confirmed(db: Session, review_id: int, surviving_canonical_job_id: int) -> DuplicateReview:
        try:
            with db.begin_nested():
                review = db.get(DuplicateReview, review_id)
                if review is None:
                    raise ValueError("Duplicate review not found.")
                if review.decision != CONFIRMED_DUPLICATE:
                    raise ValueError("Only a confirmed duplicate review can be merged.")
                if surviving_canonical_job_id not in (review.canonical_job_id_a, review.canonical_job_id_b):
                    raise ValueError("Surviving canonical job must be one of the reviewed jobs.")
                merged_id = review.canonical_job_id_b if surviving_canonical_job_id == review.canonical_job_id_a else review.canonical_job_id_a
                surviving = db.get(CanonicalJob, surviving_canonical_job_id)
                merged = db.get(CanonicalJob, merged_id)
                if surviving is None or merged is None:
                    raise ValueError("Canonical job not found.")
                if merged.merged_into_canonical_job_id is not None:
                    raise ValueError("Canonical job has already been merged.")
                db.execute(update(SourceListing).where(SourceListing.canonical_job_id == merged.id).values(canonical_job_id=surviving.id))
                merged.merged_into_canonical_job_id = surviving.id
                merged.is_active = False
                review.merged_into_canonical_job_id = surviving.id
                review.reviewed_at = datetime.now(timezone.utc)
                db.flush()
            db.commit()
            db.refresh(review)
            return review
        except Exception:
            db.rollback()
            raise


def _normalize(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()


def _normalize_url(value: str | None) -> str:
    if not value:
        return ""
    try:
        parsed = urlsplit(value.strip().casefold())
        return urlunsplit((parsed.scheme, parsed.netloc.removeprefix("www."), parsed.path.rstrip("/"), parsed.query, ""))
    except ValueError:
        return value.strip().casefold().rstrip("/")


def _text_similarity(first: str | None, second: str | None) -> float:
    if not first or not second:
        return 0.0
    return SequenceMatcher(None, _normalize(first), _normalize(second)).ratio()
