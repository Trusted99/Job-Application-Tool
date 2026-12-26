from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from career_intelligence.domain.models import (
    CanonicalJob,
    JobCollectionRun,
    JobSource,
    SourceListing,
)
from career_intelligence.modules.job_discovery.service import (
    CanonicalJobService,
    JobCollectionRunService,
    JobSourceService,
)


def test_models_and_relationships(db):
    source = JobSourceService.create(db, "Board", "aggregator", base_url="https://example.test")
    job = CanonicalJobService.create(db, "Data Analyst", company_name="Acme")
    first = SourceListing(job_source_id=source.id, canonical_job_id=job.id, external_id="one", raw_payload={"x": 1})
    second = SourceListing(job_source_id=source.id, canonical_job_id=job.id, external_id="two", raw_payload={"x": 2})
    db.add_all([first, second])
    db.commit()
    db.refresh(job)
    assert first.job_source.name == "Board"
    assert len(job.source_listings) == 2
    assert inspect(SourceListing).relationships["canonical_job"].direction.name == "MANYTOONE"


def test_source_external_id_unique_but_null_ids_allowed(db):
    source = JobSourceService.create(db, "Board", "feed")
    db.add_all([
        SourceListing(job_source_id=source.id, external_id="same", raw_payload={}),
    ])
    db.commit()
    db.add(SourceListing(job_source_id=source.id, external_id="same", raw_payload={}))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add_all([
        SourceListing(job_source_id=source.id, raw_payload={}),
        SourceListing(job_source_id=source.id, raw_payload={}),
    ])
    db.commit()


def test_collection_run_create_and_status_update(db):
    source = JobSourceService.create(db, "Board", "feed")
    run = JobCollectionRunService.create(db, source.id)
    assert run.status == "running"
    completed = JobCollectionRunService.update_status(
        db, run.id, "completed", completed_at=datetime.now(timezone.utc),
        listings_found=3, listings_created=2, listings_updated=1,
    )
    assert completed.status == "completed"
    assert completed.listings_found == 3
    assert completed.completed_at is not None


def test_foreign_key_and_service_retrieval(db):
    with pytest.raises(ValueError, match="Job source not found"):
        JobCollectionRunService.create(db, 999)
    source = JobSourceService.create(db, "Board", "feed")
    assert JobSourceService.get(db, source.id).id == source.id
    assert JobSourceService.list(db) == [source]
    job = CanonicalJobService.create(db, "Engineer")
    assert CanonicalJobService.get(db, job.id).title == "Engineer"
