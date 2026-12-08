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


@app.command()
def ingest(
    file: str = typer.Argument(..., help="PDF or DOCX to ingest"),
    role: str = typer.Option("submittal", help="spec | submittal | catalog | proposal | other"),
    manufacturer: str | None = typer.Option(None, help="as printed, if known"),
    product_family: str | None = typer.Option(None),
    url: str | None = typer.Option(None),
    force: bool = typer.Option(False, help="re-parse even if already stored"),
) -> None:
    """Ingest a document: pages, words with boxes, paragraphs (specs), tables, security flags."""
    from pathlib import Path

    from specproof.contracts import DocRole
    from specproof.ingest.pipeline import ingest_bytes
    from specproof.store import default_store

    path = Path(file)
    res = ingest_bytes(
        default_store(),
        path.read_bytes(),
        path.name,
        DocRole(role),
        force=force,
        manufacturer=manufacturer,
        product_family=product_family,
        url=url,
    )
    typer.echo(res.info.model_dump_json(indent=2))
    typer.echo(
        f"pages={res.pages} paragraphs={res.paragraphs} tables={res.tables} "
        f"security_flags={res.flags} needs_ocr_pages={res.needs_ocr_pages}"
    )
    if res.spec:
        typer.echo(f"spec section={res.spec.section} title={res.spec.title}")


@app.command()
def evidence(
    doc: str = typer.Option(..., "--doc", help="doc_id"),
    page: int = typer.Option(..., "--page"),
    quote: str = typer.Option(..., "--quote"),
    out: str | None = typer.Option(None, "--out", help="write the PNG crop here"),
) -> None:
    """Locate a quote on a page and (optionally) save the highlighted crop."""
    import base64
    from pathlib import Path

    from specproof.ingest.evidence import get_evidence
    from specproof.store import default_store

    ev = get_evidence(default_store(), doc, page, quote=quote, render_image=out is not None)
    typer.echo(f"page={ev.source.page} score={ev.source.match_score} bbox={ev.source.bbox}")
    if out and ev.image_png_base64:
        Path(out).write_bytes(base64.b64decode(ev.image_png_base64))
        typer.echo(f"wrote {out}")


@app.command("serve-mcp")
def serve_mcp(
    http: bool = typer.Option(False, "--http", help="streamable HTTP on 127.0.0.1 (default stdio)"),
    port: int = typer.Option(8765, "--port"),
) -> None:
    """Run the SpecProof MCP server (stdio by default; bearer token from SPECPROOF_MCP_TOKEN)."""
    import logging
    import sys

    from specproof.mcp_server.server import serve

    # stdout carries the MCP protocol in stdio mode: logs go to stderr only.
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    serve(http=http, port=port)


if __name__ == "__main__":
    app()
