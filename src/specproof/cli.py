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


replay_app = typer.Typer(help="Record/replay cache tools.", no_args_is_help=True)
app.add_typer(replay_app, name="replay")


@app.command("llm-smoke")
def llm_smoke() -> None:
    """Live: one tiny structured call to the configured local model (free, via Ollama)."""
    import asyncio

    from specproof.llm.smoke import run_smoke

    answer, meta, found = asyncio.run(run_smoke())
    typer.echo(f"parsed: {answer.model_dump_json()}")
    typer.echo(f"quote verified verbatim: {found}")
    typer.echo(
        f"model={','.join(meta.models)} tokens in/out={meta.input_tokens}/{meta.output_tokens} "
        f"cost=${meta.cost_usd:.4f} duration={meta.duration_ms} ms"
    )
    for w in meta.warnings:
        typer.echo(f"note: {w}")


@replay_app.command("export")
def replay_export(
    run: str = typer.Option(..., "--run", help="run_id whose cache entries to export"),
    dest: str = typer.Option("fixtures/llm_replay", help="destination folder"),
) -> None:
    """Copy a run's cache entries into fixtures/llm_replay/ (committed, for the keyless demo)."""
    from pathlib import Path

    from specproof.config import get_settings
    from specproof.llm.audit import AuditLog
    from specproof.llm.cache import LLMCache

    s = get_settings()
    records = AuditLog(s.runs_dir, run).records()
    if not records:
        typer.echo(f"no audit log for run {run} under {s.runs_dir}", err=True)
        raise typer.Exit(code=1)
    copied = LLMCache(s.cache_dir).export([r.cache_key for r in records], Path(dest))
    typer.echo(f"exported {len(copied)} entries from {len(records)} calls to {dest}/")


if __name__ == "__main__":
    app()
