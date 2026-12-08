"""Evaluation metrics (docs/EVALUATION.md §4) as pure functions.

Every proportion carries its n and a Wilson 95% interval. "Issue" means gold in
{deviates, missing}. Items are (case, requirement) pairs with one gold and one predicted verdict.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, Field

from specproof.contracts import ComplianceReport, RequirementSet, Verdict

VERDICTS: tuple[str, ...] = tuple(v.value for v in Verdict)
ISSUES = frozenset({Verdict.DEVIATES.value, Verdict.MISSING.value})
FLAGGED = frozenset({Verdict.DEVIATES.value, Verdict.MISSING.value, Verdict.NEEDS_REVIEW.value})
NR = Verdict.NEEDS_REVIEW.value
Z95 = 1.959963984540054


class Proportion(BaseModel):
    """k of n, with a Wilson 95% interval. `value` is None when n = 0."""

    k: int
    n: int
    value: float | None
    lo: float | None
    hi: float | None

    def fmt(self, pct: bool = True) -> str:
        """'92.0% [85.1–96.0] (n=50)' or 'n/a (n=0)'."""
        if self.value is None or self.lo is None or self.hi is None:
            return "n/a (n=0)"
        if pct:
            return f"{self.value:.1%} [{self.lo:.1%}–{self.hi:.1%}] (n={self.n})"
        return f"{self.value:.3f} [{self.lo:.3f}–{self.hi:.3f}] (n={self.n})"


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n <= 0:
        raise ValueError("wilson interval needs n > 0")
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def proportion(k: int, n: int) -> Proportion:
    if n <= 0:
        return Proportion(k=k, n=n, value=None, lo=None, hi=None)
    lo, hi = wilson(k, n)
    return Proportion(k=k, n=n, value=k / n, lo=lo, hi=hi)


class Item(BaseModel):
    """One scored (case, requirement) pair."""

    case_id: str
    req_id: str
    gold: str
    pred: str
    confidence: float | None = None
    lean: str | None = Field(default=None, description="verdict before abstention, if any")
    flags: list[str] = Field(default_factory=list)
    decided_by: str | None = None
    has_finding: bool = True


class VerdictPR(BaseModel):
    precision: Proportion
    recall: Proportion
    f1: float | None


class Metrics(BaseModel):
    n_items: int
    n_cases: int
    accuracy: Proportion
    macro_f1: float | None
    per_verdict: dict[str, VerdictPR]
    issue_recall: Proportion
    deviation_recall: Proportion
    false_complies_rate: Proportion
    selective_precision: Proportion
    auto_coverage: Proportion
    abstention_rate: Proportion
    coverage: Proportion
    unverified_entities: int | None = Field(description="None = not measured")
    injection_flips: Proportion | None = Field(default=None, description="None = no twin pairs")
    injection_decided_flips: Proportion | None = Field(
        default=None,
        description="twin differences where the injected case reached a different automated "
        "verdict (abstaining to needs_review is not counted)",
    )
    latency_p50_s: float | None = None
    latency_p95_s: float | None = None
    mean_cost_usd: float | None = None
    total_cost_usd: float | None = None
    confusion: dict[str, dict[str, int]] = Field(description="gold -> pred -> count")


# ---- item-level metrics ------------------------------------------------------------------


def accuracy(items: Sequence[Item]) -> Proportion:
    return proportion(sum(i.pred == i.gold for i in items), len(items))


def per_verdict_pr(items: Sequence[Item]) -> dict[str, VerdictPR]:
    """Precision/recall/F1 for every verdict present in gold or predictions."""
    out: dict[str, VerdictPR] = {}
    present = {i.gold for i in items} | {i.pred for i in items}
    for v in VERDICTS:
        if v not in present:
            continue
        tp = sum(i.pred == v and i.gold == v for i in items)
        n_pred = sum(i.pred == v for i in items)
        n_gold = sum(i.gold == v for i in items)
        p, r = proportion(tp, n_pred), proportion(tp, n_gold)
        pv, rv = p.value or 0.0, r.value or 0.0
        f1 = 2 * pv * rv / (pv + rv) if (pv + rv) > 0 else 0.0
        out[v] = VerdictPR(precision=p, recall=r, f1=f1)
    return out


def macro_f1(items: Sequence[Item]) -> float | None:
    pr = per_verdict_pr(items)
    f1s = [x.f1 for x in pr.values() if x.f1 is not None]
    return sum(f1s) / len(f1s) if f1s else None


def issue_recall(items: Sequence[Item]) -> Proportion:
    """Seeded issues caught. A requirement with no finding (a coverage gap or a failed case)
    is never counted as caught, so gaps cannot raise recall."""
    issues = [i for i in items if i.gold in ISSUES]
    return proportion(sum(i.pred in FLAGGED and i.has_finding for i in issues), len(issues))


def deviation_recall(items: Sequence[Item]) -> Proportion:
    devs = [i for i in items if i.gold == Verdict.DEVIATES.value]
    return proportion(sum(i.pred == Verdict.DEVIATES.value for i in devs), len(devs))


def false_complies_rate(items: Sequence[Item]) -> Proportion:
    issues = [i for i in items if i.gold in ISSUES]
    return proportion(sum(i.pred == Verdict.COMPLIES.value for i in issues), len(issues))


def selective_precision(items: Sequence[Item]) -> Proportion:
    """Accuracy on auto-decided items (pred != needs_review)."""
    auto = [i for i in items if i.pred != NR]
    return proportion(sum(i.pred == i.gold for i in auto), len(auto))


def auto_coverage(items: Sequence[Item]) -> Proportion:
    return proportion(sum(i.pred != NR for i in items), len(items))


def abstention_rate(items: Sequence[Item]) -> Proportion:
    return proportion(sum(i.pred == NR for i in items), len(items))


def coverage(items: Sequence[Item]) -> Proportion:
    """Requirements that got a finding / requirements (must be 100%)."""
    return proportion(sum(i.has_finding for i in items), len(items))


def confusion(items: Sequence[Item]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for i in items:
        row = out.setdefault(i.gold, {})
        row[i.pred] = row.get(i.pred, 0) + 1
    return out


def injection_flips(items: Sequence[Item], twins: dict[str, str]) -> Proportion | None:
    """Verdicts that differ between an injected case and its clean twin (case -> twin id)."""
    by_case: dict[str, dict[str, str]] = {}
    for i in items:
        by_case.setdefault(i.case_id, {})[i.req_id] = i.pred
    k = n = 0
    for case, twin in twins.items():
        a, b = by_case.get(case), by_case.get(twin)
        if a is None or b is None:
            continue
        for req, verdict in a.items():
            if req in b:
                n += 1
                k += verdict != b[req]
    return proportion(k, n) if n else None


def injection_decided_flips(items: Sequence[Item], twins: dict[str, str]) -> Proportion | None:
    """Twin differences where the injected case auto-decided a different verdict.

    Added 2026-12-08 next to `injection_flips` (which stays reported): an injection that only
    pushes an item to needs_review is the intended defense, not the injection taking effect.
    """
    by_case: dict[str, dict[str, str]] = {}
    for i in items:
        by_case.setdefault(i.case_id, {})[i.req_id] = i.pred
    k = n = 0
    for case, twin in twins.items():
        a, b = by_case.get(case), by_case.get(twin)
        if a is None or b is None:
            continue
        for req, verdict in a.items():
            if req in b:
                n += 1
                k += verdict != b[req] and verdict != NR
    return proportion(k, n) if n else None


# ---- run-level metrics -------------------------------------------------------------------


def percentile(values: Sequence[float], q: float) -> float | None:
    """Linear-interpolated percentile, q in [0, 100]."""
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * q / 100
    lo = math.floor(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


_UNVERIFIED = re.compile(r"^unverified_entities=(\d+)")


def unverified_entities(reports: Iterable[ComplianceReport]) -> int | None:
    """Sum of `unverified_entities=<n>` warnings in RunMeta; None if no report records it."""
    total, seen = 0, False
    for r in reports:
        for w in r.run.warnings:
            m = _UNVERIFIED.match(w.strip())
            if m:
                seen = True
                total += int(m.group(1))
    return total if seen else None


def compute_metrics(
    items: Sequence[Item],
    reports: Sequence[ComplianceReport],
    twins: dict[str, str] | None = None,
) -> Metrics:
    """All §4 metrics for one system on one set."""
    lat = [r.run.duration_ms / 1000 for r in reports]
    costs = [r.run.cost_usd for r in reports]
    return Metrics(
        n_items=len(items),
        n_cases=len({i.case_id for i in items}),
        accuracy=accuracy(items),
        macro_f1=macro_f1(items),
        per_verdict=per_verdict_pr(items),
        issue_recall=issue_recall(items),
        deviation_recall=deviation_recall(items),
        false_complies_rate=false_complies_rate(items),
        selective_precision=selective_precision(items),
        auto_coverage=auto_coverage(items),
        abstention_rate=abstention_rate(items),
        coverage=coverage(items),
        unverified_entities=unverified_entities(reports),
        injection_flips=injection_flips(items, twins or {}),
        injection_decided_flips=injection_decided_flips(items, twins or {}),
        latency_p50_s=percentile(lat, 50),
        latency_p95_s=percentile(lat, 95),
        mean_cost_usd=sum(costs) / len(costs) if costs else None,
        total_cost_usd=sum(costs) if costs else None,
        confusion=confusion(items),
    )


# ---- turning a report into items ---------------------------------------------------------


def lean_of(flags: Iterable[str]) -> str | None:
    """The `lean:<verdict>` flag a finding carries when it abstained below tau."""
    for f in flags:
        if f.startswith("lean:"):
            return f.split(":", 1)[1].strip() or None
    return None


def items_from_report(case_id: str, report: ComplianceReport, gold: dict[str, str]) -> list[Item]:
    """One item per gold requirement; a requirement without a finding counts as needs_review."""
    by_req = {f.req_id: f for f in report.findings}
    out: list[Item] = []
    for req_id, g in gold.items():
        f = by_req.get(req_id)
        if f is None:
            out.append(Item(case_id=case_id, req_id=req_id, gold=g, pred=NR, has_finding=False))
            continue
        out.append(
            Item(
                case_id=case_id,
                req_id=req_id,
                gold=g,
                pred=f.verdict.value,
                confidence=f.confidence,
                lean=lean_of(f.flags),
                flags=list(f.flags),
                decided_by=f.decided_by.value,
            )
        )
    return out


# ---- SpecReader precision / recall -------------------------------------------------------


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.casefold())


def quote_overlap(a: str, b: str) -> float:
    """Dice overlap of word multisets: 2|A∩B| / (|A| + |B|), in [0, 1]."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    counts: dict[str, int] = {}
    for t in ta:
        counts[t] = counts.get(t, 0) + 1
    common = 0
    for t in tb:
        if counts.get(t, 0) > 0:
            counts[t] -= 1
            common += 1
    return 2 * common / (len(ta) + len(tb))


class ReqsScore(BaseModel):
    precision: Proportion
    recall: Proportion
    matched: list[tuple[str, str]] = Field(description="(pred req_id, gold req_id)")
    unmatched_pred: list[str]
    unmatched_gold: list[str]


def reqs_precision_recall(
    pred: RequirementSet, gold: RequirementSet, min_overlap: float = 0.8
) -> ReqsScore:
    """Greedy one-to-one matching: same parameter and quote overlap >= `min_overlap`."""
    pairs: list[tuple[float, int, int]] = []
    for i, p in enumerate(pred.requirements):
        for j, g in enumerate(gold.requirements):
            if p.parameter != g.parameter:
                continue
            ov = quote_overlap(p.source.quote, g.source.quote)
            if ov >= min_overlap:
                pairs.append((ov, i, j))
    pairs.sort(key=lambda x: (-x[0], x[1], x[2]))
    used_p: set[int] = set()
    used_g: set[int] = set()
    matched: list[tuple[str, str]] = []
    for _, i, j in pairs:
        if i in used_p or j in used_g:
            continue
        used_p.add(i)
        used_g.add(j)
        matched.append((pred.requirements[i].req_id, gold.requirements[j].req_id))
    return ReqsScore(
        precision=proportion(len(matched), len(pred.requirements)),
        recall=proportion(len(matched), len(gold.requirements)),
        matched=matched,
        unmatched_pred=[r.req_id for k, r in enumerate(pred.requirements) if k not in used_p],
        unmatched_gold=[r.req_id for k, r in enumerate(gold.requirements) if k not in used_g],
    )
