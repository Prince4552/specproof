"""`specproof demo`: the Project Alpha story on the smoke set, end to end.

extract requirements (SpecReader, shown alongside) -> check the R0 submittal against the gold
smoke requirement set (reproducible) -> draft the review -> (find_equivalents: cut, noted)
-> back-check the R1 resubmittal -> write report.html, report.md, transmittal.md,
backcheck.md and requirements.md.

With `replay=True` no model is called: every LLM answer must come from the record/replay
cache, and a miss fails loudly with E_REPLAY_MISS. Pipelines that have not merged yet fall
back to the synthetic contract examples, and the demo says so.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from specproof.config import REPO_ROOT, get_settings, reset_settings
from specproof.contracts import (
    BackCheckReport,
    ComplianceReport,
    Requirement,
    RequirementSet,
    ReviewDraft,
    RunMeta,
    Stamp,
)
from specproof.contracts import examples as ex
from specproof.contracts.mcp_io import DocumentRef, DraftReviewInput, ExtractRequirementsInput
from specproof.mcp_server.engine import Engine
from specproof.report.html import render_html
from specproof.report.markdown import (
    render_backcheck_markdown,
    render_markdown,
    render_requirements_markdown,
)
from specproof.store import Store, atomic_write_text
from specproof.synth.labels import iter_cases, load_case

log = logging.getLogger(__name__)
SMOKE_DIR = REPO_ROOT / "eval" / "datasets" / "smoke"


@dataclass
class Step:
    name: str
    seconds: float
    detail: str
    run: RunMeta | None = None

    @property
    def stub(self) -> bool:
        return bool(self.run and any(w.startswith("stub:") for w in self.run.warnings))

    @property
    def real_run(self) -> RunMeta | None:
        """The run metadata when it describes real work (stub examples carry made-up meters)."""
        return None if self.stub else self.run


@dataclass
class DemoResult:
    out_dir: Path
    steps: list[Step] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    report: ComplianceReport | None = None
    draft: ReviewDraft | None = None
    backcheck: BackCheckReport | None = None

    @property
    def cost_usd(self) -> float:
        return sum(s.real_run.cost_usd for s in self.steps if s.real_run)

    @property
    def llm_calls(self) -> int:
        return sum(s.real_run.llm_calls for s in self.steps if s.real_run)

    @property
    def stubbed(self) -> bool:
        return any(w.startswith("stub:") for s in self.steps if s.run for w in s.run.warnings)


def _pick_cases(smoke_dir: Path) -> tuple[Path | None, Path | None]:
    """R0 case (preferring one that has an R1) and its R1, from the smoke set labels."""
    cases = [(p, load_case(p)) for p in iter_cases(smoke_dir)]
    r1_by_prior: dict[str, Path] = {lab.prior_case: p for p, lab in cases if lab.prior_case}
    r0s = [(p, lab) for p, lab in cases if not lab.prior_case]
    for p, lab in r0s:
        if lab.case_id in r1_by_prior:
            return p, r1_by_prior[lab.case_id]
    return (r0s[0][0], None) if r0s else (None, None)


def _stub_note(run: RunMeta) -> str:
    stubs = [w for w in run.warnings if w.startswith("stub:")]
    return f" [{stubs[0]}]" if stubs else ""


async def run_demo(
    out_dir: Path,
    *,
    replay: bool = False,
    store: Store | None = None,
    smoke_dir: Path = SMOKE_DIR,
) -> DemoResult:
    """Run the demo story and write the artifacts into `out_dir`."""
    if replay:
        os.environ["SPECPROOF_LLM_MODE"] = "replay"
        reset_settings()
    settings = get_settings()
    store = store or Store(settings.store_dir)
    engine = Engine(store, settings)
    res = DemoResult(out_dir=out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    spec_pdf = smoke_dir / "mini_spec.pdf"
    gold_path = smoke_dir / "requirements.gold.json"
    if not spec_pdf.exists():
        res.notes.append(
            f"Smoke set not found at {smoke_dir}: using the synthetic contract examples."
        )
    else:
        res.notes.append(
            "No real manufacturer documents in this demo: it runs on the synthetic smoke set."
        )

    # 1. SpecReader (shown alongside; the check below uses the gold set for reproducibility)
    t = time.perf_counter()
    if spec_pdf.exists():
        extracted = await engine.extract_requirements(
            ExtractRequirementsInput(spec=DocumentRef(path=str(spec_pdf)))
        )
    else:
        extracted = _no_smoke(ex.example_requirement_set())
        store.save("reqsets", extracted.reqset_id, extracted)
    res.steps.append(
        Step(
            "SpecReader: extract requirements",
            time.perf_counter() - t,
            f"{len(extracted.requirements)} requirements, {extracted.dropped_unverified} dropped"
            f" unverified{_stub_note(extracted.run)}",
            extracted.run,
        )
    )
    res.files.append(
        _write(
            out_dir / "requirements.md",
            render_requirements_markdown(extracted, "SpecReader output"),
        )
    )

    gold = extracted
    if gold_path.exists():
        gold = RequirementSet.model_validate_json(gold_path.read_text(encoding="utf-8"))
        store.save("reqsets", gold.reqset_id, gold)
        res.notes.append(
            f"Check uses the gold smoke requirement set ({len(gold.requirements)} requirements)"
            f" so results are reproducible; SpecReader found {len(extracted.requirements)}"
            f" ({_overlap(gold.requirements, extracted.requirements)} with the same req_id)."
        )

    # 2. Check R0
    r0_dir, r1_dir = _pick_cases(smoke_dir)
    r0_lab = load_case(r0_dir) if r0_dir else None
    t = time.perf_counter()
    if r0_dir is None or r0_lab is None:
        report = _no_smoke(ex.example_compliance_report())
        store.save("reports", report.report_id, report)
    else:
        report = await engine.run_check(
            gold, r0_dir / r0_lab.submittal, r0_lab.project_context, r0_lab.proposed_variant
        )
        if gold is not extracted:
            report = _disclose_gold(report)
            store.save("reports", report.report_id, report)
    res.report = report
    at_risk = bool(report.schedule_impact and report.schedule_impact.at_risk)
    res.steps.append(
        Step(
            f"SubmittalCheck: {r0_lab.case_id if r0_lab else 'example'} (R0)",
            time.perf_counter() - t,
            f"stamp {report.stamp_recommendation.value}"
            f"{' provisional' if report.stamp_provisional else ''},"
            f" {report.coverage.by_verdict}, at risk {at_risk}{_stub_note(report.run)}",
            report.run,
        )
    )
    res.files.append(_write(out_dir / "report.html", render_html(report, store)))
    res.files.append(_write(out_dir / "report.md", render_markdown(report)))

    # 3. Review draft
    t = time.perf_counter()
    draft = engine.draft_review(DraftReviewInput(report_id=report.report_id))
    res.draft = draft
    res.steps.append(
        Step("ReviewDraft", time.perf_counter() - t, f"comments: {len(draft.comments)}")
    )
    res.files.append(_write(out_dir / "transmittal.md", draft.transmittal_markdown))

    # 4. Or-equal search is cut from this build
    if report.stamp_recommendation in (Stamp.C, Stamp.D) or at_risk:
        res.notes.append(
            "Stamp C/D or schedule at risk: Amber would call find_equivalents next; that tool"
            " is not available in this build (cut), so the demo skips it."
        )

    # 5. Back-check R1
    if r1_dir is not None:
        r1_lab = load_case(r1_dir)
        t = time.perf_counter()
        current = await engine.run_check(
            gold, r1_dir / r1_lab.submittal, r1_lab.project_context, r1_lab.proposed_variant
        )
        bc = engine.backcheck_reports(report, current)
        res.backcheck = bc
        res.steps.append(
            Step(
                f"BackCheck: {r1_lab.case_id} (R1) vs R0",
                time.perf_counter() - t,
                f"stamp {bc.stamp_recommendation.value}, {bc.counts}{_stub_note(bc.run)}",
                current.run,  # the R1 check made the model calls
            )
        )
        res.files.append(_write(out_dir / "backcheck.md", render_backcheck_markdown(bc)))
    elif r0_dir is None:
        bc = _no_smoke(ex.example_backcheck_report())
        res.backcheck = bc
        res.steps.append(Step("BackCheck (example)", 0.0, _stub_note(bc.run).strip(), bc.run))
        res.files.append(_write(out_dir / "backcheck.md", render_backcheck_markdown(bc)))
    else:
        res.notes.append("No R1 case in the smoke set: back-check skipped.")
    if res.stubbed:
        res.notes.append(
            "Some pipelines are not merged in this build: those steps show the synthetic"
            " contract examples (marked 'stub:' in the run warnings), not real results."
        )
    return res


T = TypeVar("T", RequirementSet, ComplianceReport, BackCheckReport)


GOLD_NOTE = (
    "requirement set: the curated smoke gold set (eval/datasets/smoke), used so the demo is "
    "reproducible; not this run's SpecReader output"
)


def _disclose_gold(report: ComplianceReport) -> ComplianceReport:
    """Say on the report itself that the requirements came from the curated gold set."""
    run = report.run.model_copy(update={"warnings": [*report.run.warnings, GOLD_NOTE]})
    return report.model_copy(update={"run": run})


def _no_smoke(obj: T) -> T:
    """A synthetic contract example, marked as a stub because the smoke set is missing."""
    note = "stub: smoke set not found; synthetic contract example shown"
    run = obj.run.model_copy(update={"warnings": [*obj.run.warnings, note]})
    return obj.model_copy(update={"run": run})


def _overlap(a: list[Requirement], b: list[Requirement]) -> int:
    return len({r.req_id for r in a} & {r.req_id for r in b})


def _write(path: Path, text: str) -> Path:
    atomic_write_text(path, text)
    return path
