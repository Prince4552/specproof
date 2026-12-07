"""SpecProof command line. Milestones add commands here (see docs/BUILD_PLAN.md)."""

import typer

from specproof import __version__

app = typer.Typer(
    help="SpecProof: proof-carrying spec compliance agents for Kaya's Amber.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """SpecProof CLI."""


@app.command()
def version() -> None:
    """Print the SpecProof version and the contract schema version."""
    from specproof.contracts import SCHEMA_VERSION

    typer.echo(f"specproof {__version__} (schema {SCHEMA_VERSION})")


@app.command("export-schemas")
def export_schemas(out_dir: str = "schemas") -> None:
    """Write JSON Schemas for every contract and check LLM output shapes."""
    from specproof.contracts.schema_tools import main as schema_main

    raise typer.Exit(code=schema_main([out_dir]))


if __name__ == "__main__":
    app()
