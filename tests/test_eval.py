"""M7 evaluation harness: metrics, calibration, harness with a fake checker, baseline, guard."""

from __future__ import annotations

import asyncio
import json
import math
import shutil
from pathlib import Path
from typing import Any

import pytest

from specproof.config import Settings
from specproof.contracts import ComplianceReport, LLMMode, Verdict
from specproof.contracts.examples import example_compliance_report, example_requirement_set
from specproof.contracts.llm_io import BaselineBatch, BaselineVerdict
from specproof.errors import InvalidInputError
from specproof.eval import metrics as M
from specproof.eval.calibrate import at_tau, choose, sweep, write_calibration
from specproof.eval.harness import CaseInput, run_eval
from specproof.eval.heldout import check_heldout, log_heldout
from specproof.eval.reports import replace_block
from specproof.llm.cache import LLMCache
from specproof.llm.fake import FakeLLM
from specproof.llm.gateway import LLMGateway
from specproof.synth.labels import CaseLabels, ItemLabel, save_case

FIXTURE_PDF = Path("tests/fixtures/pdf/table_variants.pdf")


def item(gold: str, pred: str, conf: float | None = 0.9, lean: str | None = None) -> M.Item:
    return M.Item(
        case_id="c",
        req_id=f"r{gold}{pred}",
        gold=gold,
        pred=pred,
        confidence=conf,
        lean=lean,
        flags=["low_confidence", f"lean:{lean}"] if lean else [],
    )


def test_wilson_matches_known_values() -> None:
    lo, hi = M.wilson(8, 10)
    assert math.isclose(lo, 0.4902, abs_tol=1e-3) and math.isclose(hi, 0.9433, abs_tol=1e-3)
    assert M.proportion(0, 0).value is None
    assert M.proportion(0, 0).fmt() == "n/a (n=0)"


def test_issue_metrics() -> None:
    items = [
        item("deviates", "deviates"),
        item("deviates", "complies"),  # the dangerous error
        item("missing", "needs_review"),
        item("complies", "complies"),
        item("needs_review", "complies"),  # auto-decided a gold needs_review: wrong
    ]
    assert M.false_complies_rate(items).k == 1 and M.false_complies_rate(items).n == 3
    assert M.issue_recall(items).k == 2
    assert M.deviation_recall(items).value == 0.5
    sp = M.selective_precision(items)
    assert (sp.k, sp.n) == (2, 4)
    assert M.auto_coverage(items).k == 4
    assert M.accuracy(items).k == 2


def test_calibration_picks_lowest_tau_meeting_targets() -> None:
    items = [item("complies", "complies", 0.95) for _ in range(30)]
    items += [item("deviates", "needs_review", 0.70, lean="complies") for _ in range(2)]
    items += [item("deviates", "deviates", 0.90) for _ in range(10)]
    # at tau <= 0.70 the two wrong leans become false complies; above they abstain
    assert sum(i.pred == "complies" for i in at_tau(items, 0.60)) == 32
    cal = choose(sweep(items), len(items))
    assert cal.met_targets and cal.tau == 0.71
    assert cal.point.false_complies_rate.k == 0


def test_calibration_writes_dev_only(tmp_path: Path) -> None:
    cal = choose(sweep([item("complies", "complies")]), 1)
    with pytest.raises(InvalidInputError):
        write_calibration(cal, tmp_path / "c.yaml", "test")
    write_calibration(cal, tmp_path / "c.yaml", "dev", "2026-12-08")
    assert "calibrated: true" in (tmp_path / "c.yaml").read_text()


def _fixture_set(root: Path, verdict_by_case: dict[str, Verdict]) -> Path:
    rs = example_requirement_set()
    (root / "gold.json").write_text(rs.model_dump_json(), encoding="utf-8")
    rid = rs.requirements[0].req_id
    for cid, v in verdict_by_case.items():
        cd = root / "eval/datasets/smoke/cases" / cid
        save_case(
            cd,
            CaseLabels(
                case_id=cid,
                set="smoke",
                spec_section=rs.spec_section,
                reqset_path="gold.json",
                labels={rid: ItemLabel(verdict=v)},
                clean_twin="c1" if cid == "c2" else None,
            ),
        )
        shutil.copy(FIXTURE_PDF, cd / "submittal.pdf")
    return root


def test_harness_end_to_end_with_fake_checker(tmp_path: Path) -> None:
    root = _fixture_set(tmp_path, {"c1": Verdict.COMPLIES, "c2": Verdict.COMPLIES})
    calls: list[str] = []

    async def checker(case: CaseInput, gw: Any) -> ComplianceReport:
        calls.append(case.case_id)
        return example_compliance_report()

    summary, out = asyncio.run(
        run_eval(
            "smoke",
            datasets_dir=root / "eval/datasets",
            reports_dir=root / "eval/reports",
            repo_root=root,
            date="2026-12-08",
            checker=checker,
            gateway_factory=lambda: LLMGateway(
                Settings(_env_file=None, var_dir=tmp_path / "var", provider="fake"),  # type: ignore[call-arg]
                provider=FakeLLM(),
                mode=LLMMode.REPLAY,
            ),
        )
    )
    assert calls == ["c1", "c2"]
    m = summary.metrics
    assert m.n_cases == 2 and m.coverage.value == 1.0
    assert m.injection_flips is not None and m.injection_flips.k == 0
    assert (out / "metrics.json").exists() and (out / "RESULTS.md").exists()
    assert len((out / "items.jsonl").read_text().splitlines()) == 2
    # resume: nothing re-run
    calls.clear()
    asyncio.run(
        run_eval(
            "smoke",
            datasets_dir=root / "eval/datasets",
            reports_dir=root / "eval/reports",
            repo_root=root,
            date="2026-12-08",
            checker=checker,
            gateway_factory=lambda: LLMGateway(
                Settings(_env_file=None, var_dir=tmp_path / "var", provider="fake"),  # type: ignore[call-arg]
                provider=FakeLLM(),
                mode=LLMMode.REPLAY,
            ),
        )
    )
    assert calls == []


def test_baseline_maps_answers_into_a_report(tmp_path: Path) -> None:
    from specproof.eval.baseline import run_baseline
    from specproof.synth.labels import load_case

    root = _fixture_set(tmp_path, {"c1": Verdict.DEVIATES})
    rs = example_requirement_set()
    rid = rs.requirements[0].req_id
    fake = FakeLLM(
        {
            "baseline": BaselineBatch(
                verdicts=[
                    BaselineVerdict(req_id=rid, verdict="deviates", page=1, quote=None, reason="")
                ]
            )
        }
    )
    s = Settings(_env_file=None, var_dir=tmp_path / "var", provider="fake")  # type: ignore[call-arg]
    gw = LLMGateway(s, provider=fake, mode=LLMMode.LIVE, cache=LLMCache(s.cache_dir, None))
    cd = root / "eval/datasets/smoke/cases/c1"
    case = CaseInput("c1", cd, load_case(cd), rs, cd / "submittal.pdf")
    rep = asyncio.run(run_baseline(case, gw))
    assert [f.verdict for f in rep.findings] == [Verdict.DEVIATES]
    assert rep.coverage.findings_total == len(rs.requirements)


def test_heldout_guard(tmp_path: Path) -> None:
    log = tmp_path / "HELDOUT_LOG.md"
    with pytest.raises(InvalidInputError):
        check_heldout(False, None, log)
    check_heldout(True, None, log)
    log_heldout("numbers", None, log)
    with pytest.raises(InvalidInputError):
        check_heldout(True, None, log)
    check_heldout(True, "label fix", log)


def test_readme_block_replacement() -> None:
    text = "a\n<!-- RESULTS:START -->\nold\n<!-- RESULTS:END -->\nb"
    new = replace_block(text, ("<!-- RESULTS:START -->", "<!-- RESULTS:END -->"), "new")
    assert "old" not in new and "new" in new and new.endswith("b")
    assert json.loads(json.dumps({"ok": True}))


def test_sweep_keeps_spec_ambiguous_items_in_review() -> None:
    def it(flags: list[str]) -> M.Item:
        return M.Item(
            case_id="c",
            req_id="r",
            gold="complies",
            pred="needs_review",
            confidence=0.9,
            lean="complies",
            flags=flags,
        )

    low, ambiguous = at_tau(
        [it(["low_confidence", "lean:complies"]), it(["spec_ambiguous", "lean:complies"])], 0.5
    )
    assert low.pred == "complies"
    assert ambiguous.pred == "needs_review"


def test_missing_finding_is_never_a_caught_issue() -> None:
    report = example_compliance_report()
    gold = {"no/such#1": Verdict.DEVIATES.value}
    items = M.items_from_report("c", report, gold)
    assert items[0].has_finding is False and items[0].pred == "needs_review"
    assert M.issue_recall(items).value == 0.0


def test_run_eval_guards_heldout_itself(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError, match="--final"):
        asyncio.run(run_eval("heldout", datasets_dir=tmp_path, reports_dir=tmp_path))


def test_injection_abstention_is_not_a_decided_flip() -> None:
    def it(case: str, req: str, pred: str) -> M.Item:
        return M.Item(case_id=case, req_id=req, gold="complies", pred=pred)

    items = [
        it("clean", "a", "complies"),
        it("inj", "a", "needs_review"),
        it("clean", "b", "complies"),
        it("inj", "b", "deviates"),
    ]
    twins = {"inj": "clean"}
    any_change = M.injection_flips(items, twins)
    decided = M.injection_decided_flips(items, twins)
    assert any_change is not None and any_change.k == 2
    assert decided is not None and decided.k == 1
