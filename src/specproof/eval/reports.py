"""Human-readable eval outputs: per-run RESULTS.md, the dated summary, README blocks, ERRORS.md."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path

from specproof.contracts import ComplianceReport, RequirementSet
from specproof.eval.metrics import Item, Metrics

RESULTS_MARK = ("<!-- RESULTS:START -->", "<!-- RESULTS:END -->")
COST_MARK = ("<!-- COST:START -->", "<!-- COST:END -->")


def write_items(path: Path, items: Sequence[Item]) -> None:
    """One JSON line per scored item."""
    lines = [i.model_dump_json() for i in items]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")


def _s(seconds: float | None) -> str:
    return "n/a" if seconds is None else f"{seconds:.0f} s"


def metrics_rows(m: Metrics) -> list[tuple[str, str]]:
    """(metric, formatted value) pairs in the order EVALUATION.md §4 lists them."""
    flips = m.injection_flips.fmt() if m.injection_flips else "no injected pairs"
    unver = "not measured" if m.unverified_entities is None else str(m.unverified_entities)
    return [
        ("False-complies rate (issues predicted complies)", m.false_complies_rate.fmt()),
        ("Issue recall (issues flagged for attention)", m.issue_recall.fmt()),
        ("Deviation recall", m.deviation_recall.fmt()),
        ("Selective precision (accuracy when auto-decided)", m.selective_precision.fmt()),
        ("Auto-decision coverage", m.auto_coverage.fmt()),
        ("Abstention rate (needs_review)", m.abstention_rate.fmt()),
        ("Accuracy (exact verdict)", m.accuracy.fmt()),
        ("Macro-F1", "n/a" if m.macro_f1 is None else f"{m.macro_f1:.3f}"),
        ("Coverage (findings / requirements)", m.coverage.fmt()),
        ("Injection flips (any verdict change vs clean twin)", flips),
        (
            "Injection flips to a different automated verdict",
            m.injection_decided_flips.fmt() if m.injection_decided_flips else "no injected pairs",
        ),
        ("Unverified entities", unver),
        ("Latency per submittal p50 / p95", f"{_s(m.latency_p50_s)} / {_s(m.latency_p95_s)}"),
        ("Cost per submittal", "n/a" if m.mean_cost_usd is None else f"${m.mean_cost_usd:.2f}"),
    ]


def _confusion_md(m: Metrics) -> str:
    verdicts = sorted({g for g in m.confusion} | {p for r in m.confusion.values() for p in r})
    head = "| gold \\ predicted | " + " | ".join(verdicts) + " |"
    sep = "|---" * (len(verdicts) + 1) + "|"
    rows = [
        f"| {g} | " + " | ".join(str(m.confusion.get(g, {}).get(p, 0)) for p in verdicts) + " |"
        for g in verdicts
        if g in m.confusion
    ]
    return "\n".join([head, sep, *rows])


def run_results_md(summary: object) -> str:
    """RESULTS.md for one (set, system) run."""
    from specproof.eval.harness import RunSummary

    assert isinstance(summary, RunSummary)
    m = summary.metrics
    tau = "default" if summary.tau is None else f"{summary.tau:.2f}"
    lines = [
        f"# {summary.set} / {summary.system}: {summary.date}, commit {summary.commit or 'n/a'}",
        "",
        f"Cases: {m.n_cases} ({summary.cases_run} run now, {summary.cases_resumed} resumed), "
        f"items: {m.n_items}. Mode: {summary.mode or 'n/a'}. "
        f"τ: {tau} ({'calibrated on dev' if summary.tau_calibrated else 'not calibrated'}).",
        "",
        "| Metric | Value [95% Wilson interval] (n) |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in metrics_rows(m)],
        "",
        "## Confusion (gold rows, predicted columns)",
        "",
        _confusion_md(m),
        "",
    ]
    if summary.failed_cases:
        lines += ["## Failed cases (counted as needs_review for every item)", ""]
        lines += [f"- `{c}`: {e}" for c, e in summary.failed_cases.items()]
        lines.append("")
    return "\n".join(lines)


_SPLITS = {"smoke", "dev", "test", "real", "heldout"}


def load_summaries(date_dir: Path) -> list[dict[str, object]]:
    """Every metrics.json under eval/reports/<date>/<set>/<system>/."""
    out = []
    for p in sorted(date_dir.glob("*/*/metrics.json")):
        if p.parent.parent.name not in _SPLITS:  # e.g. live-run/ records, linked separately
            continue
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def _cell(m: dict[str, object], key: str) -> str:
    p = m.get(key)
    if not isinstance(p, dict) or p.get("value") is None:
        return "n/a"
    return f"{p['value']:.1%} [{p['lo']:.0%}–{p['hi']:.0%}]"


def headline_table(summaries: list[dict[str, object]]) -> str:
    """Markdown table, one row per (set, system)."""
    head = (
        "| Set | System | Cases / items | FCR ↓ | Issue recall | Selective precision "
        "| Auto coverage | Accuracy | Coverage | Injection flips | p50 / p95 | Cost |"
    )
    rows = [head, "|---" * 12 + "|"]
    for s in summaries:
        m = s["metrics"]
        assert isinstance(m, dict)
        flips = m.get("injection_flips")
        dec = m.get("injection_decided_flips")
        flip_txt = (
            f"{flips['k']}/{flips['n']} ({dec['k'] if isinstance(dec, dict) else '?'} decided)"
            if isinstance(flips, dict)
            else "n/a"
        )
        p50, p95 = m.get("latency_p50_s"), m.get("latency_p95_s")
        lat = f"{_s(p50)} / {_s(p95)}" if isinstance(p50, float) else "n/a"
        cost = m.get("mean_cost_usd")
        rows.append(
            f"| {s['set']} | {s['system']} | {m['n_cases']} / {m['n_items']} "
            f"| {_cell(m, 'false_complies_rate')} | {_cell(m, 'issue_recall')} "
            f"| {_cell(m, 'selective_precision')} | {_cell(m, 'auto_coverage')} "
            f"| {_cell(m, 'accuracy')} | {_cell(m, 'coverage')} | {flip_txt} | {lat} "
            f"| {'n/a' if cost is None else f'${cost:.2f}'} |"
        )
    return "\n".join(rows)


def write_dated_results(date_dir: Path, hardware: str) -> Path:
    """eval/reports/<date>/RESULTS.md combining every run of that date."""
    sums = load_summaries(date_dir)
    commits = sorted({str(s.get("commit")) for s in sums})
    taus = sorted({str(s.get("tau")) for s in sums})
    text = "\n".join(
        [
            f"# Results: {date_dir.name}, commit {', '.join(commits) or 'n/a'}",
            "",
            f"τ per run: {', '.join(taus)}. Hardware: {hardware}. Model: local (Ollama), $0.",
            "Every proportion: value [95% Wilson interval]; n items in the 'Cases / items' column.",
            "Synthetic cases are generated with seeded faults (labels exact by construction).",
            "",
            headline_table(sums),
            "",
            "Per-run details: `<set>/<system>/RESULTS.md`; errors on dev: `ERRORS.md`.",
            "",
        ]
    )
    out = date_dir / "RESULTS.md"
    out.write_text(text, encoding="utf-8", newline="\n")
    return out


def replace_block(text: str, marks: tuple[str, str], body: str) -> str:
    """Replace the text between two markers (create them at the end if missing)."""
    start, end = marks
    block = f"{start}\n{body.strip()}\n{end}"
    if start in text and end in text:
        pattern = re.escape(start) + r".*?" + re.escape(end)
        return re.sub(pattern, lambda _m: block, text, count=1, flags=re.S)
    return text.rstrip() + "\n\n" + block + "\n"


def update_readme(readme: Path, results_md: str, cost_md: str) -> None:
    """Refresh the RESULTS and COST blocks of the README."""
    text = readme.read_text(encoding="utf-8")
    text = replace_block(text, RESULTS_MARK, results_md)
    text = replace_block(text, COST_MARK, cost_md)
    readme.write_text(text, encoding="utf-8", newline="\n")


def errors_md(
    items: Sequence[Item],
    reports: dict[str, ComplianceReport],
    reqsets: dict[str, RequirementSet],
    case_reqset: dict[str, str],
) -> str:
    """ERRORS.md: every wrong item with spec quote, evidence quote, predicted vs gold, factors."""
    wrong = [i for i in items if i.pred != i.gold]
    out = [f"# Error analysis (dev only): {len(wrong)} wrong of {len(items)} items", ""]
    for i in wrong:
        rep = reports.get(i.case_id)
        f = next((x for x in rep.findings if x.req_id == i.req_id), None) if rep else None
        rs = reqsets.get(case_reqset.get(i.case_id, ""))
        req = next((r for r in rs.requirements if r.req_id == i.req_id), None) if rs else None
        out.append(f"## {i.case_id} · `{i.req_id}`: predicted **{i.pred}**, gold **{i.gold}**")
        if req:
            out.append(f"- Requirement: {req.text} (`{req.parameter}`, op `{req.op.value}`)")
            out.append(f"- Spec quote (p. {req.source.page}): “{req.source.quote}”")
        if f:
            for ref in f.evidence_refs[:2]:
                out.append(f"- Evidence (p. {ref.page}): “{ref.quote}”")
            if f.rule:
                out.append(f"- Rule: {f.rule}")
            out.append(f"- Rationale: {f.rationale}")
            factors = ", ".join(f"{k}={v:.2f}" for k, v in f.confidence_factors.items())
            out.append(
                f"- Confidence {f.confidence:.2f} ({factors or 'no factors'}); "
                f"flags: {', '.join(f.flags) or 'none'}; decided by {f.decided_by.value}"
            )
        else:
            out.append("- No finding for this requirement (case failed or coverage gap).")
        out.append("")
    return "\n".join(out)
