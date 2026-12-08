from pathlib import Path

from specproof.contracts import ReqCategory, Severity, Verdict
from specproof.synth.labels import CaseLabels, ItemLabel, iter_cases, load_case, save_case
from specproof.vocab import load_severity, load_vocab


def test_vocab_maps_synonyms() -> None:
    v = load_vocab()
    assert v.canonical("SCCR") == "short_circuit_rating"
    assert v.canonical("unknown thing") is None
    assert "sccr" in v.terms("short_circuit_rating")


def test_severity_rules() -> None:
    s = load_severity()
    assert s.severity_for(ReqCategory.PERFORMANCE, "efficiency") == Severity.MAJOR
    crit = s.severity_for(ReqCategory.ELECTRICAL_RATING, "short_circuit_rating")
    assert crit == Severity.CRITICAL
    assert s.severity_for(ReqCategory.DOCUMENTATION, "nameplate_data") == Severity.MINOR
    assert s.is_fundamental("system_voltage") and not s.is_fundamental("efficiency")


def test_case_labels_round_trip(tmp_path: Path) -> None:
    case = CaseLabels(
        case_id="c1",
        set="smoke",
        spec_section="26 99 01",
        reqset_path="eval/datasets/smoke/requirements.gold.json",
        labels={"269901/2.1#1": ItemLabel(verdict=Verdict.DEVIATES, operator="value_shift_fail")},
    )
    save_case(tmp_path / "cases" / "c1", case)
    assert load_case(tmp_path / "cases" / "c1") == case
    assert [p.name for p in iter_cases(tmp_path)] == ["c1"]
