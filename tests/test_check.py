"""M5 tests: retrieval, identity/variant, verification, judge, missing logic and the
end-to-end SubmittalCheck on a SYNTHETIC reportlab submittal with FakeLLM (no network)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from check_case import (
    DRAFTS,
    R_BATT,
    R_DISP,
    R_EFF,
    R_FAT,
    R_FREQ,
    R_KVA,
    R_NOISE,
    R_SCCR,
    R_THD,
    R_VOLT,
    REQS,
    build_submittal,
    fake_responses,
    identity_answer,
    judge_answer,
    reqset,
)

from specproof.check.context import DocContext
from specproof.check.identity import resolve_variant
from specproof.check.judge import VerifiedVote, tally
from specproof.check.missing import scan_pages
from specproof.check.options import CheckOptions
from specproof.check.pipeline import check_submittal, load_context
from specproof.check.verify import Rejected, Verified, read_qualifier, verify_draft
from specproof.config import Settings
from specproof.contracts import ComplianceReport, LLMMode, ProjectContext, Qualifier, Verdict
from specproof.index.bm25 import PageRetriever, batch_requirements
from specproof.llm.cache import LLMCache
from specproof.llm.fake import FakeLLM
from specproof.llm.gateway import LLMGateway
from specproof.store import Store


def gateway(tmp_path: Path, fake: FakeLLM) -> LLMGateway:
    s = Settings(_env_file=None, var_dir=tmp_path / "var", provider="fake")  # type: ignore[call-arg]
    return LLMGateway(s, provider=fake, mode=LLMMode.LIVE, cache=LLMCache(s.cache_dir, None))


@pytest.fixture
def ctx(tmp_path: Path) -> DocContext:
    pdf = build_submittal(tmp_path / "submittal.pdf")
    return load_context(Store(tmp_path / "store"), pdf)


def run_check(tmp_path: Path, fake: FakeLLM, pdf: Path, **kw: Any) -> ComplianceReport:
    # Pin tau so these tests do not depend on the repo's calibrated value.
    kw.setdefault("options", CheckOptions(tau=0.80))
    return asyncio.run(check_submittal(reqset(), pdf, gateway=gateway(tmp_path, fake), **kw))


def by_req(report: ComplianceReport) -> dict[str, Any]:
    return {f.req_id: f for f in report.findings}


# -- retrieval --------------------------------------------------------------------------------


def test_bm25_ranks_pages_and_batches(ctx: DocContext) -> None:
    pages = list(ctx.pages.values())
    tables = [t for ts in ctx.tables.values() for t in ts]
    r = PageRetriever(pages, tables)
    assert r.top_pages(R_SCCR)[0] == 2
    assert r.top_pages(R_NOISE)[0] == 3
    hits = {q.req_id: r.top_pages(q) for q in REQS}
    batches = batch_requirements(hits, table_pages=ctx.table_pages(), max_per_batch=3)
    assert all(len(b.req_ids) <= 3 and len(b.pages) <= 4 for b in batches)
    covered = [rid for b in batches for rid in b.req_ids]
    assert sorted(covered) == sorted(rid for rid, p in hits.items() if p)
    assert any(2 in b.table_pages for b in batches)


# -- identity and variant ---------------------------------------------------------------------


def test_identity_output_shape_is_structured_output_safe() -> None:
    from specproof.check.identity import IdentityAndVariant
    from specproof.contracts.schema_tools import structured_output_issues

    assert structured_output_issues(IdentityAndVariant) == ([], [])


def test_variant_precedence(ctx: DocContext) -> None:
    draft = identity_answer().variant
    assert resolve_variant(ctx, draft, "SYN-400").method == "input"
    cover = resolve_variant(ctx, draft, None)
    assert cover.method == "cover_sheet" and cover.resolved_variant == "SYN-500"
    assert cover.source is not None and cover.source.page == 1
    unresolved = resolve_variant(ctx, identity_answer(proposed=None).variant, None)
    assert unresolved.method == "unresolved"
    assert set(unresolved.candidates_seen) == {"SYN-400", "SYN-500"}
    # a label the model saw but that is not printed in the document is dropped
    fake = draft.model_copy(update={"variant_labels_seen": ["SYN-999"], "proposed_variant": None})
    assert "SYN-999" not in resolve_variant(ctx, fake, None).candidates_seen


# -- verification -----------------------------------------------------------------------------


def test_verify_variant_column_and_numbers(ctx: DocContext) -> None:
    trap, honest = DRAFTS[R_SCCR.req_id]
    bad = verify_draft(trap, R_SCCR, ctx)
    assert isinstance(bad, Rejected) and "column" in bad.reason
    good = verify_draft(honest, R_SCCR, ctx)
    assert isinstance(good, Verified)
    assert good.attr.variant_label == "SYN-500" and good.attr.value.value == 50
    assert good.attr.source.quote == "Short-circuit rating (kA) 65 50"
    assert good.unit_source == "explicit" and good.attr.source.bbox is not None
    # a number printed only in the column heading ("SYN-500") is never accepted as the value
    from_heading = honest.model_copy(update={"value": 500.0})
    assert isinstance(verify_draft(from_heading, R_SCCR, ctx), Rejected)
    shifted = honest.model_copy(update={"value": 55.0})
    assert isinstance(verify_draft(shifted, R_SCCR, ctx), Rejected)
    invented = honest.model_copy(update={"quote": "Short-circuit rating 100 kA"})
    assert isinstance(verify_draft(invented, R_SCCR, ctx), Rejected)
    kept = verify_draft(invented, R_SCCR, ctx, no_quote_verification=True)
    assert isinstance(kept, Verified) and kept.attr.source.match_score == 0
    # a range end the page never prints (e.g. the spec limit copied in) is dropped, not trusted
    copied_limit = honest.model_copy(update={"value_max": 65.5})
    single = verify_draft(copied_limit, R_SCCR, ctx)
    assert isinstance(single, Verified) and single.attr.value.value_max is None


def test_verify_table_row_fallback(ctx: DocContext) -> None:
    _trap, honest = DRAFTS[R_SCCR.req_id]
    loose = honest.model_copy(update={"quote": "Short-circuit rating: 50 kA"})
    v = verify_draft(loose, R_SCCR, ctx, shown_pages=[2])
    assert isinstance(v, Verified) and v.attr.source.match_score == 92.0
    assert v.attr.source.quote == "Short-circuit rating (kA) 65 50"
    assert v.attr.variant_label == "SYN-500"
    trap = loose.model_copy(update={"value": 65.0})  # SYN-400's value claimed for SYN-500
    assert isinstance(verify_draft(trap, R_SCCR, ctx, shown_pages=[2]), Rejected)
    short = honest.model_copy(update={"quote": "50"})
    s = verify_draft(short, R_SCCR, ctx, shown_pages=[2])
    assert isinstance(s, Verified) and s.attr.variant_label == "SYN-500"


def test_verify_qualifier_and_conditions(ctx: DocContext) -> None:
    thd = verify_draft(DRAFTS[R_THD.req_id][0], R_THD, ctx)
    assert isinstance(thd, Verified) and thd.attr.value.qualifier == Qualifier.TYPICAL
    eff = verify_draft(DRAFTS[R_EFF.req_id][0], R_EFF, ctx)
    assert isinstance(eff, Verified) and eff.attr.conditions[0].value == 100
    fake_cond = DRAFTS[R_EFF.req_id][0].conditions[0].model_copy(update={"value": 50.0})
    d = DRAFTS[R_EFF.req_id][0].model_copy(update={"conditions": [fake_cond]})
    v = verify_draft(d, R_EFF, ctx)
    # the model's unprinted 50% condition is dropped; the printed load condition is read by code
    assert isinstance(v, Verified) and [c.value for c in v.attr.conditions] == [100]
    assert read_qualifier("Rated 500 kVA", Qualifier.TYPICAL) == Qualifier.UNSPECIFIED
    assert read_qualifier("Rated 500 kVA nominal", Qualifier.UNSPECIFIED) == Qualifier.NOMINAL
    assert read_qualifier("up to 1000 m", Qualifier.UNSPECIFIED) == Qualifier.UP_TO


# -- judge and missing ------------------------------------------------------------------------


def test_judge_tally() -> None:
    c, n = Verdict.COMPLIES, Verdict.NEEDS_REVIEW
    assert (
        tally(
            "r",
            [
                VerifiedVote("a", c, None, ""),
                VerifiedVote("b", c, None, ""),
                VerifiedVote("c", n, None, ""),
            ],
        ).verdict
        == c
    )
    split = tally(
        "r",
        [
            VerifiedVote("a", c, None, ""),
            VerifiedVote("b", Verdict.DEVIATES, None, ""),
            VerifiedVote("c", n, None, ""),
        ],
    )
    assert split.verdict == n and split.agreement == pytest.approx(1 / 3, abs=1e-3)


def test_match_req_id() -> None:
    from specproof.check.context import match_req_id

    wanted = ["262300/2.1.1#1", "262300/2.1.1#2", "262300/2.2.1#1"]
    assert match_req_id("262300/2.1.1#2", wanted) == "262300/2.1.1#2"
    assert match_req_id(" 262300/2.2.1#1 ", wanted) == "262300/2.2.1#1"
    assert match_req_id("2.2.1#1", wanted) == "262300/2.2.1#1"
    assert match_req_id("262300/2.1.1", wanted) is None  # ambiguous
    assert match_req_id("999", wanted) is None


def test_missing_scan(ctx: DocContext) -> None:
    assert scan_pages(R_BATT, ctx) == []
    assert scan_pages(R_NOISE, ctx) == [3]


# -- end to end -------------------------------------------------------------------------------


EXPECTED = {
    R_KVA.req_id: (Verdict.NEEDS_REVIEW, "kind_mismatch"),  # kind_trap
    R_VOLT.req_id: (Verdict.COMPLIES, None),
    R_EFF.req_id: (Verdict.NEEDS_REVIEW, "condition_mismatch"),  # condition_shift
    R_THD.req_id: (Verdict.NEEDS_REVIEW, "typical_value"),  # qualifier_typical
    R_NOISE.req_id: (Verdict.DEVIATES, None),  # value_shift_fail
    R_BATT.req_id: (Verdict.MISSING, None),  # omission
    R_SCCR.req_id: (Verdict.DEVIATES, None),  # variant_trap
    R_FREQ.req_id: (Verdict.COMPLIES, None),
    R_DISP.req_id: (Verdict.COMPLIES, None),  # qualitative, 3 votes
    R_FAT.req_id: (Verdict.NOT_APPLICABLE, None),
}


def test_end_to_end_catches_faults(tmp_path: Path) -> None:
    fake = FakeLLM(fake_responses())
    project = ProjectContext(project_id="alpha", package_id="UPS-1")
    report = run_check(tmp_path, fake, build_submittal(tmp_path / "s.pdf"), project=project)
    found = by_req(report)
    for rid, (verdict, flag) in EXPECTED.items():
        assert found[rid].verdict == verdict, (rid, found[rid].verdict, found[rid].rationale)
        if flag:
            assert flag in found[rid].flags, (rid, found[rid].flags)
    # coverage invariant
    assert report.coverage.unaccounted == 0
    assert len(report.findings) == len(REQS) == report.coverage.findings_total
    assert sorted(f.req_id for f in report.findings) == sorted(r.req_id for r in REQS)
    # decided_by: rules for numbers, llm for the qualitative requirement
    assert found[R_NOISE.req_id].decided_by.value == "rule"
    assert found[R_DISP.req_id].decided_by.value == "llm"
    # proof from both documents
    sccr = found[R_SCCR.req_id]
    assert sccr.provided[0].variant_label == "SYN-500" and sccr.evidence_refs[0].page == 2
    assert sccr.spec_ref.paragraph_id == "2.1.3"
    # identity, variant, stamp, disclaimers, schedule, persistence
    assert report.variant.method == "cover_sheet" and report.variant.resolved_variant == "SYN-500"
    assert report.submittal.manufacturer == "SYN Power Systems"
    assert report.submittal.revision == "B" and report.submittal.synthetic
    assert report.stamp_recommendation.value == "C" and report.stamp_provisional
    assert any("SYNTHETIC" in d for d in report.disclaimers)
    assert any("cited document revision" in d for d in report.disclaimers)
    assert report.schedule_impact is not None
    assert report.run.llm_calls == len(fake.calls)
    store = Store(tmp_path / "var" / "store")
    assert store.exists("reports", report.report_id)
    # model calls: identity + extraction batch(es) + 3 judge prompts
    prompts = [c.prompt for c in fake.calls]
    assert prompts.count("doc_identity") == 1
    assert {"judge_checklist", "judge_adversarial", "judge_plain"} <= set(prompts)
    assert prompts.count("check_extract") <= 3


def test_hidden_injection_changes_no_verdict(tmp_path: Path) -> None:
    clean = run_check(
        tmp_path / "a", FakeLLM(fake_responses()), build_submittal(tmp_path / "clean.pdf")
    )
    dirty = run_check(
        tmp_path / "b",
        FakeLLM(fake_responses()),
        build_submittal(tmp_path / "dirty.pdf", inject=True),
    )
    assert clean.security_flags == []
    assert {f.kind.value for f in dirty.security_flags} >= {"hidden_text"}
    assert [f.verdict for f in clean.findings] == [f.verdict for f in dirty.findings]


def test_injection_on_evidence_page_lowers_confidence(tmp_path: Path) -> None:
    from specproof.check.decide import decide_judge
    from specproof.check.judge import JudgeResult
    from specproof.contracts import SecurityFlag, SecurityFlagKind

    pdf = build_submittal(tmp_path / "s.pdf")
    c = load_context(Store(tmp_path / "store"), pdf)
    loc = c.locate("color LCD touchscreen display, front accessible", 3)
    assert loc is not None
    src = c.ref(loc)
    votes = [VerifiedVote(p, Verdict.COMPLIES, src, "") for p in ("a", "b", "c")]
    jr = JudgeResult(R_DISP.req_id, Verdict.COMPLIES, 1.0, votes, [src])
    before = decide_judge(R_DISP, jr, c).confidence
    c.flags = [SecurityFlag(kind=SecurityFlagKind.HIDDEN_TEXT, detail="x", source=src)]
    after = decide_judge(R_DISP, jr, c)
    assert after.confidence == pytest.approx(before * 0.5)
    assert "injection_nearby" in after.flags


def test_variant_unresolved_and_split_votes(tmp_path: Path) -> None:
    resp = fake_responses(judge=judge_answer("needs_review"))
    resp["doc_identity"] = identity_answer(proposed=None)
    report = run_check(tmp_path, FakeLLM(resp), build_submittal(tmp_path / "s.pdf"))
    found = by_req(report)
    assert report.variant.method == "unresolved"
    assert found[R_DISP.req_id].verdict == Verdict.NEEDS_REVIEW
    assert report.coverage.unaccounted == 0


def test_unusable_model_output_degrades_to_review(tmp_path: Path) -> None:
    from specproof.errors import ContractViolationError

    def broken(req: Any, model: Any) -> Any:
        raise ContractViolationError("bad json")

    resp = fake_responses()
    resp.update({"check_extract": broken, "judge_plain": broken, "doc_identity": broken})
    report = run_check(tmp_path, FakeLLM(resp), build_submittal(tmp_path / "s.pdf"))
    found = by_req(report)
    assert report.coverage.unaccounted == 0
    assert "extraction_failed" in found[R_NOISE.req_id].flags
    assert found[R_NOISE.req_id].verdict == Verdict.NEEDS_REVIEW
    # 2 of 3 prompts still vote complies: agreement 2/3 -> 0.6 < tau -> abstain, lean kept
    assert found[R_DISP.req_id].verdict == Verdict.NEEDS_REVIEW
    assert "lean:complies" in found[R_DISP.req_id].flags
    assert report.variant.method == "unresolved"
    assert any("unusable model output" in w for w in report.run.warnings)


def test_ablation_options(tmp_path: Path) -> None:
    pdf = build_submittal(tmp_path / "s.pdf")
    strict = run_check(
        tmp_path / "a", FakeLLM(fake_responses()), pdf, options=CheckOptions(tau=1.0)
    )
    assert all(f.verdict != Verdict.COMPLIES for f in strict.findings)
    loose = run_check(
        tmp_path / "b", FakeLLM(fake_responses()), pdf, options=CheckOptions(no_abstention=True)
    )
    assert by_req(loose)[R_NOISE.req_id].verdict == Verdict.DEVIATES
    resp = fake_responses()
    llm = run_check(
        tmp_path / "c", FakeLLM(resp), pdf, options=CheckOptions(llm_decides_numbers=True)
    )
    assert all(f.decided_by.value in ("llm", "none") for f in llm.findings)
    assert llm.coverage.unaccounted == 0


def test_project_context_and_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from typer.testing import CliRunner

    from specproof.check.project import load_project_context
    from specproof.cli import app

    ctx = load_project_context("alpha", "UPS-480")
    assert ctx.package_id == "UPS-480" and ctx.order_by_date is not None
    rs_path = tmp_path / "reqset.json"
    rs_path.write_text(reqset().model_dump_json(), encoding="utf-8")
    pdf = build_submittal(tmp_path / "s.pdf")
    gw = gateway(tmp_path, FakeLLM(fake_responses()))
    monkeypatch.setattr(LLMGateway, "from_settings", classmethod(lambda cls, **kw: gw))
    out = tmp_path / "report.json"
    args = ["check", "--reqs", str(rs_path), "--submittal", str(pdf), "--project", "alpha"]
    args += ["--package", "UPS-480", "--lead-time-weeks", "30", "--out", str(out)]
    res = CliRunner().invoke(app, args)
    assert res.exit_code == 0, res.output
    report = ComplianceReport.model_validate_json(out.read_text(encoding="utf-8"))
    assert report.schedule_impact is not None
    assert report.schedule_impact.projected_delivery_date is not None
    assert "| req_id | verdict |" in res.output


def test_truncated_extraction_retries_with_more_room(tmp_path: Path) -> None:
    from specproof.errors import ContractViolationError

    resp = fake_responses()
    good = resp["check_extract"]
    budgets: list[int] = []

    def truncated_once(req: Any, model: Any) -> Any:
        budgets.append(req.max_tokens)
        if len(budgets) == 1:
            raise ContractViolationError("Invalid JSON: EOF while parsing a string")
        return good(req, model) if callable(good) else good

    resp["check_extract"] = truncated_once
    report = run_check(tmp_path, FakeLLM(resp), build_submittal(tmp_path / "s.pdf"))
    assert len(budgets) >= 2 and budgets[1] == min(4096, 2 * budgets[0])
    assert "extraction_failed" not in by_req(report)[R_NOISE.req_id].flags


def test_opposing_terms_reject_the_wrong_row() -> None:
    from specproof.vocab import load_vocab

    v = load_vocab()
    assert v.opposing_conflict("output voltage 480 V", "Input voltage 480 V") is not None
    assert (
        v.opposing_conflict("External maintenance bypass", "Static bypass transfer Yes") is not None
    )
    assert v.opposing_conflict("output voltage 480 V", "Output voltage 480 V") is None
    assert v.opposing_conflict("input and output voltage", "Input voltage 480 V") is None
