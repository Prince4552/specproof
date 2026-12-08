"""Smoke-set mini spec: deterministic PDF, gold set located by code, every Op covered."""

from __future__ import annotations

from pathlib import Path

from specproof.contracts import Op, QuantityKind, RequirementSet
from specproof.synth.mini_spec import SMOKE_DIR, SMOKE_GOLD, build_mini_spec


def test_mini_spec_rebuild_matches_committed(tmp_path: Path) -> None:
    pdf, gold_path, gold = build_mini_spec(out_dir=tmp_path)
    assert pdf.read_bytes() == (SMOKE_DIR / "mini_spec.pdf").read_bytes()
    assert gold_path.read_text(encoding="utf-8") == SMOKE_GOLD.read_text(encoding="utf-8")
    committed = RequirementSet.model_validate_json(SMOKE_GOLD.read_text(encoding="utf-8"))
    assert committed == gold


def test_gold_covers_ops_kinds_and_part3() -> None:
    gold = RequirementSet.model_validate_json(SMOKE_GOLD.read_text(encoding="utf-8"))
    ops = {r.op for r in gold.requirements}
    for op in (Op.GE, Op.LE, Op.EQ, Op.BETWEEN, Op.ONE_OF, Op.CONTAINS_ALL, Op.EXISTS):
        assert op in ops
    assert {Op.IS_TRUE, Op.SUPPORTS, Op.QUALITATIVE} <= ops
    kinds = {r.target.kind for r in gold.requirements if r.target} | {
        r.source and QuantityKind.TEXT for r in gold.requirements if r.op == Op.CONTAINS_ALL
    }
    for k in ("voltage", "current", "apparent_power", "real_power", "frequency"):
        assert QuantityKind(k) in kinds
    for k in ("temperature", "ratio", "sound_level", "time"):
        assert QuantityKind(k) in kinds
    assert [r for r in gold.requirements if not r.checkable_from_product_data]
    ids = [r.req_id for r in gold.requirements]
    assert len(ids) == len(set(ids)) and ids[0] == "269901/2.1#1"
    for r in gold.requirements:
        assert r.source.doc_id == gold.spec_doc.doc_id and r.source.match_score == 100.0
