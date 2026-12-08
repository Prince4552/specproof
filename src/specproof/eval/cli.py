"""`specproof eval ...` commands."""

from __future__ import annotations

import asyncio
import json
from datetime import date as date_cls
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from specproof.contracts import RequirementSet

eval_app = typer.Typer(
    help="Evaluation: run systems over dataset splits and report.", no_args_is_help=True
)
console = Console()
REPORTS = Path("eval/reports")


@eval_app.command("run")
def run(
    set_name: str = typer.Option(..., "--set", help="smoke | dev | test | real | heldout"),
    system: str = typer.Option("specproof", help="specproof | baseline | ablate:<name>"),
    replay: bool = typer.Option(False, help="Replay recorded answers only (no model, no key)."),
    limit: int | None = typer.Option(None, help="Run only the first N cases."),
    case: str | None = typer.Option(None, help="Run one case."),
    fresh: bool = typer.Option(False, help="Ignore saved predictions."),
    date: str | None = typer.Option(None, help="Report folder date (default today)."),
    final: bool = typer.Option(False, help="Required for --set heldout."),
    force_rerun: str | None = typer.Option(None, help="Reason for a second held-out run."),
) -> None:
    """Run one system over one split; writes eval/reports/<date>/<set>/<system>/."""
    from specproof.eval.harness import run_eval
    from specproof.eval.heldout import check_heldout, log_heldout
    from specproof.eval.reports import run_results_md

    if set_name == "heldout":
        check_heldout(final, force_rerun)
    tau, calibrated = _tau()
    summary, out = asyncio.run(
        run_eval(
            set_name,
            system,
            replay=replay,
            limit=limit,
            case=case,
            fresh=fresh,
            date=date,
            tau=tau,
            tau_calibrated=calibrated,
            final=final,
            force_rerun=force_rerun,
        )
    )
    if set_name == "heldout":
        log_heldout(run_results_md(summary), force_rerun)
    m = summary.metrics
    console.print(
        f"{set_name}/{system}: {m.n_cases} cases, {m.n_items} items | "
        f"FCR {m.false_complies_rate.fmt()} | issue recall {m.issue_recall.fmt()} | "
        f"selective precision {m.selective_precision.fmt()} | auto {m.auto_coverage.fmt()}".replace(
            "–", "-"
        )
    )
    console.print(f"[green]wrote[/green] {out}")
    if summary.failed_cases:
        console.print(f"[red]{len(summary.failed_cases)} case(s) failed[/red]")
        for cid, err in sorted(summary.failed_cases.items()):
            console.print(f"  {cid}: {err[:160]}")
        raise typer.Exit(code=1)


def _tau() -> tuple[float | None, bool]:
    import yaml

    p = Path("config/calibration.yaml")
    if not p.exists():
        return None, False
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    tau = data.get("tau")
    return (float(tau) if tau is not None else None), bool(data.get("calibrated"))


@eval_app.command("calibrate")
def calibrate(
    set_name: str = typer.Option("dev", "--set", help="Only dev is allowed."),
    date: str | None = typer.Option(None, help="Report folder date (default today)."),
    system: str = typer.Option("specproof", help="Run whose predictions to use."),
) -> None:
    """Pick tau from saved dev predictions; write config/calibration.yaml and the curve."""
    from specproof.eval.calibrate import choose, plot_curve, sweep, write_calibration
    from specproof.eval.metrics import Item

    if set_name != "dev":
        raise typer.BadParameter("calibration uses the dev split only")
    if system != "specproof":
        raise typer.BadParameter("tau is calibrated only on the full specproof system's runs")
    d = REPORTS / (date or date_cls.today().isoformat()) / "dev" / system.replace(":", "-")
    lines = (d / "items.jsonl").read_text(encoding="utf-8").splitlines()
    items = [Item.model_validate_json(x) for x in lines if x.strip()]
    cal = choose(sweep(items), len(items))
    write_calibration(cal, Path("config/calibration.yaml"), set_name, date)
    plot_curve(cal, d.parent.parent / "charts" / "calibration_dev.png")
    (d / "calibration.json").write_text(cal.model_dump_json(indent=2), encoding="utf-8")
    p = cal.point
    console.print(
        f"tau = {cal.tau:.2f} ({'targets met' if cal.met_targets else 'targets NOT met'}): "
        f"selective precision {p.selective_precision.fmt()}, auto coverage "
        f"{p.auto_coverage.fmt()}, FCR {p.false_complies_rate.fmt()}"
    )


@eval_app.command("report")
def report(
    date: str | None = typer.Option(None, help="Report folder date (default today)."),
    readme: bool = typer.Option(True, help="Also refresh the README RESULTS and COST blocks."),
) -> None:
    """Write eval/reports/<date>/RESULTS.md (all runs that day) and refresh the README blocks."""
    from specproof.eval.reports import (
        headline_table,
        load_summaries,
        update_readme,
        write_dated_results,
    )
    from specproof.llm.hardware import hardware_summary

    d = REPORTS / (date or date_cls.today().isoformat())
    hw = hardware_summary()
    out = write_dated_results(d, hw)
    console.print(f"[green]wrote[/green] {out}")
    if readme:
        sums = load_summaries(d)
        sets = sorted({str(x.get("set")) for x in sums})
        synthetic = all(x in ("smoke", "dev", "test") for x in sets)
        origin = (
            "synthetic submittals with seeded faults (labels exact by construction)"
            if synthetic
            else "synthetic submittals and real manufacturer documents (hand-verified labels)"
        )
        res = (
            f"Measured {d.name} on {origin}; splits: {', '.join(sets)}. "
            f"Value [95% Wilson interval]. Full report: `{out.as_posix()}`.\n\n"
            + headline_table(sums)
        )
        if not synthetic:
            res += (
                "\n\nFindings on manufacturer documents apply only to the cited document revision."
            )
        costs: list[float] = []
        for x in sums:
            m = x.get("metrics")
            c = m.get("mean_cost_usd") if isinstance(m, dict) else None
            if isinstance(c, int | float):
                costs.append(float(c))
        cost_txt = f"${max(costs):.2f}" if costs else "not measured"
        cost = (
            f"All roles run on a local open-weight model via Ollama: measured model cost "
            f"per submittal {cost_txt} (max over runs); no document leaves the machine. "
            f"Hardware: {hw}. Latency per submittal is in the p50 / p95 column above."
        )
        update_readme(Path("README.md"), res, cost)
        console.print("[green]README blocks refreshed[/green]")


@eval_app.command("errors")
def errors(
    date: str | None = typer.Option(None, help="Report folder date (default today)."),
    system: str = typer.Option("specproof"),
) -> None:
    """ERRORS.md for the dev split: every wrong item with quotes and factors."""
    from specproof.eval.harness import load_predictions
    from specproof.eval.metrics import Item
    from specproof.eval.reports import errors_md
    from specproof.synth.labels import iter_cases, load_case

    d = REPORTS / (date or date_cls.today().isoformat())
    run_dir = d / "dev" / system.replace(":", "-")
    lines = (run_dir / "items.jsonl").read_text(encoding="utf-8").splitlines()
    items = [Item.model_validate_json(x) for x in lines if x.strip()]
    reports = load_predictions(run_dir / "predictions")
    case_rs: dict[str, str] = {}
    reqsets: dict[str, RequirementSet] = {}
    for cd in iter_cases(Path("eval/datasets/dev")):
        lab = load_case(cd)
        case_rs[lab.case_id] = lab.reqset_path
        if lab.reqset_path not in reqsets:
            reqsets[lab.reqset_path] = RequirementSet.model_validate_json(
                Path(lab.reqset_path).read_text(encoding="utf-8")
            )
    out = d / "ERRORS.md"
    out.write_text(errors_md(items, reports, reqsets, case_rs), encoding="utf-8", newline="\n")
    console.print(f"[green]wrote[/green] {out}")


@eval_app.command("reqs")
def reqs(
    pred: Annotated[Path, typer.Option(help="RequirementSet JSON from SpecReader.")],
    gold: Annotated[Path, typer.Option(help="Gold RequirementSet JSON.")],
) -> None:
    """SpecReader precision/recall against gold (quote overlap >= 0.8, same parameter)."""
    from specproof.eval.metrics import reqs_precision_recall

    p = RequirementSet.model_validate_json(pred.read_text(encoding="utf-8"))
    g = RequirementSet.model_validate_json(gold.read_text(encoding="utf-8"))
    s = reqs_precision_recall(p, g)
    console.print(f"precision {s.precision.fmt()}  recall {s.recall.fmt()}")
    console.print(json.dumps({"unmatched_gold": s.unmatched_gold[:50]}, indent=1))
