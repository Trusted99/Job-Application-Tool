from career_intelligence.domain.models import JobCollectionRun, JobRoleMatch, RoleSearchProfile, SourceListing
from career_intelligence.integrations.job_discovery.schemas import NormalizedJobPosting
from career_intelligence.modules.job_discovery.credentials import CredentialService
from career_intelligence.modules.job_discovery.orchestration import DiscoveryOrchestrationService
from career_intelligence.modules.job_discovery.reporting import DiscoveryReportService
from career_intelligence.modules.job_discovery.service import JobSourceService


class StaticConnector:
    def __init__(self, response):
        self.response = response

    def collect(self, source, *, country, location, credentials):
        return self.response


class FailingConnector:
    def collect(self, source, *, country, location, credentials):
        raise RuntimeError("provider failed")


def source(db, name, **kwargs):
    return JobSourceService.create(db, name, name.casefold(), supported_countries=["GH"], **kwargs)


def posting(external_id="one", title="Data Analyst"):
    return NormalizedJobPosting(
        external_id=external_id, title=title, company_name="Acme", location="Accra",
        country="GH", description="Analyze data", raw_payload={"id": external_id},
    )


def test_successful_collection_persists_jobs_and_role_matches(db):
    profile = RoleSearchProfile(job_role_id=db.info["role_id"], preferred_countries=["GH"], preferred_locations=["Accra"])
    db.add(profile)
    db.commit()
    provider = source(db, "Working")
    registry = __import__("career_intelligence.modules.job_discovery.connectors", fromlist=["ConnectorRegistry"]).ConnectorRegistry()
    registry.register(provider.source_type, StaticConnector([posting()]))
    report = DiscoveryOrchestrationService(registry).run_discovery(db)
    run = report.runs[0]
    assert run.status == "completed"
    assert run.jobs_retrieved == 1
    assert run.jobs_normalized == 1
    assert run.listings_created == 1
    assert run.canonical_jobs_created == 1
    assert db.query(SourceListing).count() == 1
    assert db.query(JobRoleMatch).count() == 1


def test_multiple_providers_continue_after_one_failure(db):
    good = source(db, "Good")
    bad = source(db, "Bad")
    from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
    registry = ConnectorRegistry()
    registry.register(good.source_type, StaticConnector([posting()]))
    registry.register(bad.source_type, FailingConnector())
    report = DiscoveryOrchestrationService(registry).run_discovery(db, country="GH", location="Accra")
    statuses = {run.job_source_id: run.status for run in report.runs}
    assert statuses[good.id] == "completed"
    assert statuses[bad.id] == "failed"
    assert db.query(SourceListing).count() == 1


def test_unsupported_country_is_skipped_with_reason(db):
    provider = JobSourceService.create(db, "Provider", "provider", supported_countries=["NG"])
    report = DiscoveryOrchestrationService().run_discovery(db, country="GH")
    run = next(item for item in report.runs if item.job_source_id == provider.id)
    assert run.status == "skipped"
    assert run.providers_skipped["provider"]


def test_missing_credentials_skip_provider_without_request(db):
    provider = source(db, "Secured", authentication={"required": True, "credentials": ["api_key"]})
    from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
    registry = ConnectorRegistry()
    registry.register(provider.source_type, StaticConnector([posting()]))
    report = DiscoveryOrchestrationService(registry).run_discovery(db, country="GH")
    run = next(item for item in report.runs if item.job_source_id == provider.id)
    assert run.status == "skipped"
    assert "credential" in run.skip_reason.lower()
    assert db.query(SourceListing).count() == 0


def test_partial_invalid_records_and_duplicate_candidates_are_reported(db):
    provider = source(db, "Provider")
    from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
    registry = ConnectorRegistry()
    registry.register(provider.source_type, StaticConnector([
        posting("one"), posting("two"), {"unexpected": "invalid"},
    ]))
    run = DiscoveryOrchestrationService(registry).run_discovery(db, country="GH").runs[0]
    assert run.status == "partial"
    assert run.jobs_retrieved == 3
    assert run.jobs_normalized == 2
    assert run.duplicate_candidates == 1
    assert run.warnings


def test_reporting_service_returns_latest_history_and_provider_statistics(db):
    provider = source(db, "Provider")
    from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
    registry = ConnectorRegistry()
    registry.register(provider.source_type, StaticConnector([posting()]))
    orchestration = DiscoveryOrchestrationService(registry)
    orchestration.run_discovery(db, country="GH")
    latest = DiscoveryReportService.latest(db)
    assert latest is not None
    assert DiscoveryReportService.history(db, limit=5)[0].id == latest.id
    performance = DiscoveryReportService.provider_performance(db)
    assert performance[0]["jobs_retrieved"] == 1
    assert DiscoveryReportService.summarize(latest)["status"] == latest.status


def test_repeated_discovery_updates_existing_listing_and_role_match(db):
    profile = RoleSearchProfile(job_role_id=db.info["role_id"], preferred_countries=["GH"])
    db.add(profile)
    db.commit()
    provider = source(db, "Provider")
    from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry
    registry = ConnectorRegistry()
    registry.register(provider.source_type, StaticConnector([posting()]))
    orchestration = DiscoveryOrchestrationService(registry)
    first = orchestration.run_discovery(db).runs[0]
    second = orchestration.run_discovery(db).runs[0]
    assert first.listings_created == 1
    assert second.listings_created == 0
    assert second.listings_updated == 1
    assert db.query(SourceListing).count() == 1
    assert db.query(JobRoleMatch).count() == 1
