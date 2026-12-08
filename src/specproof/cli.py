"""SpecProof command line. Milestones add commands here (see docs/BUILD_PLAN.md)."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from typing import TYPE_CHECKING, Annotated

import typer

from specproof import __version__

# Windows consoles default to cp1252; reports contain characters like "≥" and "°".
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure") and (_stream.encoding or "").lower() not in (
        "utf-8",
        "utf8",
    ):
        _stream.reconfigure(encoding="utf-8", errors="replace")

if TYPE_CHECKING:
    from specproof.data_sources import ManifestEntry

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

from specproof.eval.cli import eval_app  # noqa: E402

app.add_typer(eval_app, name="eval")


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
def demo(
    replay: bool = typer.Option(False, "--replay", help="no model calls: recorded answers only"),
    out: str = typer.Option("var/demo", "--out", help="folder for report.html and friends"),
) -> None:
    """The Project Alpha story on the smoke set: extract, check R0, draft review, back-check R1."""
    import asyncio
    import time
    from pathlib import Path

    from rich.console import Console
    from rich.table import Table

    from specproof.demo import run_demo
    from specproof.errors import SpecProofError

    console = Console()
    t0 = time.perf_counter()
    try:
        res = asyncio.run(run_demo(Path(out), replay=replay))
    except SpecProofError as exc:
        console.print(f"[bold red]demo failed[/] {exc.code}: {exc.message}")
        if exc.code == "E_REPLAY_MISS":
            console.print("A recorded model answer is missing; record it or run without --replay.")
        raise typer.Exit(code=1) from exc
    table = Table(title="SpecProof demo: Project Alpha (smoke set)")
    for col in ("Step", "Time", "LLM calls", "Cost", "Result"):
        table.add_column(col)
    for s in res.steps:
        calls = "stub" if s.stub else (str(s.run.llm_calls) if s.run else "-")
        cost = "stub" if s.stub else (f"${s.run.cost_usd:.2f}" if s.run else "-")
        table.add_row(s.name, f"{s.seconds:.1f} s", calls, cost, s.detail)
    console.print(table)
    for note in res.notes:
        console.print(f"[yellow]note[/] {note}")
    console.print(
        f"total {time.perf_counter() - t0:.1f} s, {res.llm_calls} LLM calls,"
        f" cost ${res.cost_usd:.2f} (local model), mode {'replay' if replay else 'configured'}"
    )
    for f in res.files:
        console.print(f"wrote {f}")
    console.print("Every result is a recommendation; a person reviews and applies the stamp.")


@app.command("mcp-smoke")
def mcp_smoke(
    full: bool | None = typer.Option(
        None, "--full/--quick", help="also run the model-backed tools on the smoke set (replay)"
    ),
) -> None:
    """Spawn the MCP server over stdio, list tools, check outputSchemas, call tools (no model)."""
    import asyncio

    from specproof.mcp_server.smoke import run_smoke

    res = asyncio.run(run_smoke(full=full))
    for name, passed, detail in res.checks:
        typer.echo(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    typer.echo("mcp smoke: OK" if res.ok else "mcp smoke: FAILED")
    if not res.ok:
        raise typer.Exit(code=1)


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


def _print_manifest(entries: Mapping[str, ManifestEntry], only: list[str] | None = None) -> None:
    """Print an OK/FAILED table of manifest entries."""
    typer.echo(f"{'STATUS':<14} {'ID':<36} {'BYTES':>10}  DETAIL")
    counts: dict[str, int] = {}
    for key in sorted(entries):
        e = entries[key]
        if only and e.id not in only:
            continue
        counts[e.status] = counts.get(e.status, 0) + 1
        size = str(e.bytes) if e.bytes is not None else "-"
        typer.echo(f"{e.status:<14} {e.id:<36} {size:>10}  {e.detail[:80]}")
    typer.echo(" ".join(f"{k}={v}" for k, v in sorted(counts.items())))


@app.command("fetch-data")
def fetch_data(
    only: list[str] | None = typer.Option(None, "--only", help="source id(s) to fetch"),  # noqa: B008
) -> None:
    """Download public documents from data/sources.yaml into $SPECPROOF_DATA_DIR/raw/."""
    from specproof import data_sources
    from specproof.config import get_settings

    entries = data_sources.fetch_all(get_settings(), only=only or None)
    _print_manifest(entries, only or None)


@app.command("register-manual")
def register_manual() -> None:
    """Hash documents a person saved into raw/manual/ and update the manifest."""
    from specproof import data_sources
    from specproof.config import get_settings

    _print_manifest(data_sources.register_manual(get_settings()))


synth_app = typer.Typer(help="Synthetic submittal generator.", no_args_is_help=True)
app.add_typer(synth_app, name="synth")


@synth_app.command("build")
def synth_build(
    set_name: str = typer.Option(..., "--set", help="smoke | dev | test"),
    gold: list[str] | None = typer.Option(  # noqa: B008
        None, "--gold", help="gold requirements.gold.json (default: eval/gold/*/)"
    ),
    per_spec: int | None = typer.Option(None, "--per-spec", help="cases per gold set"),
    seed: int | None = typer.Option(None, "--seed"),
    out: str | None = typer.Option(
        None, "--out", help="dataset folder (default eval/datasets/<set>)"
    ),
) -> None:
    """Build synthetic cases: case.yaml, submittal.pdf and labels.json per case."""
    from pathlib import Path

    from specproof.synth.build import DATASETS, DEFAULTS, build_from_gold, build_smoke, gold_files

    if set_name not in DEFAULTS:
        typer.echo(f"unknown set {set_name!r}; use smoke, dev or test", err=True)
        raise typer.Exit(code=2)
    n_default, seed_default = DEFAULTS[set_name]
    n, s = per_spec or n_default, seed if seed is not None else seed_default
    out_dir = Path(out) if out else DATASETS / set_name
    if set_name == "smoke" and not gold:
        labels = build_smoke(out_dir=out_dir, n=n, seed=s)
    else:
        paths = [Path(g) for g in gold] if gold else gold_files()
        if not paths:
            typer.echo("no gold sets found under eval/gold/*/requirements.gold.json", err=True)
            raise typer.Exit(code=1)
        labels = []
        for i, p in enumerate(paths):
            labels += build_from_gold(p, set_name=set_name, out_dir=out_dir, n=n, seed=s + i)
    for lab in labels:
        typer.echo(f"{lab.case_id:<22} {','.join(lab.operators)}")
    typer.echo(f"wrote {len(labels)} cases to {out_dir / 'cases'}")


if __name__ == "__main__":
    app()
