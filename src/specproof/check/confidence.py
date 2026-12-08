"""Confidence factors and the abstention threshold (ARCHITECTURE §4.7-4.8).

Public API:
    quote_factor(match_score: float | None) -> float          q: 1.00 / 0.95 / 0.85 / 0.0
    rule_confidence(match_score, factors, variant_factor=1.0) -> tuple[float, dict[str, float]]
        c = 0.99 x q x u x k x v; returns (c, {"quote", "unit", "condition", "variant"}).
        `factors` is Comparison.factors ("unit", "condition"; missing keys count as 1.0).
    judge_confidence(agreement: float, q: float) -> float     0.90 x agreement x q
    missing_confidence(text_coverage: float, salience: str) -> float
        0.90 x text_coverage x salience factor (high 1.0, medium 0.8, low 0.6).
    security_adjust(confidence, flags) -> tuple[float, list[str]]
        x 0.5 and flag "injection_nearby" (call when the evidence page has a security flag).
    apply_threshold(verdict, confidence, tau, flags) -> tuple[Verdict, list[str]]
        Below tau (and verdict not needs_review / not_applicable): needs_review plus the
        flags "low_confidence" and "lean:<original verdict>". The eval relies on these.
    load_tau(path=CALIBRATION_PATH) -> float                  config/calibration.yaml, default 0.80
"""

from __future__ import annotations

from pathlib import Path

import yaml

from specproof.contracts import Verdict
from specproof.vocab import CONFIG_DIR, SALIENCE_FACTOR

CALIBRATION_PATH = CONFIG_DIR / "calibration.yaml"
DEFAULT_TAU = 0.80
RULE_BASE = 0.99
JUDGE_BASE = 0.90
MISSING_BASE = 0.90
SECURITY_PENALTY = 0.5
FLAG_LOW_CONFIDENCE = "low_confidence"
FLAG_INJECTION_NEARBY = "injection_nearby"
LEAN_PREFIX = "lean:"


def quote_factor(match_score: float | None) -> float:
    """q from a quote match score: exact 1.00, fuzzy >= 97 0.95, >= 92 0.85, else 0."""
    if match_score is None or match_score >= 100:
        return 1.0
    if match_score >= 97:
        return 0.95
    if match_score >= 92:
        return 0.85
    return 0.0


def rule_confidence(
    match_score: float | None, factors: dict[str, float], variant_factor: float = 1.0
) -> tuple[float, dict[str, float]]:
    """Confidence of a rule-decided finding and its factor breakdown."""
    out = {
        "quote": quote_factor(match_score),
        "unit": float(factors.get("unit", 1.0)),
        "condition": float(factors.get("condition", 1.0)),
        "variant": float(variant_factor),
    }
    c = RULE_BASE * out["quote"] * out["unit"] * out["condition"] * out["variant"]
    return _clip(c), out


def judge_confidence(agreement: float, q: float) -> float:
    """Confidence of a model-decided (qualitative) finding: 0.90 x agreement x q."""
    return _clip(JUDGE_BASE * agreement * q)


def missing_confidence(text_coverage: float, salience: str) -> float:
    """Confidence that a parameter is truly missing: 0.90 x text coverage x salience."""
    return _clip(MISSING_BASE * text_coverage * SALIENCE_FACTOR.get(salience, 0.8))


def security_adjust(confidence: float, flags: list[str]) -> tuple[float, list[str]]:
    """Halve confidence and add `injection_nearby` (evidence page carries a security flag)."""
    new_flags = list(flags)
    if FLAG_INJECTION_NEARBY not in new_flags:
        new_flags.append(FLAG_INJECTION_NEARBY)
    return _clip(confidence * SECURITY_PENALTY), new_flags


def apply_threshold(
    verdict: Verdict, confidence: float, tau: float, flags: list[str]
) -> tuple[Verdict, list[str]]:
    """Abstain below tau: needs_review + `low_confidence` + `lean:<original verdict>`.

    A finding whose evidence sits near instruction-like text (`injection_nearby`) always goes
    to a person, whatever tau is: the security guard never depends on calibration.
    """
    new_flags = list(flags)
    injected = FLAG_INJECTION_NEARBY in flags
    if verdict in (Verdict.NEEDS_REVIEW, Verdict.NOT_APPLICABLE) or (
        confidence >= tau and not injected
    ):
        return verdict, new_flags
    for f in (FLAG_LOW_CONFIDENCE, f"{LEAN_PREFIX}{verdict.value}"):
        if f not in new_flags:
            new_flags.append(f)
    return Verdict.NEEDS_REVIEW, new_flags


def load_tau(path: Path = CALIBRATION_PATH) -> float:
    """Abstention threshold tau from config/calibration.yaml (0.80 when absent)."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError:
        return DEFAULT_TAU
    tau = data.get("tau") if isinstance(data, dict) else None
    return float(tau) if isinstance(tau, int | float) else DEFAULT_TAU


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))
