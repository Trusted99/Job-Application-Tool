import pytest
from career_intelligence.modules.search_profiles.service import SearchProfileService


def test_profile_crud_and_preferences_persist(db):
    role_id = db.info["role_id"]
    profile = SearchProfileService.create_profile(
        db, role_id, remote_preference="remote", preferred_countries=["Canada", "Canada"],
        preferred_locations=["Toronto"], employment_types=["Full time"],
        preferred_seniority="Senior", min_experience_years=3, max_experience_years=8,
    )
    assert SearchProfileService.get_by_job_role_id(db, role_id).id == profile.id
    updated = SearchProfileService.update_preferences(db, profile.id, remote_preference="hybrid")
    assert updated.remote_preference == "hybrid"
    assert updated.preferred_countries == ["Canada"]
    assert SearchProfileService.list_profiles(db)[0].job_role.title == "Data Analyst"


@pytest.mark.parametrize("category", ["alternative_title", "keyword", "required_skill", "exclusion"])
def test_term_categories_and_case_insensitive_duplicates(db, category):
    profile = SearchProfileService.create_profile(db, db.info["role_id"])
    term = SearchProfileService.add_term(db, profile.id, "Power BI", category)
    assert term.term_type == category
    assert SearchProfileService.list_terms(db, profile.id)[0].term == "Power BI"
    with pytest.raises(ValueError, match="already exists"):
        SearchProfileService.add_term(db, profile.id, " power bi ", category)
    edited = SearchProfileService.update_term(db, term.id, term="Tableau")
    assert edited.term == "Tableau"
    SearchProfileService.remove_term(db, term.id)
    assert SearchProfileService.list_terms(db, profile.id) == []


def test_invalid_references_categories_and_missing_records(db):
    with pytest.raises(ValueError, match="Job role not found"):
        SearchProfileService.create_profile(db, 999)
    profile = SearchProfileService.create_profile(db, db.info["role_id"])
    with pytest.raises(ValueError, match="already exists"):
        SearchProfileService.create_profile(db, db.info["role_id"])
    with pytest.raises(ValueError, match="Invalid term category"):
        SearchProfileService.add_term(db, profile.id, "x", "unsupported")
    with pytest.raises(ValueError, match="Search profile not found"):
        SearchProfileService.list_terms(db, 999)
    with pytest.raises(ValueError, match="Search term not found"):
        SearchProfileService.remove_term(db, 999)


def test_preference_validation(db):
    profile = SearchProfileService.create_profile(db, db.info["role_id"])
    with pytest.raises(ValueError, match="cannot exceed"):
        SearchProfileService.update_preferences(db, profile.id, min_experience_years=5, max_experience_years=2)
    with pytest.raises(ValueError, match="Remote preference"):
        SearchProfileService.update_preferences(db, profile.id, remote_preference="sometimes")

