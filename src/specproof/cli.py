"""SpecProof command line. Milestones add commands here (see docs/BUILD_PLAN.md)."""

from typing import Annotated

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


@app.command("extract-reqs")
def extract_reqs(
    spec: str = typer.Argument(..., help="spec section PDF or DOCX"),
    project: str = typer.Option("alpha", "--project"),
    section: str | None = typer.Option(None, "--section", help='e.g. "26 23 00"'),
    out: str | None = typer.Option(None, "--out", help="write the RequirementSet JSON here"),
    no_overrides: bool = typer.Option(False, "--no-overrides", help="ignore project overrides"),
) -> None:
    """SpecReader: turn a spec section into verified, atomic requirements (JSON + Markdown)."""
    import asyncio
    from pathlib import Path

    from specproof.llm.gateway import LLMGateway
    from specproof.spec_reader.pipeline import extract_requirements
    from specproof.spec_reader.review import to_markdown

    gw = LLMGateway.from_settings()
    rs = asyncio.run(
        extract_requirements(
            Path(spec),
            gateway=gw,
            project_id=project,
            section=section,
            apply_overrides=not no_overrides,
        )
    )
    md = to_markdown(rs)
    if out:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rs.model_dump_json(indent=2), encoding="utf-8")
        out_path.with_suffix(".md").write_text(md, encoding="utf-8")
        typer.echo(f"wrote {out_path} and {out_path.with_suffix('.md')}")
    else:
        typer.echo(rs.model_dump_json(indent=2))
    typer.echo(md)


@app.command("review-reqs")
def review_reqs(
    reqset: str = typer.Argument(..., help="RequirementSet JSON file or a stored reqset_id"),
    out: str = typer.Option(..., "--out", help="eval/gold/<section>/requirements.gold.json"),
    reject: Annotated[
        list[str] | None, typer.Option("--reject", help="req_id to drop (repeatable)")
    ] = None,
) -> None:
    """Curate a RequirementSet into a gold file (non-interactive; human spot check pending)."""
    from pathlib import Path

    from specproof.contracts import RequirementSet
    from specproof.spec_reader.review import curate, write_gold
    from specproof.store import default_store

    reject = list(reject or [])
    path = Path(reqset)
    if path.exists():
        rs = RequirementSet.model_validate_json(path.read_text(encoding="utf-8"))
    else:
        rs = default_store().load("reqsets", reqset, RequirementSet)
    try:
        curated = curate(rs, reject)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    written = write_gold(curated, Path(out), reject, reqset)
    typer.echo(
        f"wrote {written} ({len(curated.requirements)} kept, {len(reject)} rejected) "
        f"and {written.parent / 'CURATION.md'}"
    )


if __name__ == "__main__":
    app()
