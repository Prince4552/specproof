"""Stamp, reviewer comments and schedule impact (M5-T10, M5-T11)."""

from __future__ import annotations

from datetime import date

from check_helpers import finding, req

from specproof.check.stamp import comments_for, stamp_for
from specproof.contracts import Op, ProjectContext, Severity, Stamp, Verdict
from specproof.schedule.impact import schedule_impact


def test_stamp_a_when_all_comply() -> None:
    fs = [finding(1, Verdict.COMPLIES, confidence=0.9), finding(2, Verdict.NOT_APPLICABLE)]
    assert stamp_for(fs, []) == (Stamp.A, False, 0.9)


def test_stamp_d_on_fundamental_deviation() -> None:
    fs = [
        finding(1, Verdict.DEVIATES, parameter="system_voltage", confidence=0.93),
        finding(2, Verdict.DEVIATES, confidence=0.8),
    ]
    stamp, prov, conf = stamp_for(fs, [])
    assert stamp == Stamp.D and not prov and conf == 0.93


def test_stamp_c_and_b() -> None:
    assert stamp_for([finding(1, Verdict.DEVIATES)], [])[0] == Stamp.C
    assert stamp_for([finding(1, Verdict.DEVIATES, severity=Severity.MAJOR)], [])[0] == Stamp.C
    assert stamp_for([finding(1, Verdict.MISSING)], [])[0] == Stamp.C
    assert stamp_for([finding(1, Verdict.MISSING, severity=Severity.MAJOR)], [])[0] == Stamp.B
    minor = finding(1, Verdict.DEVIATES, parameter="finish", severity=Severity.MINOR)
    assert stamp_for([minor], [])[0] == Stamp.B


def test_should_requirement_deviation_counts_minor() -> None:
    r = req("short_circuit_rating", Op.GE, "65 kA", mandatory=False)
    assert stamp_for([finding(1, Verdict.DEVIATES)], [r])[0] == Stamp.B


def test_provisional_on_critical_needs_review() -> None:
    fs = [finding(1, Verdict.COMPLIES), finding(2, Verdict.NEEDS_REVIEW)]
    stamp, prov, _ = stamp_for(fs, [])
    assert stamp == Stamp.A and prov
    minor_nr = finding(2, Verdict.NEEDS_REVIEW, severity=Severity.MINOR)
    assert stamp_for([minor_nr], [])[1]  # an open item keeps stamp A provisional


def test_comments_cite_paragraph_and_page() -> None:
    fs = [
        finding(1, Verdict.COMPLIES),
        finding(2, Verdict.NEEDS_REVIEW, flags=["typical_value", "lean:complies"]),
        finding(3, Verdict.DEVIATES),
        finding(4, Verdict.MISSING, with_evidence=False),
    ]
    cs = comments_for(fs, [])
    assert [c.req_id.split("#")[1] for c in cs] == ["3", "4", "2"]
    dev = cs[0].text
    assert "Para 2.1.1" in dev and "spec p.3" in dev and "Submittal p.4" in dev
    assert '"Short-circuit rating: 65 kA"' in dev and cs[0].evidence_ref is not None
    assert "does not state the short circuit rating" in cs[1].text
    assert "typical_value" in cs[2].text and "lean:" not in cs[2].text
    assert len({c.comment_id for c in cs}) == 3
    assert comments_for(fs, []) == cs  # deterministic


def _ctx(**kw: object) -> ProjectContext:
    base: dict[str, object] = {
        "project_id": "alpha",
        "submittal_date": date(2026, 12, 8),
        "quoted_lead_time_weeks": 42,
        "need_on_site_date": date(2027, 12, 15),
        "order_by_date": date(2027, 1, 31),
    }
    base.update(kw)
    return ProjectContext.model_validate(base)


def test_schedule_stamp_a() -> None:
    s = schedule_impact(Stamp.A, _ctx())
    assert s.expected_resubmittal_cycles == 0
    assert s.projected_approval_date == date(2026, 12, 22)
    assert s.projected_delivery_date == date(2026, 12, 22).fromordinal(
        date(2026, 12, 22).toordinal() + 294 + 7
    )
    assert s.float_days is not None and s.float_days > 0 and not s.at_risk
    assert s.misses_order_by is False
    assert any("42 weeks" in a for a in s.assumptions)


def test_schedule_stamp_c_matches_formula() -> None:
    s = schedule_impact(Stamp.C, _ctx())
    # 14 + 1 x (7 + 14) = 35 days
    assert s.projected_approval_date == date(2027, 1, 12)
    # + 42 x 7 + 7 = 301 days
    assert s.projected_delivery_date == date(2027, 11, 9)
    assert s.float_days == 36 and not s.at_risk


def test_schedule_at_risk_and_d_note() -> None:
    s = schedule_impact(Stamp.D, _ctx(order_by_date=date(2027, 1, 1)))
    assert s.misses_order_by is True and s.at_risk
    assert any("lower bound" in a for a in s.assumptions)
    late = schedule_impact(Stamp.C, _ctx(need_on_site_date=date(2027, 11, 1)))
    assert late.float_days == -8 and late.at_risk


def test_schedule_missing_inputs_give_nulls() -> None:
    s = schedule_impact(Stamp.C, ProjectContext(project_id="alpha"))
    assert s.projected_approval_date is None and s.projected_delivery_date is None
    assert s.float_days is None and s.misses_order_by is None and s.at_risk is False
    assert any("No submittal date" in a for a in s.assumptions)
    s2 = schedule_impact(Stamp.A, _ctx(quoted_lead_time_weeks=None))
    assert s2.projected_approval_date is not None and s2.projected_delivery_date is None
    assert s2.float_days is None
