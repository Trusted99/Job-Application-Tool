import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from career_intelligence.core.base import Base
from career_intelligence.domain.models import Candidate, CareerTrack, JobRole


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        candidate = Candidate(full_name="Test Candidate")
        session.add(candidate)
        session.flush()
        track = CareerTrack(candidate_id=candidate.id, name="Analytics")
        session.add(track)
        session.flush()
        role = JobRole(career_track_id=track.id, title="Data Analyst")
        session.add(role)
        session.commit()
        session.info["role_id"] = role.id
        yield session
    engine.dispose()
