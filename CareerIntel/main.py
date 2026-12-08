
import sqlite3
from typing import Optional

import typer

from rich.console import Console
from rich.table import Table

from src.database import (
    initialize_database,
    get_database_stats
)

from src.profile_manager import (
    add_profile,
    get_all_profiles,
    delete_profile
)

from src.keyword_engine import (
    seed_keywords,
    get_keywords,
    get_keyword_categories,
    add_keyword,
    deactivate_keyword,
    get_keyword_stats
)

from src.query_builder import (
    generate_queries,
    get_query_statistics
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

app = typer.Typer(
    name="CareerIntel",
    help="CareerIntel - Personal LinkedIn Career Research System",
    no_args_is_help=True
)

console = Console()


# ============================================================
# SECTION 1: DATABASE MANAGEMENT
# ============================================================

@app.command()
def init():
    """Initialize the CareerIntel database."""

    try:
        initialize_database()

        console.print(
            "\n[bold green]CareerIntel database initialized successfully![/bold green]"
        )

    except Exception as error:
        console.print(f"\n[red]Database initialization failed: {error}[/red]")


@app.command()
def status():
    """Display CareerIntel database statistics."""

    try:
        stats = get_database_stats()

        table = Table(title="CareerIntel - System Status")

        table.add_column("Database Component", style="cyan")
        table.add_column("Records", justify="right", style="green")

        for component, count in stats.items():
            table.add_row(
                component.replace("_", " ").title(),
                str(count)
            )

        console.print(table)

    except Exception as error:
        console.print(f"\n[red]Unable to retrieve system status: {error}[/red]")


# ============================================================
# SECTION 2: LINKEDIN PROFILE MANAGEMENT
# ============================================================

@app.command()
def profile_add(
    url: str = typer.Argument(..., help="LinkedIn profile URL"),
    name: Optional[str] = typer.Option(
        None, "--name", help="Profile name"
    ),
    profile_type: str = typer.Option(
        "person", "--type", help="person or organization"
    )
):
    """Add a LinkedIn profile."""

    if profile_type not in ("person", "organization"):
        console.print(
            "\n[red]Profile type must be person or organization.[/red]"
        )
        raise typer.Exit(code=1)

    try:
        profile_id = add_profile(
            profile_url=url,
            profile_name=name,
            profile_type=profile_type
        )

        console.print(
            f"\n[green]Profile added successfully! ID: {profile_id}[/green]"
        )

    except sqlite3.IntegrityError:
        console.print(
            "\n[yellow]This LinkedIn profile already exists.[/yellow]"
        )

    except ValueError as error:
        console.print(f"\n[red]{error}[/red]")

    except Exception as error:
        console.print(f"\n[red]Unable to add profile: {error}[/red]")


@app.command()
def profiles():
    """Display all saved LinkedIn profiles."""

    try:
        records = get_all_profiles()

        if not records:
            console.print("\n[yellow]No profiles found.[/yellow]")
            return

        table = Table(title="CareerIntel - Saved Profiles")

        table.add_column("ID", style="cyan")
        table.add_column("Name", style="green")
        table.add_column("Type")
        table.add_column("LinkedIn URL")

        for record in records:
            table.add_row(
                str(record["id"]),
                record["profile_name"] or "Not specified",
                record["profile_type"],
                record["profile_url"]
            )

        console.print(table)

    except Exception as error:
        console.print(f"\n[red]Unable to retrieve profiles: {error}[/red]")


@app.command()
def profile_remove(
    profile_id: int = typer.Argument(...)
):
    """Remove a saved LinkedIn profile."""

    try:
        deleted = delete_profile(profile_id)

        if deleted:
            console.print("\n[green]Profile removed successfully.[/green]")
        else:
            console.print("\n[yellow]Profile ID not found.[/yellow]")

    except Exception as error:
        console.print(f"\n[red]Unable to remove profile: {error}[/red]")


# ============================================================
# SECTION 3: KEYWORD LIBRARY MANAGEMENT
# ============================================================

@app.command()
def keyword_seed():
    """Import the predefined career keyword library."""

    try:
        result = seed_keywords()

        console.print(
            "\n[bold green]Keyword library initialized![/bold green]"
        )

        console.print(f"Categories: {result['categories']}")
        console.print(f"New keywords: {result['added']}")
        console.print(f"Already existing: {result['skipped']}")

    except Exception as error:
        console.print(f"\n[red]Keyword initialization failed: {error}[/red]")


@app.command()
def keywords(
    category: Optional[str] = typer.Option(
        None, "--category", help="Filter by category"
    )
):
    """Display saved career keywords."""

    try:
        records = get_keywords(category=category)

        if not records:
            console.print("\n[yellow]No keywords found.[/yellow]")
            return

        table = Table(title="CareerIntel - Keyword Library")

        table.add_column("ID", style="cyan")
        table.add_column("Keyword", style="green")
        table.add_column("Category")
        table.add_column("Source")
        table.add_column("Status")

        for record in records:
            table.add_row(
                str(record["id"]),
                record["keyword"],
                record["category"],
                record["source"],
                record["status"]
            )

        console.print(table)

    except Exception as error:
        console.print(f"\n[red]Unable to retrieve keywords: {error}[/red]")


@app.command()
def keyword_categories():
    """Display keyword categories and their counts."""

    try:
        categories = get_keyword_categories()

        table = Table(title="CareerIntel - Research Categories")

        table.add_column("Category", style="cyan")
        table.add_column("Keywords", justify="right", style="green")

        for item in categories:
            table.add_row(
                item["category"],
                str(item["keyword_count"])
            )

        console.print(table)

    except Exception as error:
        console.print(f"\n[red]Unable to retrieve categories: {error}[/red]")


@app.command()
def keyword_add(
    keyword: str = typer.Argument(...),
    category: str = typer.Option(..., "--category")
):
    """Add a keyword manually."""

    try:
        added = add_keyword(
            keyword=keyword,
            category=category,
            source="manual"
        )

        if added:
            console.print("\n[green]Keyword added successfully.[/green]")
        else:
            console.print("\n[yellow]Keyword already exists.[/yellow]")

    except Exception as error:
        console.print(f"\n[red]Unable to add keyword: {error}[/red]")


@app.command()
def keyword_disable(
    keyword_id: int = typer.Argument(...)
):
    """Deactivate a keyword."""

    try:
        result = deactivate_keyword(keyword_id)

        if result:
            console.print("\n[green]Keyword deactivated.[/green]")
        else:
            console.print("\n[yellow]Keyword ID not found.[/yellow]")

    except Exception as error:
        console.print(f"\n[red]Unable to deactivate keyword: {error}[/red]")


@app.command()
def keyword_status():
    """Display keyword library statistics."""

    try:
        stats = get_keyword_stats()

        table = Table(title="CareerIntel - Keyword Statistics")

        table.add_column("Metric", style="cyan")
        table.add_column("Value", justify="right", style="green")

        table.add_row("Active Keywords", str(stats["active_keywords"]))
        table.add_row("AI Discovered", str(stats["ai_discovered"]))
        table.add_row("Categories", str(stats["categories"]))

        console.print(table)

    except Exception as error:
        console.print(f"\n[red]Unable to retrieve statistics: {error}[/red]")


# ============================================================
# SECTION 4: INTELLIGENT QUERY BUILDER
# ============================================================

@app.command()
def query_preview(
    profile_id: int = typer.Argument(
        ..., help="Saved LinkedIn profile ID"
    ),
    limit: int = typer.Option(
        50, "--limit", min=1, max=500,
        help="Maximum number of queries to generate"
    ),
    category: Optional[str] = typer.Option(
        None, "--category",
        help="Restrict queries to a particular keyword category"
    )
):
    """Generate and preview search queries for a profile."""

    try:
        saved_profiles = get_all_profiles()

        profile = next(
            (
                item for item in saved_profiles
                if item["id"] == profile_id
            ),
            None
        )

        if profile is None:
            console.print(
                "\n[red]Profile not found. Add the profile first.[/red]"
            )
            raise typer.Exit(code=1)

        generated = generate_queries(
            profile=profile,
            limit=limit,
            category=category
        )

        if not generated:
            console.print(
                "\n[yellow]No queries generated. Check your keyword library.[/yellow]"
            )
            return

        table = Table(
            title=f"CareerIntel - Search Queries for {profile['profile_name'] or profile['profile_url']}"
        )

        table.add_column("#", style="cyan", justify="right")
        table.add_column("Keyword", style="green")
        table.add_column("Category")
        table.add_column("Strategy")
        table.add_column("Priority", justify="right")

        for index, item in enumerate(generated, start=1):
            table.add_row(
                str(index),
                item["keyword"],
                item["category"],
                item["strategy"],
                str(item["priority"])
            )

        console.print(table)

        console.print(
            f"\n[bold green]Generated {len(generated)} search queries.[/bold green]"
        )

        stats = get_query_statistics(generated)

        console.print("\n[bold]Query distribution[/bold]")

        for category_name, count in stats["categories"].items():
            console.print(f"  {category_name}: {count}")

        console.print("\n[bold]Search strategies[/bold]")

        for strategy, count in stats["strategies"].items():
            console.print(f"  {strategy}: {count}")

        console.print("\n[bold]Sample search queries[/bold]")

        for item in generated[:5]:
            console.print(f"\n[cyan]{item['query']}[/cyan]")

    except typer.Exit:
        raise

    except Exception as error:
        console.print(f"\n[red]Query generation failed: {error}[/red]")


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    app()
