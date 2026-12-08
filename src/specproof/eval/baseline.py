"""The one-shot baseline (docs/EVALUATION.md §6): one model call per case, no verification.

The whole submittal text and the gold requirement list go into a single prompt; the model
answers a verdict per requirement. The answer is wrapped in a `ComplianceReport` so it is
scored exactly like SpecProof. Nothing is verified and nothing is decided by code: that is
the point of the comparison. Baseline reports are evaluation artifacts only, never shown to
users as findings.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from specproof.contracts import (
    ComplianceReport,
    Coverage,
    DecidedBy,
    DocRole,
    Finding,
    Severity,
    Stamp,
    VariantContext,
    Verdict,
)
from specproof.contracts.ids import stable_id
from specproof.contracts.llm_io import BaselineBatch
from specproof.llm.prompts import DocBlock
from specproof.store import Store

if TYPE_CHECKING:
    from specproof.eval.harness import CaseInput
    from specproof.llm.gateway import LLMGateway

BASELINE_DISCLAIMER = (
    "Evaluation baseline: one unverified model call, used only to compare against SpecProof."
)


def baseline_stamp(findings: list[Finding]) -> Stamp:
    """Simple stamp for the baseline: C if any critical/major issue, B if minor, else A."""
    bad = [f for f in findings if f.verdict in (Verdict.DEVIATES, Verdict.MISSING)]
    if any(f.severity in (Severity.CRITICAL, Severity.MAJOR) for f in bad):
        return Stamp.C
    return Stamp.B if bad else Stamp.A


async def run_baseline(case: CaseInput, gateway: LLMGateway) -> ComplianceReport:
    """Run the one-shot baseline on one case."""
    from specproof.ingest.pipeline import ingest_path, load_pages

    t0 = time.perf_counter()
    started = datetime.now(UTC)
    store = Store(gateway.settings.store_dir)
    ing = ingest_path(store, case.submittal_path, DocRole.SUBMITTAL)
    pages = load_pages(store, ing.info.doc_id)
    docs = [DocBlock(doc_id=ing.info.doc_id, page=p.page, text=p.text) for p in pages]
    checkable = [r for r in case.reqset.requirements]
    reqs = [{"req_id": r.req_id, "text": r.text, "quote": r.source.quote} for r in checkable]
    batch = await gateway.parse(
        "baseline",
        BaselineBatch,
        variables={"requirements": reqs},
        documents=docs,
        max_tokens=min(8192, 48 * len(reqs) + 256),
    )
    answers = {v.req_id: v for v in batch.verdicts}
    findings: list[Finding] = []
    for r in checkable:
        a = answers.get(r.req_id)
        verdict = Verdict(a.verdict) if a else Verdict.NEEDS_REVIEW
        findings.append(
            Finding(
                finding_id=stable_id("fnd", case.case_id, "baseline", r.req_id),
                req_id=r.req_id,
                parameter=r.parameter,
                verdict=verdict,
                severity=r.severity,
                decided_by=DecidedBy.LLM if a else DecidedBy.NONE,
                confidence=1.0 if a else 0.0,
                required_text=r.text,
                required=r.target,
                spec_ref=r.source,
                rationale="baseline answer (unverified)" if a else "baseline gave no answer",
            )
        )
    counts = Counter(f.verdict.value for f in findings)
    run = gateway.run_meta()
    run.duration_ms = int((time.perf_counter() - t0) * 1000)
    run.started_at = started
    return ComplianceReport(
        report_id=stable_id("rpt", case.case_id, "baseline"),
        project_id=case.reqset.project_id,
        reqset_id=case.reqset.reqset_id,
        spec_section=case.reqset.spec_section,
        submittal=ing.info,
        variant=VariantContext(method="unresolved"),
        stamp_recommendation=baseline_stamp(findings),
        stamp_provisional=True,
        stamp_confidence=0.0,
        summary=f"Baseline: {dict(counts)}",
        coverage=Coverage(
            requirements_total=len(checkable),
            findings_total=len(findings),
            by_verdict=dict(counts),
            auto_decided=sum(1 for f in findings if f.verdict != Verdict.NEEDS_REVIEW),
            needs_review=counts.get(Verdict.NEEDS_REVIEW.value, 0),
        ),
        findings=findings,
        disclaimers=[BASELINE_DISCLAIMER],
        run=run,
    )
