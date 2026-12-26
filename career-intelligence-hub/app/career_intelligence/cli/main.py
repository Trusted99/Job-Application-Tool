
import typer
from rich.console import Console

app = typer.Typer(
    name="career",
    help="Career Intelligence Hub - Personal Career Intelligence Platform",
    no_args_is_help=True,
)

console = Console()


@app.callback()
def main():
    """Career Intelligence Hub CLI."""
    pass


@app.command()
def status():
    """Display application status."""

    console.print(
        "[bold green]Career Intelligence Hub[/bold green]"
    )
    console.print("Application initialized successfully.")
    console.print("Environment: Development")


if __name__ == "__main__":
    app()
