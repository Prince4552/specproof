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


@app.command()
def check(
    reqs: str = typer.Option(..., "--reqs", help="RequirementSet JSON file or stored reqset id"),
    submittal: str = typer.Option(..., "--submittal", help="submittal PDF or DOCX"),
    project: str | None = typer.Option(None, "--project", help="project id, e.g. alpha"),
    package: str | None = typer.Option(None, "--package", help="package id, e.g. SWGR-480"),
    variant: str | None = typer.Option(None, "--variant", help="proposed model / rating"),
    lead_time_weeks: float | None = typer.Option(None, "--lead-time-weeks"),
    out: str | None = typer.Option(None, "--out", help="write the report JSON here"),
) -> None:
    """SubmittalCheck: one cited finding per requirement, stamp and schedule impact."""
    import asyncio
    from pathlib import Path

    from specproof.check.pipeline import check_submittal
    from specproof.check.project import load_project_context
    from specproof.contracts import RequirementSet
    from specproof.llm import LLMGateway
    from specproof.store import default_store

    path = Path(reqs)
    if path.exists():
        reqset = RequirementSet.model_validate_json(path.read_text(encoding="utf-8"))
    else:
        reqset = default_store().load("reqsets", reqs, RequirementSet)
    ctx = load_project_context(project, package) if project else None
    if ctx is not None and lead_time_weeks is not None:
        ctx = ctx.model_copy(update={"quoted_lead_time_weeks": lead_time_weeks})
    gateway = LLMGateway.from_settings()
    report = asyncio.run(
        check_submittal(
            reqset, Path(submittal), gateway=gateway, project=ctx, proposed_variant=variant
        )
    )
    text = report.model_dump_json(indent=2)
    if out:
        Path(out).write_text(text, encoding="utf-8")
        typer.echo(f"wrote {out}")
    else:
        typer.echo(text)
    typer.echo(f"\n# {report.report_id}\n\n{report.summary}\n")
    typer.echo("| req_id | verdict | conf | page | rationale |\n|---|---|---|---|---|")
    for f in report.findings:
        page = f.evidence_refs[0].page if f.evidence_refs else ""
        why = f.rationale.replace("|", "/")[:90]
        typer.echo(f"| {f.req_id} | {f.verdict.value} | {f.confidence:.2f} | {page} | {why} |")
    run = report.run
    typer.echo(
        f"\ncalls={run.llm_calls} replay_hits={run.replay_hits} tokens in/out="
        f"{run.input_tokens}/{run.output_tokens} cost=${run.cost_usd:.4f} "
        f"duration={run.duration_ms} ms"
    )
    for w in run.warnings:
        typer.echo(f"note: {w}")


if __name__ == "__main__":
    app()
