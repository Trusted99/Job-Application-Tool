from career_intelligence.domain.models import ProviderCredential
from career_intelligence.modules.job_discovery.adzuna import (
    ADZUNA_APP_ID_ENV,
    ADZUNA_APP_KEY_ENV,
    check_adzuna_credentials,
    register_adzuna,
)


def test_register_adzuna_uses_environment_references_only(db):
    source = register_adzuna(db)
    credentials = db.query(ProviderCredential).filter_by(provider_key="adzuna").order_by(ProviderCredential.name).all()
    assert source.source_type == "adzuna"
    assert [item.name for item in credentials] == ["app_id", "app_key"]
    assert [item.environment_variable for item in credentials] == [ADZUNA_APP_ID_ENV, ADZUNA_APP_KEY_ENV]
    assert all("dummy-app-id" not in item.__dict__.values() for item in credentials)
    assert all("dummy-app-key" not in item.__dict__.values() for item in credentials)


def test_adzuna_credentials_missing_is_reported_without_values(db, monkeypatch):
    register_adzuna(db)
    monkeypatch.delenv(ADZUNA_APP_ID_ENV, raising=False)
    monkeypatch.delenv(ADZUNA_APP_KEY_ENV, raising=False)
    status = check_adzuna_credentials(db)
    assert not status.available
    assert status.missing == ("app_id", "app_key")
    assert status.disabled == ()


def test_adzuna_credentials_configured_is_available(db, monkeypatch):
    register_adzuna(db)
    monkeypatch.setenv(ADZUNA_APP_ID_ENV, "dummy-app-id")
    monkeypatch.setenv(ADZUNA_APP_KEY_ENV, "dummy-app-key")
    status = check_adzuna_credentials(db)
    assert status.available
    assert status.missing == ()
    assert status.disabled == ()


def test_disabled_adzuna_credential_is_not_available(db, monkeypatch):
    register_adzuna(db)
    monkeypatch.setenv(ADZUNA_APP_ID_ENV, "dummy-app-id")
    monkeypatch.setenv(ADZUNA_APP_KEY_ENV, "dummy-app-key")
    app_key = db.query(ProviderCredential).filter_by(provider_key="adzuna", name="app_key").one()
    app_key.is_enabled = False
    db.commit()
    status = check_adzuna_credentials(db)
    assert not status.available
    assert status.missing == ()
    assert status.disabled == ("app_key",)


def test_adzuna_registration_is_idempotent(db):
    first = register_adzuna(db)
    second = register_adzuna(db)
    assert first.id == second.id
    assert db.query(ProviderCredential).filter_by(provider_key="adzuna").count() == 2
from pathlib import Path



def test_secret_file_conventions_are_preserved():
    project_root = Path(__file__).resolve().parents[2]
    example = (project_root / ".env.example").read_text(encoding="utf-8")
    gitignore = (project_root / ".gitignore").read_text(encoding="utf-8")
    assert "ADZUNA_APP_ID=" in example
    assert "ADZUNA_APP_KEY=" in example
    assert ".env" in gitignore
