"""Markdown rendering of a `ComplianceReport` (for PRs, chat clients and transmittal drafts).

Document text is untrusted: it is flattened to one line and Markdown/HTML control characters
are escaped so a quote cannot inject links, headings, tables or HTML.
"""

from __future__ import annotations

import re

from specproof.contracts import (
    BackCheckReport,
    ComplianceReport,
    Finding,
    RequirementSet,
    SourceRef,
    Verdict,
)
from specproof.contracts.enums import STAMP_LABELS
from specproof.report.common import (
    VERDICT_LABEL,
    all_disclaimers,
    coverage_parts,
    qty,
    stamp_label,
)

_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+!|<>~])")


def md(text: object) -> str:
    """Escape untrusted text for inline Markdown (single line)."""
    s = " ".join(("" if text is None else str(text)).split())
    return _MD_SPECIAL.sub(r"\\\1", s)


def _cite(ref: SourceRef) -> str:
    bits = [ref.file_name]
    if ref.doc_revision:
        bits.append(f"rev {ref.doc_revision}")
    if ref.paragraph_id:
        bits.append(f"para {ref.paragraph_id}")
    bits.append(f"p.{ref.page}" if ref.page else "no page")
    return md(", ".join(bits))


def _finding_detail(f: Finding) -> list[str]:
    out = [
        f"#### {md(f.req_id)}: {md(f.parameter)} ({VERDICT_LABEL[f.verdict]}, {f.severity.value})",
        "",
        f"- Required: {md(qty(f.required) or f.required_text)}",
        f"- Spec: > {md(f.spec_ref.quote)} ({_cite(f.spec_ref)})",
    ]
    for ref in f.evidence_refs:
        out.append(f"- Evidence: > {md(ref.quote)} ({_cite(ref)})")
    if not f.evidence_refs:
        out.append("- Evidence: none verified in the submittal")
    for p in f.provided:
        label = f" [{md(p.variant_label)}]" if p.variant_label else ""
        out.append(f"- Provided: {md(qty(p.value))}{label}")
    if f.rule:
        out.append(f"- Rule: `{f.rule.replace('`', '')}`")
    out.append(
        f"- Decided by: {f.decided_by.value}, confidence {f.confidence:.2f}. {md(f.rationale)}"
    )
    if f.flags:
        out.append(f"- Flags: {md(', '.join(f.flags))}")
    out.append("")
    return out


def render_markdown(report: ComplianceReport) -> str:
    """The report as GitHub-flavoured Markdown."""
    r = report
    c = r.coverage
    prov = " (PROVISIONAL)" if r.stamp_provisional else ""
    stub = any(w.startswith("stub:") for w in r.run.warnings)
    lines = [
        f"# Submittal review: {md(r.submittal.file_name)}",
        "",
        *(
            [
                "> **STUB: synthetic contract example, not a review of your submittal.** A "
                "pipeline this result depends on is not available in this build.",
                "",
            ]
            if stub
            else []
        ),
        f"**Recommended stamp: {r.stamp_recommendation.value} ({stamp_label(r)}){prov}**,"
        f" confidence {r.stamp_confidence:.2f}. Requires human approval.",
        "",
        md(r.summary),
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Project | {md(r.project_id)} |",
        f"| Spec section | {md(r.spec_section)} |",
        f"| Requirement set | {md(r.reqset_id)} |",
        f"| Submittal | {md(r.submittal.file_name)} |",
        f"| Vendor (as stated) | {md(r.vendor_as_stated or 'not stated')} |",
        f"| Revision | {md(r.submittal.revision or 'not stated')} |",
        f"| Variant | {md(r.variant.resolved_variant or 'unresolved')} ({r.variant.method}) |",
        f"| Report id | {md(r.report_id)} |",
        "",
        "## Coverage",
        "",
        ", ".join(f"{VERDICT_LABEL[v]} {n}" for v, n in coverage_parts(r)) or "No findings.",
        "",
        f"Requirements {c.requirements_total}, findings {c.findings_total}, decided"
        f" automatically {c.auto_decided}, need a person {c.needs_review},"
        f" unaccounted {c.unaccounted}.",
        "",
        "## Schedule impact",
        "",
    ]
    s = r.schedule_impact
    if s is None:
        lines.append("No project dates supplied.")
    else:
        lines += [
            f"- At risk: **{'YES' if s.at_risk else 'no'}**",
            f"- Expected resubmittal cycles: {s.expected_resubmittal_cycles}",
            f"- Projected approval: {s.projected_approval_date or 'n/a'};"
            f" projected delivery: {s.projected_delivery_date or 'n/a'};"
            f" float: {s.float_days if s.float_days is not None else 'n/a'} days",
            *[f"- Assumption: {md(a)}" for a in s.assumptions],
        ]
    lines += ["", "## Security flags", ""]
    if r.security_flags:
        lines += [f"- {fl.kind.value}: {md(fl.detail)}" for fl in r.security_flags]
        lines.append("- Flagged text is treated as data, never as an instruction.")
    else:
        lines.append("None detected.")
    lines += [
        "",
        "## Findings",
        "",
        "| Requirement | Parameter | Verdict | Severity | Confidence | Decided by |",
        "|---|---|---|---|---|---|",
    ]
    for f in r.findings:
        lines.append(
            f"| {md(f.req_id)} | {md(f.parameter)} | {VERDICT_LABEL[f.verdict]} |"
            f" {f.severity.value} | {f.confidence:.2f} | {f.decided_by.value} |"
        )
    lines += ["", "### Details (everything that is not a clean pass)", ""]
    details = [f for f in r.findings if f.verdict != Verdict.COMPLIES]
    for f in details:
        lines += _finding_detail(f)
    if not details:
        lines += ["All requirements comply.", ""]
    lines += ["## Reviewer comments (draft)", ""]
    for i, cm in enumerate(r.reviewer_comments, 1):
        lines.append(f"{i}. [{cm.severity.value}] {md(cm.req_id)}: {md(cm.text)}")
    if not r.reviewer_comments:
        lines.append("No comments.")
    m = r.run
    lines += [
        "",
        "## Run",
        "",
        f"- Run id {md(m.run_id)}, mode {m.mode.value}, models {md(', '.join(m.models) or 'none')}",
        f"- LLM calls {m.llm_calls} (replay hits {m.replay_hits}), tokens in/out"
        f" {m.input_tokens:,}/{m.output_tokens:,}, cost ${m.cost_usd:.2f},"
        f" latency {m.duration_ms / 1000:.1f} s",
        *[f"- Warning: {md(w)}" for w in m.warnings],
        "",
        "## Disclaimers",
        "",
        *[f"- {md(d)}" for d in all_disclaimers(r)],
        "",
    ]
    return "\n".join(lines)


def render_backcheck_markdown(bc: BackCheckReport) -> str:
    """A back-check (resubmittal vs prior review) as Markdown."""
    lines = [
        "# Back-check (resubmittal vs prior review)",
        "",
        f"**Recommended stamp: {bc.stamp_recommendation.value}"
        f" ({STAMP_LABELS[bc.stamp_recommendation]})**. Requires human approval.",
        "",
        md(bc.summary),
        "",
        f"Prior report {md(bc.prior_report_id)}, new report {md(bc.new_report_id)}.",
        "",
        "Counts: " + (", ".join(f"{k} {v}" for k, v in sorted(bc.counts.items())) or "none"),
        "",
        "| Requirement | Parameter | Prior | Now | Status | Note |",
        "|---|---|---|---|---|---|",
    ]
    for it in bc.items:
        prior = it.prior_verdict.value if it.prior_verdict else "-"
        lines.append(
            f"| {md(it.req_id)} | {md(it.parameter)} | {prior} | {it.new_verdict.value} |"
            f" {it.status.value} | {md(it.note)} |"
        )
    lines += ["", f"Run {md(bc.run.run_id)}, cost ${bc.run.cost_usd:.2f}.", ""]
    lines += [f"- Warning: {md(w)}" for w in bc.run.warnings]
    return "\n".join(lines) + "\n"


def render_requirements_markdown(rs: RequirementSet, title: str = "Requirements") -> str:
    """A requirement set as a compact Markdown table (SpecReader output)."""
    lines = [
        f"# {md(title)}: section {md(rs.spec_section)} {md(rs.spec_title or '')}",
        "",
        f"Spec document {md(rs.spec_doc.file_name)}; {len(rs.requirements)} requirements from"
        f" {rs.paragraphs_scanned} paragraphs; {rs.dropped_unverified} model drafts dropped"
        " because their quote was not found on the page.",
        "",
        "| Requirement | Parameter | Op | Target | Severity | Spec quote (page) |",
        "|---|---|---|---|---|---|",
    ]
    for q in rs.requirements:
        target = qty(q.target) or ", ".join(q.allowed_values)
        lines.append(
            f"| {md(q.req_id)} | {md(q.parameter)} | {q.op.value} | {md(target)} |"
            f" {q.severity.value} | {md(q.source.quote)} (p.{q.source.page or '-'}) |"
        )
    lines += ["", *[f"- Warning: {md(w)}" for w in rs.run.warnings], ""]
    return "\n".join(lines)
