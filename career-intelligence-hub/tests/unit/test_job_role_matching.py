from career_intelligence.domain.models import JobRoleMatch, RoleSearchProfile, RoleSearchTerm
from career_intelligence.modules.job_discovery import (
    EXCLUDED,
    STRONG_MATCH,
    WEAK_MATCH,
    JobRoleMatchingService,
)
from career_intelligence.modules.job_discovery.persistence import JobImportService
from career_intelligence.modules.job_discovery.service import JobSourceService
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting


def profile_for(db, role_id, *, countries=None, locations=None, employment_types=None, terms=None):
    profile = RoleSearchProfile(
        job_role_id=role_id,
        preferred_countries=countries or [],
        preferred_locations=locations or [],
        employment_types=employment_types or [],
    )
    db.add(profile)
    db.flush()
    for term, term_type in terms or []:
        db.add(RoleSearchTerm(search_profile_id=profile.id, term=term, term_type=term_type))
    db.commit()
    db.refresh(profile)
    return profile


def job_for(db, *, title="Data Analyst", company="Acme", location="Accra", country="GH", employment_type="full-time", description="Analyze data and build reports"):
    source = JobSourceService.create(db, "Provider", "provider")
    posting = NormalizedJobPosting(
        external_id=f"{title}-{location}", title=title, company_name=company,
        location=location, country=country, employment_type=employment_type,
        description=description, raw_payload={"title": title},
    )
    return JobImportService.import_posting(db, source.id, posting).canonical_job


def test_positive_role_match_is_strong_and_explained(db):
    role_id = db.info["role_id"]
    profile_for(
        db, role_id, countries=["GH"], locations=["Accra"], employment_types=["full-time"],
        terms=[("Data Analyst", "alternative_title"), ("SQL", "required_skill"), ("analytics", "keyword")],
    )
    job = job_for(db, description="Analyze data with SQL analytics and build reports")
    match = JobRoleMatchingService().match_job_against_all_roles(db, job.id)[0]
    assert match.classification == STRONG_MATCH
    assert match.score >= 0.75
    assert "Data Analyst" in match.matched_terms["alternative_titles"]
    assert "SQL" in match.matched_terms["required_skills"]
    assert "matched terms" in match.explanation


def test_weak_match_is_stored_without_discarding_job(db):
    role_id = db.info["role_id"]
    profile_for(db, role_id, terms=[("quantum physics", "keyword")])
    job = job_for(db, title="Office Coordinator", description="Schedule meetings")
    match = JobRoleMatchingService().match_job_against_all_roles(db, job.id)[0]
    assert match.classification == WEAK_MATCH
    assert match.canonical_job_id == job.id


def test_excluded_term_creates_excluded_match_with_reason(db):
    role_id = db.info["role_id"]
    profile_for(db, role_id, terms=[("senior", "exclusion")])
    job = job_for(db, title="Senior Data Analyst")
    match = JobRoleMatchingService().match_job_against_all_roles(db, job.id)[0]
    assert match.classification == EXCLUDED
    assert match.exclusion_reasons == ["Excluded term matched: senior"]


def test_one_job_can_match_multiple_active_roles(db):
    first_role_id = db.info["role_id"]
    profile_for(db, first_role_id, terms=[("data", "keyword")])
    from career_intelligence.domain.models import JobRole
    second_role = JobRole(career_track_id=db.get(JobRole, first_role_id).career_track_id, title="Business Analyst")
    db.add(second_role)
    db.commit()
    profile_for(db, second_role.id, terms=[("analyst", "keyword")])
    job = job_for(db)
    matches = JobRoleMatchingService().match_job_against_all_roles(db, job.id)
    assert {item.job_role_id for item in matches} == {first_role_id, second_role.id}


def test_profile_change_refreshes_existing_match(db):
    role_id = db.info["role_id"]
    profile = profile_for(db, role_id, terms=[("data", "keyword")])
    job = job_for(db)
    service = JobRoleMatchingService()
    first = service.match_job_against_all_roles(db, job.id)[0]
    db.add(RoleSearchTerm(search_profile_id=profile.id, term="data", term_type="exclusion"))
    db.commit()
    refreshed = service.refresh_matches(db, canonical_job_id=job.id, job_role_id=role_id)[0]
    assert first.id == refreshed.id
    assert refreshed.classification == EXCLUDED


def test_matching_same_job_and_role_does_not_create_duplicates(db):
    role_id = db.info["role_id"]
    profile_for(db, role_id)
    job = job_for(db)
    service = JobRoleMatchingService()
    service.match_job_against_all_roles(db, job.id)
    service.match_job_against_all_roles(db, job.id)
    assert db.query(JobRoleMatch).filter_by(canonical_job_id=job.id, job_role_id=role_id).count() == 1
    assert service.get_matches_for_role(db, role_id)[0].canonical_job_id == job.id
    assert service.get_matching_roles_for_job(db, job.id)[0].job_role_id == role_id
