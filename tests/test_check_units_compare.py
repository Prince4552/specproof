"""Units, comparators and confidence: pure deterministic tests (M5-T5, T6, T9)."""

from __future__ import annotations

import pytest
from check_helpers import attr, load_cond, req

from specproof.check.compare import best, compare, norm_text
from specproof.check.confidence import (
    apply_threshold,
    judge_confidence,
    load_tau,
    missing_confidence,
    quote_factor,
    rule_confidence,
    security_adjust,
)
from specproof.check.units import normalize_voltage_system, same_kind, to_quantity
from specproof.contracts import Op, Qualifier, QuantityKind, Verdict

# ---------------------------------------------------------------------------
# units
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "kind", "norm", "unit"),
    [
        ("65 kA", QuantityKind.CURRENT, 65000, "A"),
        ("4,000 A", QuantityKind.CURRENT, 4000, "A"),
        ("0.48 kV", QuantityKind.VOLTAGE, 480, "V"),
        ("500 kVA", QuantityKind.APPARENT_POWER, 500000, "VA"),
        ("450 kW", QuantityKind.REAL_POWER, 450000, "W"),
        ("2 MW", QuantityKind.REAL_POWER, 2_000_000, "W"),
        ("100 kvar", QuantityKind.REACTIVE_POWER, 100000, "var"),
        ("60 Hz", QuantityKind.FREQUENCY, 60, "Hz"),
        ("104 °F", QuantityKind.TEMPERATURE, 40, "degC"),
        ("313.15 K", QuantityKind.TEMPERATURE, 40, "degC"),
        ("96 %", QuantityKind.RATIO, 96, "percent"),
        ("0.9 pu", QuantityKind.RATIO, 90, "percent"),
        ("65 dBA", QuantityKind.SOUND_LEVEL, 65, "dBA"),
        ("1000 mm", QuantityKind.LENGTH, 1, "m"),
        ("90 in", QuantityKind.LENGTH, 2.286, "m"),
        ("2,000 lb", QuantityKind.MASS, 907.18474, "kg"),
        ("15 minutes", QuantityKind.TIME, 900, "s"),
        ("40 kWh", QuantityKind.ENERGY, 40000, "Wh"),
        ("3,412 BTU/h", QuantityKind.REAL_POWER, 999.94, "W"),
    ],
)
def test_every_kind_normalizes(text: str, kind: QuantityKind, norm: float, unit: str) -> None:
    q = to_quantity(text)
    assert q.kind == kind
    assert q.norm_unit == unit
    assert q.norm_value == pytest.approx(norm, rel=1e-3)


def test_qualifiers_and_ranges() -> None:
    assert to_quantity("≥ 96 %").qualifier == Qualifier.MIN
    assert to_quantity("maximum 65 dBA").qualifier == Qualifier.MAX
    assert to_quantity("95% typical").qualifier == Qualifier.TYPICAL
    assert to_quantity("480 V nominal").qualifier == Qualifier.NOMINAL
    up = to_quantity("up to 40 °C")
    assert up.qualifier == Qualifier.UP_TO and up.norm_value == 40
    r = to_quantity("380–480 V")
    assert (r.value, r.value_max, r.qualifier) == (380, 480, Qualifier.RANGE)
    assert to_quantity("65 kA").qualifier == Qualifier.EXACT
    given = to_quantity("see table", value=2, unit="kA", qualifier=Qualifier.MIN)
    assert given.norm_value == 2000 and given.qualifier == Qualifier.MIN


def test_kw_kva_kvar_never_interconvert() -> None:
    kw, kva, kvar = to_quantity("500 kW"), to_quantity("500 kVA"), to_quantity("500 kvar")
    assert not same_kind(kw, kva)
    assert not same_kind(kva, kvar)
    assert not same_kind(kw, kvar)
    assert same_kind(to_quantity("1 MVA"), kva)


def test_heat_and_sound_rules() -> None:
    btu, w = to_quantity("3412 BTU/h"), to_quantity("1 kW")
    assert not same_kind(btu, w)
    assert same_kind(btu, w, allow_heat=True)
    assert same_kind(to_quantity("65 dBA"), to_quantity("70 dBA"))
    assert not same_kind(to_quantity("65 dBA"), to_quantity("65 %"))
    assert same_kind(to_quantity("40 °C"), to_quantity("104 °F"))


@pytest.mark.parametrize(
    ("text", "canon"),
    [
        ("480Y/277 V", "480Y/277V"),
        ("480/277", "480Y/277V"),
        ("480 V 3Ø 4W", "480Y/277V"),
        ("480Y/277VAC, 3-phase, 4-wire", "480Y/277V"),
        ("208Y/120 V", "208Y/120V"),
        ("480 V, 3-phase, 3-wire", "480V 3PH 3W"),
        ("480 V", "480V"),
        ("copper", None),
    ],
)
def test_voltage_systems(text: str, canon: str | None) -> None:
    assert normalize_voltage_system(text) == canon


# ---------------------------------------------------------------------------
# compare
# ---------------------------------------------------------------------------


def test_ge_complies_and_deviates_across_prefixes() -> None:
    r = req("short_circuit_rating", Op.GE, "≥ 65 kA")
    ok = compare(r, attr("short_circuit_rating", "65,000 A"))
    assert ok.verdict == Verdict.COMPLIES and ok.decided
    bad = compare(r, attr("short_circuit_rating", "50 kA"))
    assert bad.verdict == Verdict.DEVIATES
    assert "50 kA" in bad.rule and "65 kA" in bad.rule


@pytest.mark.parametrize(
    ("op", "target", "provided", "verdict"),
    [
        (Op.GT, "40 °C", "50 °C", Verdict.COMPLIES),
        (Op.GT, "40 °C", "40 °C", Verdict.DEVIATES),
        (Op.LE, "5 %", "3 %", Verdict.COMPLIES),
        (Op.LE, "5 %", "6 %", Verdict.DEVIATES),
        (Op.LT, "65 dBA", "64 dBA", Verdict.COMPLIES),
        (Op.EQ, "60 Hz", "60 Hz", Verdict.COMPLIES),
        (Op.EQ, "60 Hz", "50 Hz", Verdict.DEVIATES),
        (Op.BETWEEN, "0–40 °C", "25 °C", Verdict.COMPLIES),
        (Op.BETWEEN, "0–40 °C", "45 °C", Verdict.DEVIATES),
        (Op.SUPPORTS, "480 V", "380–480 V", Verdict.COMPLIES),
        (Op.SUPPORTS, "600 V", "380–480 V", Verdict.DEVIATES),
        (Op.SUPPORTS, "40 °C", "up to 40 °C", Verdict.COMPLIES),
        (Op.LE, "104 °F", "40 °C", Verdict.COMPLIES),
    ],
)
def test_numeric_ops(op: Op, target: str, provided: str, verdict: Verdict) -> None:
    assert compare(req("p", op, target), attr("p", provided)).verdict == verdict


def test_kind_mismatch_is_needs_review() -> None:
    c = compare(req("rated_kva", Op.GE, "500 kVA"), attr("rated_kva", "500 kW"))
    assert c.verdict == Verdict.NEEDS_REVIEW and "kind_mismatch" in c.flags


def test_typical_value_never_meets_a_limit() -> None:
    r = req("efficiency", Op.GE, "96 %")
    c = compare(r, attr("efficiency", "96.5 % typical"))
    assert c.verdict == Verdict.NEEDS_REVIEW and "typical_value" in c.flags


def test_up_to_only_as_supports() -> None:
    c = compare(req("short_circuit_rating", Op.GE, "65 kA"), attr("x", "up to 100 kA"))
    assert c.verdict == Verdict.NEEDS_REVIEW and "up_to_value" in c.flags
    c2 = compare(req("thd", Op.LE, "5 %"), attr("thd", "up to 3 %"))
    assert c2.verdict == Verdict.COMPLIES


def test_condition_mismatch() -> None:
    r = req("efficiency", Op.GE, "96 %", conditions=[load_cond(50)])
    wrong = attr("efficiency", "96.5 %", conditions=[load_cond(100)])
    c = compare(r, wrong)
    assert c.verdict == Verdict.NEEDS_REVIEW and "condition_mismatch" in c.flags
    none = compare(r, attr("efficiency", "96.5 %"))
    assert "condition_mismatch" in none.flags
    right = compare(r, attr("efficiency", "96.5 %", conditions=[load_cond(50)]))
    assert right.verdict == Verdict.COMPLIES and right.factors["condition"] == 1.0


def test_condition_sensitive_factor() -> None:
    c = compare(
        req("efficiency", Op.GE, "96 %"), attr("efficiency", "97 %"), condition_sensitive=True
    )
    assert c.verdict == Verdict.COMPLIES and c.factors["condition"] == 0.80


def test_unit_factor() -> None:
    r = req("p", Op.GE, "65 kA")
    assert compare(r, attr("p", "65 kA")).factors["unit"] == 1.0
    from_ctx = attr("p", "65", raw=True)
    from_ctx = from_ctx.model_copy(
        update={"value": to_quantity("65", value=65, unit="kA", qualifier=Qualifier.EXACT)}
    )
    assert compare(r, from_ctx).factors["unit"] == 0.85
    bare = attr("p", "65")
    c = compare(r, bare)
    assert c.verdict == Verdict.COMPLIES and c.factors["unit"] == 0.60 and "no_unit" in c.flags


def test_one_of_voltage_systems_and_text() -> None:
    r = req("system_voltage", Op.ONE_OF, allowed=["480Y/277 V"])
    assert compare(r, attr("v", "480 V 3Ø 4W", raw=True)).verdict == Verdict.COMPLIES
    assert compare(r, attr("v", "208Y/120 V", raw=True)).verdict == Verdict.DEVIATES
    m = req("bus_material", Op.ONE_OF, allowed=["copper"])
    assert compare(m, attr("m", "Copper", raw=True)).verdict == Verdict.COMPLIES
    assert compare(m, attr("m", "Tin-plated copper bus", raw=True)).verdict == Verdict.COMPLIES
    assert compare(m, attr("m", "Aluminum", raw=True)).verdict == Verdict.DEVIATES
    empty = req("bus_material", Op.ONE_OF)
    assert compare(empty, attr("m", "Copper", raw=True)).verdict == Verdict.NEEDS_REVIEW


def test_contains_all() -> None:
    r = req("listings", Op.CONTAINS_ALL, allowed=["UL 1558", "UL 891"])
    assert compare(r, attr("l", "Listed to UL1558 and UL 891", raw=True)).verdict == (
        Verdict.COMPLIES
    )
    part = compare(r, attr("l", "UL 1558 listed", raw=True))
    assert part.verdict == Verdict.DEVIATES and "partial_match" in part.flags
    prefix = req("listings", Op.CONTAINS_ALL, allowed=["UL 155"])
    assert compare(prefix, attr("l", "UL 1558", raw=True)).verdict == Verdict.DEVIATES
    assert norm_text("UL1558-listed") == "ul 1558 listed"


def test_exists_and_is_true() -> None:
    r = req("remote_monitoring", Op.IS_TRUE)
    assert compare(r, attr("x", "Modbus TCP card included", raw=True)).verdict == (Verdict.COMPLIES)
    assert compare(r, attr("x", "Not included", raw=True)).verdict == Verdict.DEVIATES
    opt = compare(r, attr("x", "Optional", raw=True))
    assert opt.verdict == Verdict.NEEDS_REVIEW and "optional_feature" in opt.flags
    e = req("seismic_cert", Op.EXISTS)
    assert compare(e, attr("x", "Seismic certificate provided", raw=True)).verdict == (
        Verdict.COMPLIES
    )


def test_qualitative_is_undecided() -> None:
    c = compare(req("q", Op.QUALITATIVE), attr("q", "anything", raw=True))
    assert c.verdict == Verdict.NEEDS_REVIEW and not c.decided


def test_best_prefers_decided_and_matching_variant() -> None:
    r = req("rated_kva", Op.GE, "500 kVA")
    a1 = attr("rated_kva", "400 kVA", variant="400")
    a2 = attr("rated_kva", "500 kVA", variant="500")
    pick, c = best(r, [a1, a2])
    assert c is not None and c.verdict == Verdict.NEEDS_REVIEW
    assert "variant_ambiguous" in c.flags
    pick, c = best(r, [a1, a2], variant="500")
    assert pick is a2 and c is not None and c.verdict == Verdict.COMPLIES
    pick, c = best(r, [attr("rated_kva", "500 kW"), a2])
    assert pick is a2 and c is not None and c.verdict == Verdict.COMPLIES
    assert best(r, []) == (None, None)


def test_best_agreeing_variants_decide() -> None:
    r = req("frequency", Op.EQ, "60 Hz")
    _pick, c = best(r, [attr("f", "60 Hz", variant="A"), attr("f", "60 Hz", variant="B")])
    assert c is not None and c.verdict == Verdict.COMPLIES


def test_best_contains_all_union() -> None:
    r = req("listings", Op.CONTAINS_ALL, allowed=["UL 1558", "UL 891"])
    _pick, c = best(r, [attr("l", "UL 1558", raw=True), attr("l", "UL 891", raw=True)])
    assert c is not None and c.verdict == Verdict.COMPLIES and "multi_evidence" in c.flags


# ---------------------------------------------------------------------------
# confidence
# ---------------------------------------------------------------------------


def test_rule_confidence() -> None:
    assert quote_factor(None) == quote_factor(100) == 1.0
    assert quote_factor(98) == 0.95 and quote_factor(93) == 0.85 and quote_factor(80) == 0.0
    c, f = rule_confidence(100.0, {"unit": 1.0, "condition": 1.0})
    assert c == pytest.approx(0.99)
    assert f == {"quote": 1.0, "unit": 1.0, "condition": 1.0, "variant": 1.0}
    c, _ = rule_confidence(97.5, {"unit": 0.85, "condition": 0.8}, 0.6)
    assert c == pytest.approx(0.99 * 0.95 * 0.85 * 0.8 * 0.6)


def test_judge_missing_security() -> None:
    assert judge_confidence(2 / 3, 1.0) == pytest.approx(0.6)
    assert missing_confidence(1.0, "high") == pytest.approx(0.9)
    assert missing_confidence(0.5, "low") == pytest.approx(0.27)
    c, flags = security_adjust(0.9, [])
    assert c == pytest.approx(0.45) and flags == ["injection_nearby"]


def test_apply_threshold() -> None:
    v, flags = apply_threshold(Verdict.COMPLIES, 0.7, 0.8, ["x"])
    assert v == Verdict.NEEDS_REVIEW
    assert flags == ["x", "low_confidence", "lean:complies"]
    v, flags = apply_threshold(Verdict.DEVIATES, 0.85, 0.8, [])
    assert v == Verdict.DEVIATES and flags == []
    v, flags = apply_threshold(Verdict.NOT_APPLICABLE, 0.1, 0.8, [])
    assert v == Verdict.NOT_APPLICABLE and flags == []
    v, flags = apply_threshold(Verdict.MISSING, 0.5, 0.8, [])
    assert v == Verdict.NEEDS_REVIEW and "lean:missing" in flags


def test_load_tau(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert 0.0 < load_tau() <= 1.0  # the repo's calibrated value (config/calibration.yaml)
    p = tmp_path / "c.yaml"
    p.write_text("tau: 0.72\n", encoding="utf-8")
    assert load_tau(p) == pytest.approx(0.72)
    assert load_tau(tmp_path / "missing.yaml") == pytest.approx(0.80)


def test_unitless_count_and_ratio_need_no_unit() -> None:
    def typed(r, kind):  # type: ignore[no-untyped-def]
        assert r.target is not None
        return r.model_copy(update={"target": r.target.model_copy(update={"kind": kind})})

    count = compare(
        typed(req("modules", Op.GE, "not less than 2"), QuantityKind.COUNT), attr("modules", "3")
    )
    assert count.verdict == Verdict.COMPLIES and count.factors["unit"] == 1.0
    pf = compare(
        typed(req("pf", Op.GE, "not less than 0.99"), QuantityKind.RATIO), attr("pf", "0.995")
    )
    assert pf.verdict == Verdict.COMPLIES and "no_unit" not in pf.flags
    # an untyped bare number still carries the no_unit doubt
    assert "no_unit" in compare(req("p", Op.GE, "2"), attr("p", "3")).flags


def test_injection_nearby_always_needs_review() -> None:
    v, flags = apply_threshold(Verdict.COMPLIES, 0.99, 0.10, ["injection_nearby"])
    assert v == Verdict.NEEDS_REVIEW and "lean:complies" in flags
