"""Calibrate the abstention threshold τ on dev predictions (docs/EVALUATION.md §7).

No model calls: each saved finding carries its pre-threshold confidence and, when it abstained,
its original lean (`lean:<verdict>` flag). For a candidate τ an item is auto-decided with its raw
verdict when confidence ≥ τ, otherwise it becomes needs_review. Only the dev split may be used.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date as date_cls
from pathlib import Path

import yaml
from pydantic import BaseModel

from specproof.errors import InvalidInputError
from specproof.eval.metrics import (
    NR,
    Item,
    Proportion,
    auto_coverage,
    false_complies_rate,
    selective_precision,
)

UNDECIDABLE = frozenset({NR, "not_applicable"})
TARGET_PRECISION = 0.95
TARGET_FCR = 0.01


class SweepPoint(BaseModel):
    tau: float
    selective_precision: Proportion
    auto_coverage: Proportion
    false_complies_rate: Proportion


class Calibration(BaseModel):
    tau: float
    met_targets: bool
    n_items: int
    point: SweepPoint
    curve: list[SweepPoint]
    note: str


def raw_verdict(item: Item) -> str:
    """The verdict before any threshold: the lean if it abstained only for low confidence.

    Findings held back for other reasons (e.g. `spec_ambiguous`) also carry a `lean:` flag,
    but the pipeline never auto-decides them at any tau, so they stay needs_review.
    """
    if item.lean and "low_confidence" in item.flags:
        return item.lean
    return item.pred


def at_tau(items: Sequence[Item], tau: float) -> list[Item]:
    """Re-threshold items at τ."""
    out = []
    for i in items:
        raw = raw_verdict(i)
        conf = i.confidence if i.confidence is not None else 0.0
        pred = raw if raw in UNDECIDABLE or conf >= tau else NR
        out.append(i.model_copy(update={"pred": pred}))
    return out


def sweep(
    items: Sequence[Item], lo: float = 0.50, hi: float = 0.99, step: float = 0.01
) -> list[SweepPoint]:
    """Selective precision, auto coverage and FCR for τ in [lo, hi]."""
    pts = []
    n = round((hi - lo) / step)
    for k in range(n + 1):
        tau = round(lo + k * step, 2)
        its = at_tau(items, tau)
        pts.append(
            SweepPoint(
                tau=tau,
                selective_precision=selective_precision(its),
                auto_coverage=auto_coverage(its),
                false_complies_rate=false_complies_rate(its),
            )
        )
    return pts


def choose(curve: list[SweepPoint], n_items: int) -> Calibration:
    """Lowest τ meeting precision ≥ 0.95 and FCR ≤ 1%; else the τ with the lowest FCR."""
    for p in curve:
        sp, fcr = p.selective_precision.value, p.false_complies_rate.value
        if sp is not None and sp >= TARGET_PRECISION and (fcr is None or fcr <= TARGET_FCR):
            return Calibration(
                tau=p.tau,
                met_targets=True,
                n_items=n_items,
                point=p,
                curve=curve,
                note="lowest τ with selective precision ≥ 0.95 and FCR ≤ 1% on dev",
            )
    best = min(curve, key=lambda p: (p.false_complies_rate.value or 0.0, -p.auto_coverage.k, p.tau))
    return Calibration(
        tau=best.tau,
        met_targets=False,
        n_items=n_items,
        point=best,
        curve=curve,
        note="no τ met both targets on dev; chose the τ with the lowest FCR (then most coverage)",
    )


def write_calibration(cal: Calibration, path: Path, set_name: str, date: str | None = None) -> None:
    """Write config/calibration.yaml."""
    if set_name != "dev":
        raise InvalidInputError("calibration uses the dev split only (EVALUATION.md §9)")
    p = cal.point
    data = {
        "tau": cal.tau,
        "calibrated": True,
        "date": date or date_cls.today().isoformat(),
        "split": set_name,
        "n_items": cal.n_items,
        "met_targets": cal.met_targets,
        "selective_precision": p.selective_precision.value,
        "auto_coverage": p.auto_coverage.value,
        "false_complies_rate": p.false_complies_rate.value,
        "note": cal.note,
    }
    header = (
        "# Written by `specproof eval calibrate --set dev`. Do not tune on test/real/heldout.\n"
    )
    path.write_text(header + yaml.safe_dump(data, sort_keys=False), encoding="utf-8", newline="\n")


def plot_curve(cal: Calibration, out: Path) -> None:
    """Selective precision against auto-decision coverage, τ marked."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    xs = [p.auto_coverage.value or 0.0 for p in cal.curve]
    ys = [p.selective_precision.value or 0.0 for p in cal.curve]
    fig, ax = plt.subplots(figsize=(6, 4), dpi=120)
    ax.plot(xs, ys, marker=".", color="#2f5d8a")
    cx = cal.point.auto_coverage.value or 0.0
    cy = cal.point.selective_precision.value or 0.0
    ax.scatter([cx], [cy], color="#c0392b", zorder=3, label=f"τ = {cal.tau:.2f}")
    ax.axhline(TARGET_PRECISION, color="#999", linestyle="--", linewidth=1)
    ax.set_xlabel("Auto-decision coverage")
    ax.set_ylabel("Selective precision")
    ax.set_title(f"Dev calibration (n = {cal.n_items} items)")
    ax.set_ylim(0, 1.02)
    ax.set_xlim(0, 1.02)
    ax.legend(loc="lower left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
