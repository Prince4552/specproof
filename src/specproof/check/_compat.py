"""The one seam between the SubmittalCheck pipeline and the core-rule modules
(`check.units`, `check.compare`, `check.confidence`, `check.stamp`, `schedule.impact`)."""

from __future__ import annotations

from specproof.check.compare import Comparison, best
from specproof.check.confidence import (
    apply_threshold,
    judge_confidence,
    load_tau,
    missing_confidence,
    quote_factor,
    rule_confidence,
    security_adjust,
)
from specproof.check.stamp import comments_for, stamp_for
from specproof.check.units import to_quantity
from specproof.contracts import Qualifier, Quantity, QuantityKind, Stamp
from specproof.schedule.impact import schedule_impact

__all__ = [
    "Comparison",
    "Stamp",
    "apply_threshold",
    "best",
    "comments_for",
    "judge_confidence",
    "load_tau",
    "make_quantity",
    "missing_confidence",
    "quote_factor",
    "rule_confidence",
    "schedule_impact",
    "security_adjust",
    "stamp_for",
]


def make_quantity(
    *,
    text: str,
    value: float | None,
    value_max: float | None,
    unit: str | None,
    qualifier: Qualifier | None,
    kind_hint: str | None,
) -> Quantity:
    """A normalized `Quantity`. `text` is page text, so anything not given is parsed from it.
    A qualifier of None or `unspecified` lets the printed words decide."""
    q = to_quantity(
        text,
        value=value,
        value_max=value_max,
        unit=unit,
        qualifier=None if qualifier in (None, Qualifier.UNSPECIFIED) else qualifier,
    )
    if q.kind == QuantityKind.OTHER and q.value is None and kind_hint == QuantityKind.TEXT.value:
        q = q.model_copy(update={"kind": QuantityKind.TEXT})
    return q
