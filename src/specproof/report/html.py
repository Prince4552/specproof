"""Self-contained HTML report for a `ComplianceReport` (inline CSS/JS, no network).

All document-derived text is escaped: documents are untrusted. Page crops are embedded as
base64 PNG when the store holds the original PDF; otherwise they are omitted quietly.
"""

from __future__ import annotations

import html
import logging
from importlib import resources

from specproof.contracts import ComplianceReport, Finding, SourceRef
from specproof.report.common import (
    VERDICT_LABEL,
    all_disclaimers,
    coverage_parts,
    qty,
    stamp_label,
)
from specproof.store import Store

log = logging.getLogger(__name__)
MAX_CROPS_PER_FINDING = 3


def e(text: object) -> str:
    """Escape any value for HTML text or attribute context."""
    return html.escape("" if text is None else str(text), quote=True)


def _asset(name: str) -> str:
    return resources.files("specproof.report").joinpath("assets", name).read_text(encoding="utf-8")


def _crop(store: Store | None, ref: SourceRef) -> str:
    """`<img>` with the quote boxed on its page, or "" when the page cannot be rendered."""
    if store is None or ref.page is None:
        return ""
    try:
        from specproof.ingest.render import png_base64, render_crop

        if not store.has_document(ref.doc_id):
            return ""
        src = store.original_path(ref.doc_id)
        if src.suffix.lower() != ".pdf":
            return ""
        b64 = png_base64(render_crop(src, ref.page, ref.bbox, store.render_dir(ref.doc_id)))
    except Exception as exc:  # a missing crop must never break the report
        log.info("no crop for %s p.%s: %s", ref.doc_id, ref.page, exc)
        return ""
    alt = f"{ref.file_name} page {ref.page} with the quote boxed"
    return f'<img class="crop" alt="{e(alt)}" src="data:image/png;base64,{b64}">'


def _cite(ref: SourceRef) -> str:
    bits = [ref.file_name]
    if ref.doc_revision:
        bits.append(f"rev {ref.doc_revision}")
    if ref.paragraph_id:
        bits.append(f"para {ref.paragraph_id}")
    bits.append(f"p.{ref.page}" if ref.page else "no page (DOCX)")
    bits.append(f"match {ref.match_score:.0f}")
    return " · ".join(bits)


def _quote_block(ref: SourceRef, store: Store | None, cls: str, budget: list[int]) -> str:
    img = ""
    if budget[0] > 0:
        img = _crop(store, ref)
        if img:
            budget[0] -= 1
    return (
        f'<blockquote class="{cls}">{e(ref.quote)}</blockquote>'
        f'<div class="cite">{e(_cite(ref))}</div>{img}'
    )


def _finding_rows(f: Finding, i: int, store: Store | None) -> str:
    did = f"d{i}"
    search = " ".join([f.req_id, f.parameter, f.required_text, f.verdict.value]).lower()
    conf = f"{f.confidence:.2f}"
    row = (
        f'<tr class="row" data-detail="{did}" data-verdict="{e(f.verdict.value)}"'
        f' data-severity="{e(f.severity.value)}" data-by="{e(f.decided_by.value)}"'
        f' data-search="{e(search)}">'
        f'<td class="mono">{e(f.req_id)}</td>'
        f"<td>{e(f.parameter)}<div class='cite'>{e(f.required_text)}</div></td>"
        f'<td><span class="tag v-{e(f.verdict.value)}">{e(VERDICT_LABEL[f.verdict])}</span></td>'
        f'<td class="sev-{e(f.severity.value)}">{e(f.severity.value)}</td>'
        f'<td><span class="conf"><span style="width:{f.confidence * 100:.0f}%"></span></span>'
        f"{conf}</td>"
        f"<td>{e(f.decided_by.value)}</td></tr>"
    )
    budget = [MAX_CROPS_PER_FINDING]
    spec = _quote_block(f.spec_ref, store, "spec", budget)
    if f.evidence_refs:
        ev = "".join(_quote_block(r, store, "ev", budget) for r in f.evidence_refs)
    else:
        ev = '<p class="empty">No verified evidence quote in the submittal.</p>'
    provided = "".join(
        f"<li>{e(qty(p.value))}"
        + (f" <span class='cite'>[{e(p.variant_label)}]</span>" if p.variant_label else "")
        + (" " + e(", ".join(c.text for c in p.conditions)) if p.conditions else "")
        + "</li>"
        for p in f.provided
    )
    why = [f"<b>Required:</b> {e(qty(f.required) or f.required_text)}"]
    if provided:
        why.append(f"<b>Provided:</b><ul class='plain'>{provided}</ul>")
    if f.rule:
        why.append(f"<b>Rule:</b> <code>{e(f.rule)}</code>")
    why.append(f"<b>Why:</b> {e(f.rationale)}")
    if f.flags:
        why.append(f"<b>Flags:</b> {e(', '.join(f.flags))}")
    if f.confidence_factors:
        factors = ", ".join(f"{k} {v:.2f}" for k, v in f.confidence_factors.items())
        why.append(f"<b>Confidence factors:</b> {e(factors)}")
    if f.reviewer_comment:
        why.append(f"<b>Reviewer comment:</b> {e(f.reviewer_comment)}")
    detail = (
        f'<tr class="detail" id="{did}" hidden><td colspan="6"><div class="proof">'
        f"<div><h4>Spec requirement</h4>{spec}</div>"
        f"<div><h4>Submittal evidence</h4>{ev}</div></div>"
        f'<div class="why">{"<br>".join(why)}</div></td></tr>'
    )
    return row + detail


def _header(r: ComplianceReport) -> str:
    sub = r.submittal
    meta = [
        ("Project", r.project_id),
        ("Spec section", r.spec_section),
        ("Requirement set", r.reqset_id),
        ("Submittal", sub.file_name),
        ("Vendor (as stated)", r.vendor_as_stated or "not stated"),
        ("Revision", sub.revision or "not stated"),
        ("Variant", f"{r.variant.resolved_variant or 'unresolved'} ({r.variant.method})"),
        ("Report id", r.report_id),
    ]
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in meta)
    prov = '<span class="tag prov">PROVISIONAL</span> ' if r.stamp_provisional else ""
    letter = r.stamp_recommendation.value
    prov_note = " · provisional" if r.stamp_provisional else ""
    return f"""
<div class="grid g-hdr">
  <div class="card">
    <h1>Submittal review: {e(sub.file_name)}</h1>
    <div>{prov}<span class="tag human">Requires human approval</span></div>
    <p>{e(r.summary)}</p>
    <dl class="meta">{dl}</dl>
  </div>
  <div class="stamp stamp-{e(letter)}">
    <div class="sub">Recommended stamp</div>
    <div class="letter">{e(letter)}</div>
    <div class="label">{e(stamp_label(r))}</div>
    <div class="sub">confidence {r.stamp_confidence:.2f}{prov_note}</div>
    <div class="sub">A person must review and apply the stamp.</div>
  </div>
</div>"""


def _coverage(r: ComplianceReport) -> str:
    c = r.coverage
    total = max(1, sum(n for _, n in coverage_parts(r)))
    segs = "".join(
        f'<span class="{v.value}" style="width:{n / total * 100:.2f}%"'
        f' title="{e(VERDICT_LABEL[v])}: {n}"></span>'
        for v, n in coverage_parts(r)
    )
    legend = "".join(
        f'<span><i class="bar-{v.value}" style="background:var(--{_var(v.value)})"></i>'
        f"{e(VERDICT_LABEL[v])} {n}</span>"
        for v, n in coverage_parts(r)
    )
    return f"""
<div class="card"><h2 style="margin-top:0">Coverage</h2>
  <div class="bar">{segs}</div><div class="legend">{legend}</div>
  <div class="kv"><span>Requirements <b>{c.requirements_total}</b></span>
  <span>Findings <b>{c.findings_total}</b></span>
  <span>Decided automatically <b>{c.auto_decided}</b></span>
  <span>Need a person <b>{c.needs_review}</b></span>
  <span>Unaccounted <b>{c.unaccounted}</b></span></div>
</div>"""


def _var(verdict: str) -> str:
    return {"complies": "ok", "deviates": "bad", "missing": "miss", "needs_review": "rev"}.get(
        verdict, "na"
    )


def _schedule_and_security(r: ComplianceReport) -> str:
    s = r.schedule_impact
    if s is None:
        sched = '<p class="empty">No project dates supplied, so no schedule impact computed.</p>'
    else:
        risk = "yes" if s.at_risk else "no"
        items = [
            ("At risk", f'<span class="risk {risk}">{"YES" if s.at_risk else "no"}</span>'),
            ("Expected resubmittal cycles", e(s.expected_resubmittal_cycles)),
            ("Projected approval", e(s.projected_approval_date or "n/a")),
            ("Projected delivery", e(s.projected_delivery_date or "n/a")),
            ("Float (days)", e(s.float_days if s.float_days is not None else "n/a")),
            ("Misses order-by", e({True: "yes", False: "no", None: "n/a"}[s.misses_order_by])),
        ]
        kv = "".join(f"<span>{k} <b>{v}</b></span>" for k, v in items)
        assumptions = "".join(f"<li>{e(a)}</li>" for a in s.assumptions)
        sched = f'<div class="kv">{kv}</div><ul class="plain">{assumptions}</ul>'
    if r.security_flags:
        flags = "".join(
            f"<li><b>{e(fl.kind.value)}</b>: {e(fl.detail)}"
            + (f" <span class='cite'>({e(_cite(fl.source))})</span>" if fl.source else "")
            + "</li>"
            for fl in r.security_flags
        )
        sec = (
            f'<ul class="plain">{flags}</ul><p class="cite">Flagged text is treated as data and'
            " never followed as an instruction.</p>"
        )
    else:
        sec = '<p class="empty">No hidden text or instruction-like text detected.</p>'
    return f"""
<div class="grid g-2">
  <div class="card"><h2 style="margin-top:0">Schedule impact</h2>{sched}</div>
  <div class="card"><h2 style="margin-top:0">Security flags</h2>{sec}</div>
</div>"""


def _findings(r: ComplianceReport, store: Store | None) -> str:
    buttons = '<button class="on" data-verdict="all">All</button>' + "".join(
        f'<button data-verdict="{v.value}">{e(VERDICT_LABEL[v])} ({n})</button>'
        for v, n in coverage_parts(r)
    )
    rows = "".join(_finding_rows(f, i, store) for i, f in enumerate(r.findings))
    return f"""
<h2>Findings</h2>
<div class="filters">{buttons}
  <select id="f-sev" aria-label="Severity"><option value="">Any severity</option>
    <option>critical</option><option>major</option><option>minor</option></select>
  <select id="f-by" aria-label="Decided by"><option value="">Decided by: any</option>
    <option>rule</option><option>llm</option><option>human</option><option>none</option></select>
  <input id="f-q" type="search" placeholder="Search requirement or parameter">
  <span id="f-count" class="cite"></span>
</div>
<table class="findings"><thead><tr><th>Requirement</th><th>Parameter / requirement</th>
<th>Verdict</th><th>Severity</th><th>Confidence</th><th>Decided by</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="cite">Click a row for the spec quote, the submittal evidence and the highlighted
page.</p>"""


def _comments(r: ComplianceReport) -> str:
    if not r.reviewer_comments:
        return '<h2>Reviewer comments</h2><p class="empty">No comments.</p>'
    items = "".join(
        f'<li><span class="sev-{e(c.severity.value)}">[{e(c.severity.value)}]</span>'
        f' <span class="mono">{e(c.req_id)}</span>: {e(c.text)}'
        f'<div class="cite">Spec: {e(_cite(c.spec_ref))}'
        + (f" · Evidence: {e(_cite(c.evidence_ref))}" if c.evidence_ref else "")
        + "</div></li>"
        for c in r.reviewer_comments
    )
    return (
        '<h2>Reviewer comments (draft)</h2><div class="card">'
        f'<ol class="comments">{items}</ol></div>'
    )


def _run(r: ComplianceReport) -> str:
    m = r.run
    items = [
        ("Run id", m.run_id),
        ("Started", m.started_at.isoformat(timespec="seconds")),
        ("Mode", m.mode.value),
        ("Models", ", ".join(m.models) or "none"),
        ("LLM calls", m.llm_calls),
        ("Replay hits", m.replay_hits),
        ("Tokens in / out", f"{m.input_tokens:,} / {m.output_tokens:,}"),
        ("Cost", f"${m.cost_usd:.2f}"),
        ("Latency", f"{m.duration_ms / 1000:.1f} s"),
        ("Prompt versions", ", ".join(f"{k} {v}" for k, v in m.prompt_versions.items()) or "-"),
    ]
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in items)
    warn = "".join(f"<li>{e(w)}</li>" for w in m.warnings)
    warn_html = f'<ul class="plain">{warn}</ul>' if warn else ""
    return f'<h2>Run</h2><div class="card"><dl class="meta">{dl}</dl>{warn_html}</div>'


def render_html(report: ComplianceReport, store: Store | None = None) -> str:
    """One self-contained HTML page for `report` (crops embedded when `store` has the PDFs)."""
    r = report
    stub = any(w.startswith("stub:") for w in r.run.warnings)
    banner = (
        '<div class="banner"><div class="wrap">Stub result: a pipeline was not available in'
        " this build, so this page shows the synthetic contract example.</div></div>"
        if stub
        else ""
    )
    disclaimers = "".join(f"<li>{e(d)}</li>" for d in all_disclaimers(r))
    title = f"SpecProof review: {r.submittal.file_name}"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>{e(title)}</title><style>{_asset("report.css")}</style></head>
<body>
<header class="top"><div class="wrap"><div class="brand">SpecProof<small>submittal compliance
review</small></div><div>Recommendation only · requires human approval</div></div></header>
{banner}
<main class="wrap">
{_header(r)}
<h2>Overview</h2>
{_coverage(r)}
<div style="height:16px"></div>
{_schedule_and_security(r)}
{_findings(r, store)}
{_comments(r)}
{_run(r)}
<footer><b>Disclaimers</b><ul class="plain">{disclaimers}</ul>
Generated by SpecProof (schema {e(r.schema_version)}).</footer>
</main>
<script>{_asset("report.js")}</script>
</body></html>
"""
