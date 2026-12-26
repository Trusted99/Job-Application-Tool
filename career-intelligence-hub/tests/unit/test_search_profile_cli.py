from typer.testing import CliRunner

from career_intelligence.cli import main as cli
from career_intelligence.modules.search_profiles.service import SearchProfileService


runner = CliRunner()


def test_search_profile_commands_registered():
    result = runner.invoke(cli.app, ["search-profiles", "--help"])
    assert result.exit_code == 0
    assert "create" in result.output
    assert "terms" in result.output
    result = runner.invoke(cli.app, ["search-profiles", "terms", "--help"])
    assert result.exit_code == 0
    assert all(command in result.output for command in ("add", "list", "edit", "remove"))


def test_profile_and_term_cli(monkeypatch, db):
    profile = SearchProfileService.create_profile(db, db.info["role_id"])

    class SessionContext:
        def __enter__(self):
            return db

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(cli, "SessionLocal", SessionContext)
    result = runner.invoke(cli.app, ["search-profiles", "list"])
    assert result.exit_code == 0
    assert "Data Analyst" in result.output
    result = runner.invoke(cli.app, ["search-profiles", "terms", "add", str(profile.id)],
                           input="required_skill\nPython\n")
    assert result.exit_code == 0
    assert "Added required_skill" in result.output
    result = runner.invoke(cli.app, ["search-profiles", "terms", "list", str(profile.id)])
    assert result.exit_code == 0
    assert "Python" in result.output

