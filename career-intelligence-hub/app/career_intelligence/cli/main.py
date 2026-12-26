
import logging

import typer
from rich.console import Console
from rich.table import Table
from sqlalchemy import text

from career_intelligence.core.config import settings
from career_intelligence.core.database import DATABASE_URL, engine
from career_intelligence.core.logging import setup_logging
from career_intelligence.core.session import SessionLocal

from career_intelligence.modules.candidate.service import (
    CandidateService,
)

from career_intelligence.modules.career_tracks.service import (
    CareerTrackService,
)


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

db_app = typer.Typer(
    name="db",
    help="Database management commands.",
)

profile_app = typer.Typer(
    name="profile",
    help="Manage candidate profile.",
)

tracks_app = typer.Typer(
    name="tracks",
    help="Manage career tracks.",
)

app.add_typer(db_app, name="db")
app.add_typer(profile_app, name="profile")
app.add_typer(tracks_app, name="tracks")


# ============================================================
# APPLICATION CALLBACK
# ============================================================

@app.callback()
def main():
    """Initialize the Career Intelligence Hub CLI."""

    setup_logging()

    logger.info("Career Intelligence Hub started")


# ============================================================
# APPLICATION STATUS
# ============================================================

@app.command()
def status():
    """Display application status."""

    console.print(
        f"\n[bold green]{settings.app_name}[/bold green]"
    )

    console.print(
        "[green]Application initialized successfully.[/green]"
    )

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

        console.print(
            "\n[bold green]Database connection successful![/bold green]"
        )

        console.print(f"Database: {DATABASE_URL.database}")
        console.print(f"Driver: {DATABASE_URL.drivername}")

        logger.info("Database health check successful")

    except Exception as exc:
        console.print(
            "[bold red]Database connection failed![/bold red]"
        )

        console.print(str(exc))

        logger.exception("Database health check failed")

        raise typer.Exit(code=1)


# ============================================================
# CANDIDATE PROFILE COMMANDS
# ============================================================

@profile_app.command("create")
def create_profile():
    """Create the candidate profile."""

    console.print(
        "\n[bold cyan]Create Candidate Profile[/bold cyan]\n"
    )

    full_name = typer.prompt("Full name")

    email = typer.prompt(
        "Email address",
        default="",
    )

    location = typer.prompt(
        "Location",
        default="",
    )

    summary = typer.prompt(
        "Professional summary",
        default="",
    )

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

        console.print(
            "\n[bold green]Profile created successfully![/bold green]"
        )

        console.print(f"Candidate ID: {candidate_id}")

    except ValueError as exc:
        console.print(f"[bold red]{exc}[/bold red]")
        raise typer.Exit(code=1)

    except Exception:
        logger.exception("Candidate profile creation failed")

        console.print(
            "[bold red]Could not create candidate profile.[/bold red]"
        )

        raise typer.Exit(code=1)


@profile_app.command("show")
def show_profile():
    """Display the candidate profile."""

    with SessionLocal() as db:

        candidate = CandidateService.get_profile(db)

        if candidate is None:
            console.print(
                "[yellow]No candidate profile found.[/yellow]"
            )
            return

        console.print(
            "\n[bold cyan]Candidate Profile[/bold cyan]\n"
        )

        console.print(f"ID: {candidate.id}")
        console.print(f"Name: {candidate.full_name or 'Not provided'}")
        console.print(f"Email: {candidate.email or 'Not provided'}")
        console.print(f"Location: {candidate.location or 'Not provided'}")

        console.print(
            "Professional Summary: "
            f"{candidate.professional_summary or 'Not provided'}"
        )


# ============================================================
# CAREER TRACK COMMANDS
# ============================================================

@tracks_app.command("add")
def add_track():
    """Create a new career track."""

    console.print(
        "\n[bold cyan]Create Career Track[/bold cyan]\n"
    )

    name = typer.prompt("Career track name")

    description = typer.prompt(
        "Description",
        default="",
    )

    try:
        with SessionLocal() as db:

            candidate = CandidateService.get_profile(db)

            if candidate is None:
                console.print(
                    "[bold red]Create your candidate profile first.[/bold red]"
                )
                raise typer.Exit(code=1)

            track = CareerTrackService.create_track(
                db=db,
                candidate_id=candidate.id,
                name=name,
                description=description or None,
            )

            track_id = track.id
            track_name = track.name

        console.print(
            "\n[bold green]Career track created successfully![/bold green]"
        )

        console.print(f"ID: {track_id}")
        console.print(f"Name: {track_name}")

    except typer.Exit:
        raise

    except Exception:
        logger.exception("Career track creation failed")

        console.print(
            "[bold red]Could not create career track. "
            "Check the logs for details.[/bold red]"
        )

        raise typer.Exit(code=1)


@tracks_app.command("list")
def list_tracks(
    include_inactive: bool = typer.Option(
        False,
        "--all",
        help="Include inactive career tracks.",
    ),
):
    """List career tracks."""

    with SessionLocal() as db:

        tracks = CareerTrackService.list_tracks(
            db=db,
            include_inactive=include_inactive,
        )

        if not tracks:
            console.print(
                "[yellow]No career tracks found.[/yellow]"
            )
            return

        table = Table(title="Career Tracks")

        table.add_column("ID", justify="right")
        table.add_column("Name")
        table.add_column("Description")
        table.add_column("Job Roles", justify="center")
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
def show_track(
    track_id: int = typer.Argument(
        ...,
        help="Career track ID.",
    ),
):
    """Display career track details."""

    with SessionLocal() as db:

        track = CareerTrackService.get_track(
            db=db,
            track_id=track_id,
        )

        if track is None:
            console.print(
                "[bold red]Career track not found.[/bold red]"
            )
            raise typer.Exit(code=1)

        console.print(
            "\n[bold cyan]Career Track Details[/bold cyan]\n"
        )

        console.print(f"ID: {track.id}")
        console.print(f"Name: {track.name}")
        console.print(f"Description: {track.description or '-'}")

        console.print(
            f"Status: {'Active' if track.is_active else 'Inactive'}"
        )

        console.print("\n[bold]Associated Job Roles[/bold]")

        if not track.job_roles:
            console.print("No job roles added yet.")

        else:
            for role in track.job_roles:
                console.print(f"- {role.title}")


@tracks_app.command("edit")
def edit_track(
    track_id: int = typer.Argument(
        ...,
        help="Career track ID.",
    ),
):
    """Edit an existing career track."""

    with SessionLocal() as db:

        track = CareerTrackService.get_track(
            db=db,
            track_id=track_id,
        )

        if track is None:
            console.print(
                "[bold red]Career track not found.[/bold red]"
            )
            raise typer.Exit(code=1)

        if not track.is_active:
            console.print(
                "[yellow]Cannot edit an inactive career track.[/yellow]"
            )
            raise typer.Exit(code=1)

        console.print(
            f"\nEditing: [cyan]{track.name}[/cyan]\n"
        )

        name = typer.prompt(
            "New name",
            default=track.name,
        )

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

            console.print(
                f"\n[green]Updated successfully: {updated.name}[/green]"
            )

        except ValueError as exc:

            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(code=1)

        except Exception:

            logger.exception("Career track update failed")

            console.print(
                "[bold red]Could not update career track.[/bold red]"
            )

            raise typer.Exit(code=1)


@tracks_app.command("archive")
def archive_track(
    track_id: int = typer.Argument(
        ...,
        help="Career track ID.",
    ),
):
    """Archive a career track without deleting its records."""

    confirmed = typer.confirm(
        f"Are you sure you want to archive career track {track_id}?"
    )

    if not confirmed:
        console.print("[yellow]Archiving cancelled.[/yellow]")
        raise typer.Exit()

    try:

        with SessionLocal() as db:

            track = CareerTrackService.archive_track(
                db=db,
                track_id=track_id,
            )

            track_name = track.name

        console.print(
            f"\n[green]Career track '{track_name}' archived successfully.[/green]"
        )

    except ValueError as exc:

        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    except Exception:

        logger.exception("Career track archival failed")

        console.print(
            "[bold red]Could not archive career track.[/bold red]"
        )

        raise typer.Exit(code=1)


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    app()
