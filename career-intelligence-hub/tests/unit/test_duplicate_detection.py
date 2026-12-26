import pytest
from sqlalchemy import select

from career_intelligence.domain.models import CanonicalJob, DuplicateReview, SourceListing
from career_intelligence.modules.job_discovery import (
    CONFIRMED_DUPLICATE,
    NOT_DUPLICATE,
    DuplicateCandidate,
    DuplicateDetectionService,
    DuplicateReviewService,
)
from career_intelligence.modules.job_discovery.service import JobSourceService


def source(db, name):
    return JobSourceService.create(db, name, name.casefold())


def job(db, title="Data Analyst", company="Acme", location="Accra", country="GH", url="https://acme.example/jobs/1", description="Analyze data and report insights"):
    item = CanonicalJob(title=title, company_name=company, location=location, country=country,
                        application_url=url, description=description)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def listing(db, source_id, canonical_id, external_id):
    item = SourceListing(job_source_id=source_id, canonical_job_id=canonical_id,
                         external_id=external_id, raw_payload={"id": external_id})
    db.add(item)
    db.commit()
    return item


def test_exact_duplicates_use_normalized_fields(db):
    first = job(db, title="Data Analyst", company="Acme Inc.", url="https://acme.example/jobs/1")
    second = job(db, title=" data-analyst ", company="acme inc", url="https://acme.example/jobs/1/")
    matches = DuplicateDetectionService().find_exact_duplicates(db, first.id)
    assert [(item.canonical_job_id_a, item.canonical_job_id_b) for item in matches] == [(first.id, second.id)]
    assert matches[0].exact


def test_provider_external_ids_are_scoped_to_their_provider(db):
    first_provider = source(db, "Provider One")
    second_provider = source(db, "Provider Two")
    first = job(db)
    second = job(db, title="Different title", description="Different description")
    listing(db, first_provider.id, first.id, "same-external-id")
    listing(db, second_provider.id, second.id, "same-external-id")
    assert DuplicateDetectionService().find_exact_duplicates(db, first.id) == []


def test_near_duplicates_are_scored_without_merging(db):
    first = job(db, title="Data Analyst", url="https://acme.example/jobs/1")
    second = job(db, title="Data Analyst", url="https://acme.example/jobs/2", description="Analyze data and report insights clearly")
    matches = DuplicateDetectionService().find_near_duplicates(db, first.id)
    assert matches
    assert matches[0].similarity_score >= 0.75
    assert not matches[0].exact


def test_different_employers_are_not_candidates_from_similar_descriptions(db):
    first = job(db, company="Acme", description="Analyze data and report insights")
    second = job(db, company="Globex", description="Analyze data and report insights")
    assert DuplicateDetectionService().find_near_duplicates(db, first.id) == []


def test_different_locations_are_not_candidates(db):
    first = job(db, location="Accra")
    second = job(db, location="Kumasi")
    assert DuplicateDetectionService().find_near_duplicates(db, first.id) == []


def test_different_application_urls_are_not_exact_duplicates(db):
    first = job(db, url="https://acme.example/jobs/1", description="One description")
    second = job(db, url="https://acme.example/jobs/2", description="Two description")
    assert DuplicateDetectionService().find_exact_duplicates(db, first.id) == []


def test_review_can_be_confirmed_or_rejected(db):
    first = job(db)
    second = job(db, url="https://acme.example/jobs/2", description="Analyze data and report insights clearly")
    candidate = DuplicateDetectionService().find_near_duplicates(db, first.id)[0]
    review = DuplicateReviewService.create_pending(db, candidate)
    assert review.status == "pending"
    rejected = DuplicateReviewService.decide(db, review.id, NOT_DUPLICATE)
    assert rejected.decision == NOT_DUPLICATE
    assert rejected.reviewed_at is not None


def test_confirmed_duplicate_merge_reassigns_listings_and_preserves_rows(db):
    first_source = source(db, "First")
    second_source = source(db, "Second")
    first = job(db)
    second = job(db, title="Data Analyst", url="https://acme.example/jobs/2")
    first_listing = listing(db, first_source.id, first.id, "first")
    second_listing = listing(db, second_source.id, second.id, "second")
    review = DuplicateReviewService.create_pending(db, DuplicateCandidate(first.id, second.id, 1.0, {"exact": True}, exact=True))
    DuplicateReviewService.decide(db, review.id, CONFIRMED_DUPLICATE)
    merged_review = DuplicateReviewService.merge_confirmed(db, review.id, first.id)
    db.refresh(first)
    db.refresh(second)
    db.refresh(first_listing)
    db.refresh(second_listing)
    assert merged_review.merged_into_canonical_job_id == first.id
    assert second.is_active is False
    assert second.merged_into_canonical_job_id == first.id
    assert second_listing.canonical_job_id == first.id
    assert db.get(SourceListing, first_listing.id) is not None
    assert db.get(SourceListing, second_listing.id) is not None


def test_merge_requires_confirmation_and_rolls_back_on_invalid_survivor(db):
    first_source = source(db, "First")
    first = job(db)
    second = job(db, title="Data Analyst", url="https://acme.example/jobs/2")
    item = listing(db, first_source.id, second.id, "second")
    review = DuplicateReviewService.create_pending(db, DuplicateCandidate(first.id, second.id, 0.9, {}, exact=False))
    with pytest.raises(ValueError, match="confirmed"):
        DuplicateReviewService.merge_confirmed(db, review.id, first.id)
    assert db.get(SourceListing, item.id).canonical_job_id == second.id
    DuplicateReviewService.decide(db, review.id, CONFIRMED_DUPLICATE)
    with pytest.raises(ValueError, match="one of"):
        DuplicateReviewService.merge_confirmed(db, review.id, 9999)
    assert db.get(SourceListing, item.id).canonical_job_id == second.id
    assert db.scalar(select(DuplicateReview.canonical_job_id_a).where(DuplicateReview.id == review.id)) == min(first.id, second.id)
