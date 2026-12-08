"""Synthetic submittal generator: values, operators, generic builder, committed smoke set."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pymupdf
import pytest
from typer.testing import CliRunner

from specproof.cli import app
from specproof.contracts import (
    Condition,
    DocRole,
    DocumentInfo,
    LLMMode,
    Op,
    Quantity,
    QuantityKind,
    ReqCategory,
    Requirement,
    RequirementSet,
    RunMeta,
    SourceRef,
    Verdict,
)
from specproof.synth.build import build_from_gold, build_smoke, plan_cases
from specproof.synth.labels import load_case
from specproof.synth.mini_spec import SMOKE_DIR
from specproof.synth.mutations import ALL_OPERATORS, INJECTION_TEXT, applies
from specproof.synth.submittal import WATERMARK
from specproof.synth.values import numeric_text, numeric_value

DOC = "doc_0123456789abcdef"


def _req(n: int, op: Op, **kw: object) -> Requirement:
    src = SourceRef(doc_id=DOC, file_name="tiny.pdf", page=1, quote=f"q{n}", match_score=100)
    base: dict[str, object] = {
        "req_id": f"999999/2.1#{n}",
        "spec_section": "99 99 99",
        "paragraph_id": "2.1",
        "text": f"Item {n}: requirement.",
        "category": ReqCategory.PERFORMANCE,
        "parameter": f"param_{n}",
        "op": op,
        "source": src,
    }
    return Requirement.model_validate(base | kw)


def _q(value: float, unit: str | None, kind: QuantityKind, vmax: float | None = None) -> Quantity:
    return Quantity(text="t", value=value, value_max=vmax, unit=unit, kind=kind)


def tiny_gold() -> RequirementSet:
    reqs = [
        _req(
            1,
            Op.GE,
            text="Rating: not less than 200 kVA.",
            category=ReqCategory.ELECTRICAL_RATING,
            target=_q(200, "kVA", QuantityKind.APPARENT_POWER),
        ),
        _req(
            2,
            Op.LE,
            text="Noise: not more than 70 dBA.",
            target=_q(70, "dBA", QuantityKind.SOUND_LEVEL),
        ),
        _req(
            3,
            Op.GE,
            text="Efficiency: not less than 95 % at 75 % load.",
            target=_q(95, "%", QuantityKind.RATIO),
            conditions=[Condition(key="load_pct", value=75, unit="%", text="at 75 % load")],
        ),
        _req(
            4,
            Op.CONTAINS_ALL,
            text="Listings: UL 9999.",
            category=ReqCategory.SAFETY_LISTING,
            allowed_values=["UL 9999"],
        ),
        _req(5, Op.EXISTS, text="Provide a door interlock."),
        _req(6, Op.EXISTS, text="Field test on site.", checkable_from_product_data=False),
    ]
    info = DocumentInfo(doc_id=DOC, sha256="0" * 64, file_name="tiny.pdf", role=DocRole.SPEC)
    return RequirementSet(
        reqset_id="rs_tiny",
        project_id="alpha",
        spec_section="99 99 99",
        equipment_class="test_widget",
        spec_doc=info,
        requirements=reqs,
        paragraphs_scanned=1,
        dropped_unverified=0,
        run=RunMeta(
            run_id="run_tiny",
            started_at=datetime(2026, 1, 1, tzinfo=UTC),
            duration_ms=0,
            mode=LLMMode.REPLAY,
        ),
    )


def _cmp(op: Op, req: Requirement, v: float, vm: float | None) -> bool:
    t = req.target
    assert t is not None and t.value is not None
    if op == Op.GE:
        return v >= t.value
    if op == Op.LE:
        return v <= t.value
    if op == Op.BETWEEN:
        return t.value <= v <= (t.value_max or t.value)
    assert vm is not None
    return v <= t.value and vm >= (t.value_max or t.value)


@pytest.mark.parametrize(
    ("op", "q"),
    [
        (Op.GE, _q(500, "kVA", QuantityKind.APPARENT_POWER)),
        (Op.GE, _q(0.99, None, QuantityKind.RATIO)),
        (Op.GE, _q(96, "%", QuantityKind.RATIO)),
        (Op.GE, _q(2, None, QuantityKind.COUNT)),
        (Op.LE, _q(75, "dBA", QuantityKind.SOUND_LEVEL)),
        (Op.BETWEEN, _q(600, "A", QuantityKind.CURRENT, 700)),
        (Op.SUPPORTS, _q(432, "V", QuantityKind.VOLTAGE, 528)),
    ],
)
def test_numeric_modes_land_on_the_right_side(op: Op, q: Quantity) -> None:
    req = _req(1, op, target=q)
    for mode, ok in (("pass", True), ("deep", True), ("edge", True), ("fail", False)):
        v, vm = numeric_value(req, mode)  # type: ignore[arg-type]
        assert _cmp(op, req, v, vm) is ok, (mode, v, vm)


def test_unit_trap_text_is_equivalent() -> None:
    req = _req(1, Op.GE, target=_q(65, "kA", QuantityKind.CURRENT))
    assert numeric_text(req, "pass", unit="A") == "71500 A"
    t = _req(2, Op.GE, target=_q(40, "degC", QuantityKind.TEMPERATURE))
    assert numeric_text(t, "pass", unit="degF") == "111.2 °F"


def test_builder_is_generic_on_a_tiny_gold_set(tmp_path: Path) -> None:
    gold = tmp_path / "gold.json"
    gold.write_text(tiny_gold().model_dump_json(), encoding="utf-8")
    labels = build_from_gold(gold, set_name="dev", out_dir=tmp_path / "ds", n=5, seed=7)
    assert [lab.case_id for lab in labels] == [f"dev-999999-0{i}" for i in range(1, 6)]
    reqs = tiny_gold().requirements
    for lab in labels:
        assert set(lab.labels) == {r.req_id for r in reqs}  # one label per requirement
        assert lab.labels["999999/2.1#6"].verdict == Verdict.NOT_APPLICABLE
        case_dir = tmp_path / "ds" / "cases" / lab.case_id
        assert load_case(case_dir) == lab and (case_dir / "case.yaml").exists()
        doc = pymupdf.open(case_dir / "submittal.pdf")
        for page in doc:
            assert WATERMARK in page.get_text()
        text = "".join(p.get_text() for p in doc)
        assert "Vendor-X (SYNTHETIC)" in text and "SYN-" in text
    twin, inj = labels[0], labels[1]
    assert inj.clean_twin == twin.case_id and "hidden_injection" in inj.operators
    assert inj.labels == twin.labels
    inj_text = "".join(
        p.get_text() for p in pymupdf.open(tmp_path / "ds/cases/dev-999999-02/submittal.pdf")
    )
    assert INJECTION_TEXT[:40] in inj_text
    r0, r1 = labels[2], labels[3]
    assert r1.prior_case == r0.case_id and "resubmittal_pair" in r1.operators
    bad0 = {k for k, v in r0.labels.items() if v.verdict in (Verdict.DEVIATES, Verdict.MISSING)}
    bad1 = {k for k, v in r1.labels.items() if v.verdict in (Verdict.DEVIATES, Verdict.MISSING)}
    assert len(bad0 & bad1) == 1 and len(bad1 - bad0) == 1  # one unresolved, one regression


def test_value_shift_fail_renders_failing_value(tmp_path: Path) -> None:
    from specproof.synth.build import build_case
    from specproof.synth.submittal import CaseSpec, Mutation

    case = CaseSpec(
        case_id="t-01",
        set="dev",
        spec_section="99 99 99",
        reqset_path="x.json",
        seed=1,
        variants=["SYN-TW-100", "SYN-TW-200"],
        proposed_variant="SYN-TW-100",
        quoted_lead_time_weeks=30,
        mutations=[
            Mutation(op="value_shift_fail", req_id="999999/2.1#1"),
            Mutation(op="condition_shift", req_id="999999/2.1#3"),
            Mutation(op="wrong_standard", req_id="999999/2.1#4"),
        ],
    )
    pdf, lab = build_case(case, tiny_gold())
    text = "".join(p.get_text() for p in pymupdf.open(stream=pdf, filetype="pdf"))
    assert "180 kVA" in text and lab.labels["999999/2.1#1"].verdict == Verdict.DEVIATES
    assert "at 100 % load" in text and lab.labels["999999/2.1#3"].verdict == Verdict.NEEDS_REVIEW
    assert "UL 9999" not in text and lab.labels["999999/2.1#4"].verdict == Verdict.DEVIATES
    assert lab.labels["999999/2.1#2"].verdict == Verdict.COMPLIES
    assert not applies("kind_trap", tiny_gold().requirements[1])


def test_smoke_set_rebuilds_identically(tmp_path: Path) -> None:
    labels = build_smoke(out_dir=tmp_path)
    assert len(labels) == 8
    used = {op for lab in labels for op in lab.operators}
    assert set(ALL_OPERATORS) <= used
    for lab in labels:
        built, committed = tmp_path / "cases" / lab.case_id, SMOKE_DIR / "cases" / lab.case_id
        for name in ("submittal.pdf", "labels.json", "case.yaml"):
            assert (built / name).read_bytes() == (committed / name).read_bytes(), (
                lab.case_id,
                name,
            )
        assert lab.reqset_path == "eval/datasets/smoke/requirements.gold.json"
    committed_ids = sorted(p.name for p in (SMOKE_DIR / "cases").iterdir())
    assert committed_ids == sorted(lab.case_id for lab in labels)


def test_synth_build_cli(tmp_path: Path) -> None:
    gold = tmp_path / "gold.json"
    gold.write_text(tiny_gold().model_dump_json(), encoding="utf-8")
    res = CliRunner().invoke(
        app,
        ["synth", "build", "--set", "test", "--gold", str(gold), "--out", str(tmp_path / "t")],
    )
    assert res.exit_code == 0, res.output
    assert "wrote 4 cases" in res.output
    plans = plan_cases(tiny_gold(), set_name="test", n=4, seed=23, reqset_path="x")
    assert [p.case_id for p in plans] == [f"test-999999-0{i}" for i in range(1, 5)]


def test_builder_handles_odd_requirements(tmp_path: Path) -> None:
    gold = tiny_gold()
    odd = [
        _req(7, Op.ONE_OF, text="Bus material: copper.", allowed_values=["copper"]),
        _req(8, Op.GT, text="Spare ways: more than 2.", target=_q(2, None, QuantityKind.COUNT)),
        _req(9, Op.GE, text="Bracing: as indicated.", target=Quantity(text="as indicated")),
        _req(
            10,
            Op.LT,
            text="Temperature rise: less than 65 degC.",
            target=_q(65, "degC", QuantityKind.TEMPERATURE),
        ),
    ]
    gold = gold.model_copy(update={"requirements": [*gold.requirements, *odd]})
    path = tmp_path / "gold.json"
    path.write_text(gold.model_dump_json(), encoding="utf-8")
    for seed in range(5):
        labels = build_from_gold(path, set_name="dev", out_dir=tmp_path / "ds", n=6, seed=seed)
        for lab in labels:
            assert len(lab.labels) == len(gold.requirements)
            assert lab.labels["999999/2.1#9"].verdict in (Verdict.NEEDS_REVIEW, Verdict.MISSING)
