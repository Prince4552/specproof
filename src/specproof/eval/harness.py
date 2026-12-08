"""`specproof eval run`: run one system over one dataset split and score it.

Layout written (docs/EVALUATION.md §8):
    eval/reports/<YYYY-MM-DD>/<set>/<system-slug>/
        predictions/<case_id>.json   full ComplianceReport per case
        metrics.json                 RunSummary (metrics + run facts)
        RESULTS.md                   human-readable table

Cases run one after another (a laptop with one local model). Resume: a case whose prediction
file exists is skipped unless `fresh=True`.
"""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date as date_cls
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from specproof.contracts import ComplianceReport, LLMMode, RequirementSet
from specproof.errors import InvalidInputError
from specproof.eval.metrics import Item, Metrics, compute_metrics, items_from_report
from specproof.llm.gateway import LLMGateway
from specproof.synth.labels import CaseLabels, iter_cases, load_case

log = logging.getLogger(__name__)

SETS = ("smoke", "dev", "test", "real", "heldout")
ABLATIONS: dict[str, dict[str, Any]] = {
    "no_quote_verification": {"no_quote_verification": True},
    "llm_decides_numbers": {"llm_decides_numbers": True},
    "no_abstention": {"no_abstention": True, "tau": 0.0},
}


@dataclass(frozen=True)
class CaseInput:
    """Everything a system needs to run one case."""

    case_id: str
    case_dir: Path
    labels: CaseLabels
    reqset: RequirementSet
    submittal_path: Path


Checker = Callable[[CaseInput, LLMGateway], Awaitable[ComplianceReport]]
GatewayFactory = Callable[[], LLMGateway]


class RunSummary(BaseModel):
    """Contents of a run's metrics.json."""

    set: str
    system: str
    date: str
    commit: str | None
    mode: str | None
    tau: float | None
    tau_calibrated: bool
    cases_total: int
    cases_run: int
    cases_resumed: int
    failed_cases: dict[str, str] = Field(default_factory=dict, description="case_id -> error")
    metrics: Metrics


def system_slug(system: str) -> str:
    """Folder-safe name ('ablate:no_abstention' -> 'ablate-no_abstention')."""
    return system.replace(":", "-")


def validate_system(system: str) -> None:
    if system in ("specproof", "baseline"):
        return
    if system.startswith("ablate:") and system.split(":", 1)[1] in ABLATIONS:
        return
    names = ", ".join(f"ablate:{a}" for a in ABLATIONS)
    raise InvalidInputError(f"unknown system {system!r}; use specproof, baseline or {names}")


def git_commit(short: bool = True) -> str | None:
    args = ["git", "rev-parse", "--short", "HEAD"] if short else ["git", "rev-parse", "HEAD"]
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.stdout.strip() or None
    if sha is None:
        return None
    try:  # uncommitted changes to code or config mean the commit alone does not reproduce it
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", "src", "config"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        dirty = ""
    return f"{sha}-dirty" if dirty else sha


def load_case_input(case_dir: Path, repo_root: Path, cache: dict[str, RequirementSet]) -> CaseInput:
    labels = load_case(case_dir)
    rel = labels.reqset_path
    if rel not in cache:
        path = Path(rel) if Path(rel).is_absolute() else repo_root / rel
        if not path.exists():
            raise InvalidInputError(f"case {labels.case_id}: reqset {rel} not found")
        cache[rel] = RequirementSet.model_validate_json(path.read_text(encoding="utf-8"))
    return CaseInput(
        case_id=labels.case_id,
        case_dir=case_dir,
        labels=labels,
        reqset=cache[rel],
        submittal_path=case_dir / labels.submittal,
    )


def make_checker(system: str) -> Checker:
    """The system under test. M5's pipeline is imported lazily, only when a case runs."""
    validate_system(system)
    if system == "baseline":
        from specproof.eval.baseline import run_baseline

        return run_baseline
    option_kwargs = ABLATIONS[system.split(":", 1)[1]] if system.startswith("ablate:") else None

    async def _check(case: CaseInput, gateway: LLMGateway) -> ComplianceReport:
        from specproof.check.options import CheckOptions
        from specproof.check.pipeline import check_submittal

        options = CheckOptions(**option_kwargs) if option_kwargs else None
        report: ComplianceReport = await check_submittal(
            case.reqset,
            case.submittal_path,
            gateway=gateway,
            project=case.labels.project_context,
            proposed_variant=case.labels.proposed_variant,
            options=options,
        )
        return report

    return _check


def default_gateway_factory(replay: bool) -> GatewayFactory:
    def _make() -> LLMGateway:
        return LLMGateway.from_settings(mode=LLMMode.REPLAY if replay else None)

    return _make


def run_dir(reports_dir: Path, date: str, set_name: str, system: str) -> Path:
    return reports_dir / date / set_name / system_slug(system)


def load_predictions(pred_dir: Path) -> dict[str, ComplianceReport]:
    out: dict[str, ComplianceReport] = {}
    if pred_dir.exists():
        for p in sorted(pred_dir.glob("*.json")):
            out[p.stem] = ComplianceReport.model_validate_json(p.read_text(encoding="utf-8"))
    return out


def score_cases(
    cases: list[CaseInput], reports: dict[str, ComplianceReport]
) -> tuple[list[Item], list[ComplianceReport]]:
    """Items for every case; a case without a report counts every requirement as unanswered."""
    items: list[Item] = []
    used: list[ComplianceReport] = []
    for c in cases:
        gold = {rid: lab.verdict.value for rid, lab in c.labels.labels.items()}
        rep = reports.get(c.case_id)
        if rep is None:
            items += [
                Item(case_id=c.case_id, req_id=r, gold=g, pred="needs_review", has_finding=False)
                for r, g in gold.items()
            ]
            continue
        used.append(rep)
        items += items_from_report(c.case_id, rep, gold)
    return items, used


async def run_eval(
    set_name: str,
    system: str = "specproof",
    *,
    datasets_dir: Path = Path("eval/datasets"),
    reports_dir: Path = Path("eval/reports"),
    repo_root: Path = Path("."),
    date: str | None = None,
    checker: Checker | None = None,
    gateway_factory: GatewayFactory | None = None,
    replay: bool = False,
    limit: int | None = None,
    case: str | None = None,
    fresh: bool = False,
    tau: float | None = None,
    tau_calibrated: bool = False,
    final: bool = False,
    force_rerun: str | None = None,
) -> tuple[RunSummary, Path]:
    """Run, save predictions, score, write metrics.json and RESULTS.md. Returns (summary, dir).

    The held-out split is guarded here, not only in the CLI: it needs `final=True` (and a
    reason to run twice), and it never reuses saved predictions.
    """
    if set_name not in SETS:
        raise InvalidInputError(f"unknown set {set_name!r}; use one of {', '.join(SETS)}")
    if set_name == "heldout":
        from specproof.eval.heldout import check_heldout

        check_heldout(final, force_rerun)
        fresh = True
    validate_system(system)
    date = date or date_cls.today().isoformat()
    case_dirs = iter_cases(datasets_dir / set_name)
    if not case_dirs:
        raise InvalidInputError(f"no cases under {datasets_dir / set_name / 'cases'}")
    reqsets: dict[str, RequirementSet] = {}
    cases = [load_case_input(d, repo_root, reqsets) for d in case_dirs]
    if case:
        cases = [c for c in cases if c.case_id == case]
        if not cases:
            raise InvalidInputError(f"case {case!r} not in set {set_name}")
    if limit is not None:
        cases = cases[:limit]
    out = run_dir(reports_dir, date, set_name, system)
    pred_dir = out / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    checker = checker or make_checker(system)
    gateway_factory = gateway_factory or default_gateway_factory(replay)
    failed: dict[str, str] = {}
    ran = resumed = 0
    mode: str | None = None
    for c in cases:
        path = pred_dir / f"{c.case_id}.json"
        if path.exists() and not fresh:
            resumed += 1
            continue
        log.info("eval %s/%s: case %s", set_name, system, c.case_id)
        gateway = gateway_factory()
        mode = gateway.mode.value
        try:
            report = await checker(c, gateway)
        except Exception as exc:  # one bad case must not stop the run; it is reported
            log.exception("case %s failed", c.case_id)
            failed[c.case_id] = f"{type(exc).__name__}: {exc}"[:500]
            path.unlink(missing_ok=True)
            continue
        path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
        ran += 1
    reports = load_predictions(pred_dir)
    items, used = score_cases(cases, reports)
    twins = {c.case_id: c.labels.clean_twin for c in cases if c.labels.clean_twin}
    metrics = compute_metrics(items, used, twins)
    summary = RunSummary(
        set=set_name,
        system=system,
        date=date,
        commit=git_commit(),
        # The mode the predictions were made in (resumed ones keep theirs), not this scoring pass.
        mode="+".join(sorted({r.run.mode.value for r in reports.values()})) or mode,
        tau=tau,
        tau_calibrated=tau_calibrated,
        cases_total=len(case_dirs),
        cases_run=ran,
        cases_resumed=resumed,
        failed_cases=failed,
        metrics=metrics,
    )
    (out / "metrics.json").write_text(
        summary.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    from specproof.eval.reports import run_results_md, write_items

    write_items(out / "items.jsonl", items)
    (out / "RESULTS.md").write_text(run_results_md(summary), encoding="utf-8", newline="\n")
    return summary, out
