
import json
import logging

import typer
from rich.console import Console
from rich.table import Table
from sqlalchemy import text

from career_intelligence.core.config import settings
from career_intelligence.core.database import DATABASE_URL, engine
from career_intelligence.core.logging import setup_logging
from career_intelligence.core.session import SessionLocal
from career_intelligence.domain.models import RoleSearchTerm

from career_intelligence.modules.candidate.service import CandidateService
from career_intelligence.modules.career_tracks.service import CareerTrackService
from career_intelligence.modules.job_roles.service import JobRoleService
from career_intelligence.modules.search_profiles.service import SearchProfileService
from career_intelligence.modules.job_discovery.orchestration import DiscoveryOrchestrationService
from career_intelligence.modules.job_discovery.reporting import DiscoveryReportService
from career_intelligence.modules.job_discovery.intelligence_reporting import UnifiedIntelligenceReportService
from career_intelligence.modules.portfolio_alignment import PortfolioAlignmentService


# ============================================================
# APPLICATION INITIALIZATION
# ============================================================

app = typer.Typer(
    name="career",
    help="Career Intelligence Hub - Personal Career Intelligence Platform",
    no_args_is_help=True,
)

console = Console()
logger = logging.getLogger(__name__)


# ============================================================
# COMMAND GROUPS
# ============================================================

db_app = typer.Typer(name="db", help="Database management.")
profile_app = typer.Typer(name="profile", help="Manage candidate profile.")
tracks_app = typer.Typer(name="tracks", help="Manage career tracks.")
roles_app = typer.Typer(name="roles", help="Manage job roles.")
search_profiles_app = typer.Typer(name="search-profiles", help="Manage role search profiles.")
search_terms_app = typer.Typer(name="terms", help="Manage profile search terms.")
discovery_app = typer.Typer(name="discovery", help="Run and inspect job discovery.")
intelligence_app = typer.Typer(name="intelligence", help="Inspect unified market, employer and problem intelligence.")
portfolio_app = typer.Typer(name="portfolio", help="Inspect project portfolio artifacts and market alignment.")
search_profiles_app.add_typer(search_terms_app, name="terms")

app.add_typer(db_app, name="db")
app.add_typer(profile_app, name="profile")
app.add_typer(tracks_app, name="tracks")
app.add_typer(roles_app, name="roles")
app.add_typer(search_profiles_app, name="search-profiles")
app.add_typer(discovery_app, name="discovery")
app.add_typer(intelligence_app, name="intelligence")
app.add_typer(portfolio_app, name="portfolio")


# ============================================================
# APPLICATION CALLBACK
# ============================================================

@app.callback()
def main():
    """Initialize the application."""
    setup_logging()
    # SQL echo is useful while developing database code, but not in the CLI's
    # regular command output (including when the local .env enables DEBUG).
    engine.echo = False
    logger.info("Career Intelligence Hub started")


# ============================================================
# APPLICATION STATUS
# ============================================================

@app.command()
def status():
    """Display application status."""

    console.print(f"\n[bold green]{settings.app_name}[/bold green]")
    console.print("[green]Application initialized successfully.[/green]")
    console.print(f"Environment: {settings.app_env}")
    console.print(f"Debug mode: {settings.debug}")
    console.print(f"Log level: {settings.log_level}")


# ============================================================
# DATABASE COMMANDS
# ============================================================

@db_app.command("check")
def database_check():
    """Check database connectivity."""

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        console.print("[bold green]Database connection successful![/bold green]")
        console.print(f"Database: {DATABASE_URL.database}")
        console.print(f"Driver: {DATABASE_URL.drivername}")

    except Exception:
        logger.exception("Database health check failed")
        console.print("[bold red]Database connection failed![/bold red]")
        raise typer.Exit(code=1)


@discovery_app.command("run")
def run_discovery(
    country: str | None = typer.Option(None, help="Override the country from active search profiles."),
    location: str | None = typer.Option(None, help="Optional location override."),
):
    """Run discovery through registered providers."""
    with SessionLocal() as db:
        report = DiscoveryOrchestrationService().run_discovery(db, country=country, location=location)
        console.print(f"[green]Discovery completed for {len(report.runs)} provider run(s).[/green]")
        for run in report.runs:
            console.print(f"Run {run.id}: {run.status} | retrieved {run.jobs_retrieved} | errors {run.errors_count}")


@discovery_app.command("latest")
def latest_discovery_report():
    """Show the latest discovery run report."""
    with SessionLocal() as db:
        run = DiscoveryReportService.latest(db)
        summary = DiscoveryReportService.summarize(run)
        if summary is None:
            console.print("[yellow]No discovery runs found.[/yellow]")
            return
        for key, value in summary.items():
            console.print(f"{key}: {value}")


@discovery_app.command("history")
def discovery_history(limit: int = typer.Option(20, min=1, max=100)):
    """List recent discovery runs."""
    with SessionLocal() as db:
        runs = DiscoveryReportService.history(db, limit=limit)
        if not runs:
            console.print("[yellow]No discovery runs found.[/yellow]")
            return
        table = Table(title="Discovery History")
        for heading in ("ID", "Source", "Status", "Retrieved", "Created", "Errors"):
            table.add_column(heading)
        for run in runs:
            table.add_row(str(run.id), str(run.job_source_id), run.status, str(run.jobs_retrieved),
                          str(run.listings_created), str(run.errors_count))
        console.print(table)


def _print_intelligence(payload: dict) -> None:
    console.print_json(json.dumps(payload, default=str))


@intelligence_app.command("market")
def intelligence_market(days: int | None = typer.Option(None, min=1, help="Limit results to jobs observed in the last N days.")):
    """Show unified job-market demand and recurring problems."""
    from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod
    with SessionLocal() as db:
        _print_intelligence(UnifiedIntelligenceReportService.market(db, period=DemandPeriod.days(days) if days else None))


@intelligence_app.command("track")
def intelligence_track(track_id: int, days: int | None = typer.Option(None, min=1, help="Limit results to the last N days.")):
    """Show intelligence for a configured career track."""
    from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod
    try:
        with SessionLocal() as db:
            _print_intelligence(UnifiedIntelligenceReportService.career_track(db, track_id, period=DemandPeriod.days(days) if days else None))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@intelligence_app.command("employer")
def intelligence_employer(employer_id: int, days: int | None = typer.Option(None, min=1, help="Limit results to the last N days.")):
    """Show a consolidated employer intelligence profile."""
    from career_intelligence.modules.job_discovery.market_intelligence import DemandPeriod
    try:
        with SessionLocal() as db:
            _print_intelligence(UnifiedIntelligenceReportService.employer(db, employer_id, period=DemandPeriod.days(days) if days else None))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@intelligence_app.command("problem")
def intelligence_problem(problem_id: int):
    """Show evidence and context for a recurring market problem."""
    try:
        with SessionLocal() as db:
            _print_intelligence(UnifiedIntelligenceReportService.problem(db, problem_id))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@intelligence_app.command("opportunity")
def intelligence_opportunity(job_id: int):
    """Show an evidence-backed opportunity summary for a canonical job."""
    try:
        with SessionLocal() as db:
            _print_intelligence(UnifiedIntelligenceReportService.opportunity(db, job_id))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@portfolio_app.command("report")
def portfolio_report(plan_id: int):
    """Show portfolio readiness and opportunity alignment for an execution plan."""
    try:
        with SessionLocal() as db:
            _print_intelligence(PortfolioAlignmentService.report(db, plan_id))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@portfolio_app.command("readiness")
def portfolio_readiness(plan_id: int):
    """Show artifact-based portfolio readiness indicators and gaps."""
    try:
        with SessionLocal() as db:
            _print_intelligence(PortfolioAlignmentService.readiness(db, plan_id))
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


# ============================================================
# CANDIDATE PROFILE COMMANDS
# ============================================================

@profile_app.command("create")
def create_profile():
    """Create the candidate profile."""

    console.print("\n[bold cyan]Create Candidate Profile[/bold cyan]\n")

    full_name = typer.prompt("Full name")
    email = typer.prompt("Email address", default="")
    location = typer.prompt("Location", default="")
    summary = typer.prompt("Professional summary", default="")

    try:
        with SessionLocal() as db:
            candidate = CandidateService.create_profile(
                db=db,
                full_name=full_name,
                email=email or None,
                location=location or None,
                professional_summary=summary or None,
            )
            candidate_id = candidate.id

        console.print(f"[green]Profile created successfully! ID: {candidate_id}[/green]")

    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    except Exception:
        logger.exception("Candidate profile creation failed")
        console.print("[red]Could not create candidate profile.[/red]")
        raise typer.Exit(code=1)


@profile_app.command("show")
def show_profile():
    """Display the candidate profile."""

    with SessionLocal() as db:
        candidate = CandidateService.get_profile(db)

        if candidate is None:
            console.print("[yellow]No candidate profile found.[/yellow]")
            return

        console.print("\n[bold cyan]Candidate Profile[/bold cyan]\n")
        console.print(f"ID: {candidate.id}")
        console.print(f"Name: {candidate.full_name or 'Not provided'}")
        console.print(f"Email: {candidate.email or 'Not provided'}")
        console.print(f"Location: {candidate.location or 'Not provided'}")
        console.print(
            f"Professional Summary: {candidate.professional_summary or 'Not provided'}"
        )


# ============================================================
# CAREER TRACK COMMANDS
# ============================================================

@tracks_app.command("add")
def add_track():
    """Create a career track."""

    name = typer.prompt("Career track name")
    description = typer.prompt("Description", default="")

    try:
        with SessionLocal() as db:
            candidate = CandidateService.get_profile(db)

            if candidate is None:
                console.print("[red]Create your candidate profile first.[/red]")
                raise typer.Exit(code=1)

            track = CareerTrackService.create_track(
                db=db,
                candidate_id=candidate.id,
                name=name,
                description=description or None,
            )

            track_id = track.id
            track_name = track.name

        console.print(f"[green]Career track created: {track_name} (ID: {track_id})[/green]")

    except typer.Exit:
        raise

    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@tracks_app.command("list")
def list_tracks(
    include_inactive: bool = typer.Option(False, "--all"),
):
    """List career tracks."""

    with SessionLocal() as db:
        tracks = CareerTrackService.list_tracks(
            db=db,
            include_inactive=include_inactive,
        )

        if not tracks:
            console.print("[yellow]No career tracks found.[/yellow]")
            return

        table = Table(title="Career Tracks")
        table.add_column("ID")
        table.add_column("Name")
        table.add_column("Description")
        table.add_column("Job Roles")
        table.add_column("Status")

        for track in tracks:
            table.add_row(
                str(track.id),
                track.name,
                track.description or "-",
                str(len(track.job_roles)),
                "Active" if track.is_active else "Inactive",
            )

        console.print(table)


@tracks_app.command("show")
def show_track(track_id: int):
    """Show career track details."""

    with SessionLocal() as db:
        track = CareerTrackService.get_track(db, track_id)

        if track is None:
            console.print("[red]Career track not found.[/red]")
            raise typer.Exit(code=1)

        console.print(f"\n[bold cyan]{track.name}[/bold cyan]")
        console.print(f"ID: {track.id}")
        console.print(f"Description: {track.description or '-'}")
        console.print(f"Status: {'Active' if track.is_active else 'Inactive'}")

        console.print("\n[bold]Job Roles[/bold]")

        if not track.job_roles:
            console.print("No job roles added.")
        else:
            for role in track.job_roles:
                console.print(f"- {role.title}")


@tracks_app.command("edit")
def edit_track(track_id: int):
    """Edit a career track."""

    with SessionLocal() as db:
        track = CareerTrackService.get_track(db, track_id)

        if track is None:
            console.print("[red]Career track not found.[/red]")
            raise typer.Exit(code=1)

        name = typer.prompt("New name", default=track.name)
        description = typer.prompt(
            "New description",
            default=track.description or "",
        )

        try:
            updated = CareerTrackService.update_track(
                db=db,
                track_id=track_id,
                name=name,
                description=description,
            )

            console.print(f"[green]Updated: {updated.name}[/green]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@tracks_app.command("archive")
def archive_track(track_id: int):
    """Archive a career track."""

    if not typer.confirm(f"Archive career track {track_id}?"):
        console.print("[yellow]Cancelled.[/yellow]")
        raise typer.Exit()

    with SessionLocal() as db:
        try:
            track = CareerTrackService.archive_track(db, track_id)
            console.print(f"[green]Archived: {track.name}[/green]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


# ============================================================
# JOB ROLE COMMANDS
# ============================================================

@roles_app.command("add")
def add_role():
    """Create a job role under a career track."""

    console.print("\n[bold cyan]Create Job Role[/bold cyan]\n")

    with SessionLocal() as db:
        tracks = CareerTrackService.list_tracks(db)

        if not tracks:
            console.print("[yellow]Create an active career track first.[/yellow]")
            raise typer.Exit(code=1)

        table = Table(title="Available Career Tracks")
        table.add_column("ID")
        table.add_column("Career Track")

        for track in tracks:
            table.add_row(str(track.id), track.name)

        console.print(table)

        career_track_id = typer.prompt(
            "Career track ID",
            type=int,
        )

        title = typer.prompt("Job role title")
        description = typer.prompt("Description", default="")
        seniority = typer.prompt("Seniority", default="")

        try:
            role = JobRoleService.create_role(
                db=db,
                career_track_id=career_track_id,
                title=title,
                description=description or None,
                seniority=seniority or None,
            )

            console.print(
                f"[green]Job role created: {role.title} (ID: {role.id})[/green]"
            )

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@roles_app.command("list")
def list_roles(
    track_id: int | None = typer.Option(
        None,
        "--track-id",
        help="Filter by career track ID.",
    ),
    include_inactive: bool = typer.Option(
        False,
        "--all",
        help="Include inactive roles.",
    ),
    include_archived: bool = typer.Option(
        False,
        "--archived",
        help="Include archived roles.",
    ),
):
    """List job roles."""

    with SessionLocal() as db:
        roles = JobRoleService.list_roles(
            db=db,
            career_track_id=track_id,
            include_inactive=include_inactive,
            include_archived=include_archived,
        )

        if not roles:
            console.print("[yellow]No job roles found.[/yellow]")
            return

        table = Table(title="Job Roles")
        table.add_column("ID")
        table.add_column("Title")
        table.add_column("Career Track")
        table.add_column("Seniority")
        table.add_column("Status")

        for role in roles:
            status_text = (
                "Archived" if role.is_archived
                else "Active" if role.is_active
                else "Inactive"
            )

            table.add_row(
                str(role.id),
                role.title,
                role.career_track.name,
                role.seniority or "-",
                status_text,
            )

        console.print(table)


@roles_app.command("show")
def show_role(role_id: int):
    """Display job role details."""

    with SessionLocal() as db:
        role = JobRoleService.get_role(db, role_id)

        if role is None:
            console.print("[red]Job role not found.[/red]")
            raise typer.Exit(code=1)

        console.print("\n[bold cyan]Job Role Details[/bold cyan]\n")
        console.print(f"ID: {role.id}")
        console.print(f"Title: {role.title}")
        console.print(f"Career Track: {role.career_track.name}")
        console.print(f"Seniority: {role.seniority or '-'}")
        console.print(f"Description: {role.description or '-'}")
        console.print(f"Active: {role.is_active}")
        console.print(f"Archived: {role.is_archived}")
        console.print(
            f"Search Profile: {'Configured' if role.search_profile else 'Not configured'}"
        )


@roles_app.command("edit")
def edit_role(role_id: int):
    """Edit a job role."""

    with SessionLocal() as db:
        role = JobRoleService.get_role(db, role_id)

        if role is None:
            console.print("[red]Job role not found.[/red]")
            raise typer.Exit(code=1)

        title = typer.prompt("New title", default=role.title)
        description = typer.prompt(
            "New description",
            default=role.description or "",
        )
        seniority = typer.prompt(
            "New seniority",
            default=role.seniority or "",
        )

        try:
            updated = JobRoleService.update_role(
                db=db,
                role_id=role_id,
                title=title,
                description=description,
                seniority=seniority,
            )

            console.print(f"[green]Updated: {updated.title}[/green]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@roles_app.command("enable")
def enable_role(role_id: int):
    """Enable a job role."""

    with SessionLocal() as db:
        try:
            role = JobRoleService.set_active(
                db=db,
                role_id=role_id,
                is_active=True,
            )

            console.print(f"[green]Enabled: {role.title}[/green]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@roles_app.command("disable")
def disable_role(role_id: int):
    """Disable a job role."""

    with SessionLocal() as db:
        try:
            role = JobRoleService.set_active(
                db=db,
                role_id=role_id,
                is_active=False,
            )

            console.print(f"[yellow]Disabled: {role.title}[/yellow]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@roles_app.command("archive")
def archive_role(role_id: int):
    """Archive a job role without deleting it."""

    if not typer.confirm(f"Archive job role {role_id}?"):
        console.print("[yellow]Cancelled.[/yellow]")
        raise typer.Exit()

    with SessionLocal() as db:
        try:
            role = JobRoleService.archive_role(db, role_id)
            console.print(f"[green]Archived: {role.title}[/green]")

        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


# ============================================================
# ENTRY POINT
# ============================================================

def _split_values(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@search_profiles_app.command("create")
def create_search_profile():
    """Create a search profile for a job role."""
    with SessionLocal() as db:
        roles = JobRoleService.list_roles(db, include_inactive=True)
        if not roles:
            console.print("[yellow]Create a job role first.[/yellow]")
            raise typer.Exit(code=1)
        table = Table(title="Available Job Roles")
        table.add_column("ID")
        table.add_column("Role")
        table.add_column("Career Track")
        for role in roles:
            table.add_row(str(role.id), role.title, role.career_track.name)
        console.print(table)
        role_id = typer.prompt("Job role ID", type=int)
        location = typer.prompt("Preferred location", default="")
        remote = typer.prompt("Remote preference (any/remote/hybrid/onsite)", default="any")
        seniority = typer.prompt("Preferred seniority", default="")
        countries = typer.prompt("Preferred countries (comma separated)", default="")
        locations = typer.prompt("Preferred locations (comma separated)", default="")
        employment_types = typer.prompt("Employment types (comma separated)", default="")
        min_years = typer.prompt("Minimum experience years (blank for any)", default="")
        max_years = typer.prompt("Maximum experience years (blank for any)", default="")
        try:
            profile = SearchProfileService.create_profile(
                db, role_id, location=location, remote_preference=remote,
                preferred_seniority=seniority,
                preferred_countries=_split_values(countries),
                preferred_locations=_split_values(locations),
                employment_types=_split_values(employment_types),
                min_experience_years=float(min_years) if min_years else None,
                max_experience_years=float(max_years) if max_years else None,
            )
            console.print(f"[green]Search profile created (ID: {profile.id}).[/green]")
        except (ValueError, TypeError) as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@search_profiles_app.command("list")
def list_search_profiles():
    """List configured search profiles."""
    with SessionLocal() as db:
        profiles = SearchProfileService.list_profiles(db)
        if not profiles:
            console.print("[yellow]No search profiles found.[/yellow]")
            return
        table = Table(title="Role Search Profiles")
        for heading in ("ID", "Job Role", "Remote", "Locations", "Terms", "Enabled"):
            table.add_column(heading)
        for profile in profiles:
            table.add_row(str(profile.id), profile.job_role.title, profile.remote_preference,
                          ", ".join(profile.preferred_locations or profile.preferred_countries) or profile.location or "-",
                          str(len(profile.search_terms)), "Yes" if profile.is_enabled else "No")
        console.print(table)


@search_profiles_app.command("show")
def show_search_profile(profile_id: int):
    """Show profile preferences and terms."""
    with SessionLocal() as db:
        profile = SearchProfileService.get_profile(db, profile_id)
        if profile is None:
            console.print("[red]Search profile not found.[/red]")
            raise typer.Exit(code=1)
        console.print(f"[bold cyan]Search Profile {profile.id}: {profile.job_role.title}[/bold cyan]")
        console.print(f"Seniority: {profile.preferred_seniority or '-'}")
        console.print(f"Countries: {', '.join(profile.preferred_countries) or '-'}")
        console.print(f"Locations: {', '.join(profile.preferred_locations) or profile.location or '-'}")
        console.print(f"Remote: {profile.remote_preference}")
        console.print(f"Employment types: {', '.join(profile.employment_types) or profile.employment_type or '-'}")
        console.print(f"Experience: {profile.min_experience_years if profile.min_experience_years is not None else '-'} to {profile.max_experience_years if profile.max_experience_years is not None else '-'} years")
        console.print(f"Enabled: {profile.is_enabled}")
        terms = Table(title="Search Terms")
        terms.add_column("ID")
        terms.add_column("Category")
        terms.add_column("Term")
        for item in profile.search_terms:
            terms.add_row(str(item.id), item.term_type, item.term)
        console.print(terms)


@search_profiles_app.command("edit")
def edit_search_profile(profile_id: int):
    """Edit a profile's search preferences."""
    with SessionLocal() as db:
        profile = SearchProfileService.get_profile(db, profile_id)
        if profile is None:
            console.print("[red]Search profile not found.[/red]")
            raise typer.Exit(code=1)
        try:
            remote = typer.prompt("Remote preference", default=profile.remote_preference)
            seniority = typer.prompt("Preferred seniority", default=profile.preferred_seniority or "")
            countries = typer.prompt("Preferred countries (comma separated)", default=", ".join(profile.preferred_countries))
            locations = typer.prompt("Preferred locations (comma separated)", default=", ".join(profile.preferred_locations))
            employment = typer.prompt("Employment types (comma separated)", default=", ".join(profile.employment_types))
            minimum = typer.prompt("Minimum experience years", default="" if profile.min_experience_years is None else str(profile.min_experience_years))
            maximum = typer.prompt("Maximum experience years", default="" if profile.max_experience_years is None else str(profile.max_experience_years))
            enabled = typer.confirm("Enable profile?", default=profile.is_enabled)
            SearchProfileService.update_preferences(
                db, profile_id, remote_preference=remote, preferred_seniority=seniority,
                preferred_countries=_split_values(countries), preferred_locations=_split_values(locations),
                employment_types=_split_values(employment), min_experience_years=float(minimum) if minimum else None,
                max_experience_years=float(maximum) if maximum else None, is_enabled=enabled,
            )
            console.print("[green]Search profile updated.[/green]")
        except (ValueError, TypeError) as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@search_terms_app.command("add")
def add_search_term(profile_id: int):
    """Add an alternative title, keyword, skill, or exclusion."""
    category = typer.prompt("Category (alternative_title/keyword/required_skill/exclusion)")
    term = typer.prompt("Term")
    try:
        with SessionLocal() as db:
            item = SearchProfileService.add_term(db, profile_id, term, category)
        console.print(f"[green]Added {item.term_type} term (ID: {item.id}).[/green]")
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@search_terms_app.command("list")
def list_search_terms(profile_id: int):
    """List a profile's search terms."""
    try:
        with SessionLocal() as db:
            items = SearchProfileService.list_terms(db, profile_id)
        table = Table(title=f"Search Terms for Profile {profile_id}")
        table.add_column("ID")
        table.add_column("Category")
        table.add_column("Term")
        for item in items:
            table.add_row(str(item.id), item.term_type, item.term)
        console.print(table)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)


@search_terms_app.command("edit")
def edit_search_term(term_id: int):
    """Edit a search term."""
    with SessionLocal() as db:
        item = db.get(RoleSearchTerm, term_id)
        if item is None:
            console.print("[red]Search term not found.[/red]")
            raise typer.Exit(code=1)
        term = typer.prompt("Term", default=item.term)
        category = typer.prompt("Category", default=item.term_type)
        try:
            SearchProfileService.update_term(db, term_id, term=term, term_type=category)
            console.print("[green]Search term updated.[/green]")
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)


@search_terms_app.command("remove")
def remove_search_term(term_id: int):
    """Remove a search term."""
    if not typer.confirm(f"Remove search term {term_id}?", default=False):
        console.print("[yellow]Cancelled.[/yellow]")
        raise typer.Exit()
    try:
        with SessionLocal() as db:
            SearchProfileService.remove_term(db, term_id)
        console.print("[green]Search term removed.[/green]")
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

if __name__ == "__main__":
    app()
