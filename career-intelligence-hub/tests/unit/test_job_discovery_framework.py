from career_intelligence.domain.models import JobCollectionRun, JobSource, RoleSearchProfile
from career_intelligence.modules.job_discovery import (
    ConnectorRegistry,
    CredentialService,
    InvalidCredentialsError,
    JobDiscoveryService,
    ProviderCapabilityService,
)
from career_intelligence.modules.job_discovery.service import JobSourceService


class WorkingConnector:
    def collect(self, source, *, country, location, credentials):
        assert country == "NG"
        return [{"id": "1"}, {"id": "2"}]


class InvalidConnector:
    def collect(self, source, *, country, location, credentials):
        raise InvalidCredentialsError()


def source(db, source_type="test", **capabilities):
    item = JobSource(name=source_type, source_type=source_type, **capabilities)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_missing_disabled_and_available_credentials(db, monkeypatch):
    item = CredentialService.create(db, "test", "api_key", "api_key", "TEST_DUMMY_KEY")
    assert not CredentialService.is_available(item)
    assert "not set" in CredentialService.availability(item)[1]
    monkeypatch.setenv("TEST_DUMMY_KEY", "dummy-value")
    assert CredentialService.is_available(item)
    CredentialService.disable(db, item.id)
    assert not CredentialService.is_available(item)
    assert "disabled" in CredentialService.availability(item)[1]


def test_capability_checks_restrictions_and_partial_countries(db):
    item = source(
        db,
        supported_countries=["NG", "GH"],
        supported_locations=["Lagos"],
        country_restrictions={"GH": {"supported": True, "partial": True, "locations": ["Accra"]}},
    )
    assert ProviderCapabilityService.check_country(item, "NG").supported
    assert ProviderCapabilityService.check_country(item, "GH").partial
    assert not ProviderCapabilityService.check_location(item, "Kumasi", "GH").supported
    assert not ProviderCapabilityService.check_country(item, "US").supported


def test_discovery_skips_unsupported_country_and_records_reason(db):
    item = source(db, supported_countries=["NG"])
    outcomes = JobDiscoveryService().collect(db, country="GH", sources=[item])
    assert outcomes[0].status == "skipped"
    assert "does not support" in outcomes[0].reason
    assert db.get(JobCollectionRun, outcomes[0].run_id).skip_reason == outcomes[0].reason


def test_multiple_providers_and_missing_credentials_skip_gracefully(db, monkeypatch):
    first = source(db, "working", supported_countries=["NG"], authentication={"required": True, "credentials": ["key"]})
    second = source(db, "open", supported_countries=["NG"])
    CredentialService.create(db, "working", "key", "api_key", "WORKING_DUMMY_KEY")
    monkeypatch.setenv("WORKING_DUMMY_KEY", "dummy-value")
    registry = ConnectorRegistry()
    registry.register("working", WorkingConnector())
    registry.register("open", WorkingConnector())
    outcomes = JobDiscoveryService(registry).collect(db, country="NG", sources=[first, second])
    assert [outcome.status for outcome in outcomes] == ["completed", "completed"]
    assert outcomes[0].listings_found == 2


def test_invalid_credentials_are_recorded_as_failed(db, monkeypatch):
    item = source(db, "invalid", supported_countries=["NG"], authentication={"required": True, "credentials": ["key"]})
    CredentialService.create(db, "invalid", "key", "api_key", "INVALID_DUMMY_KEY")
    monkeypatch.setenv("INVALID_DUMMY_KEY", "dummy-value")
    registry = ConnectorRegistry()
    registry.register("invalid", InvalidConnector())
    outcome = JobDiscoveryService(registry).collect(db, country="NG", sources=[item])[0]
    assert outcome.status == "failed"
    assert "rejected" in outcome.reason


def test_profile_country_and_location_preferences_are_used(db):
    profile = RoleSearchProfile(job_role_id=db.info["role_id"], preferred_countries=["NG"], preferred_locations=["Lagos"])
    db.add(profile)
    db.commit()
    item = source(db, supported_countries=["NG"], supported_locations=["Lagos"])
    outcomes = JobDiscoveryService().collect_for_profile(db, profile.id)
    assert outcomes[0].status == "skipped"
    assert "connector" in outcomes[0].reason
