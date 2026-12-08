"""SubmittalCheck pipeline (ARCHITECTURE §3.2): one `ComplianceReport` per submittal.

ingest -> identity + variant -> retrieve -> extract + verify -> decide (rules) / 3-vote judge
(qualitative) -> missing logic (scan, one re-extraction) -> confidence + τ -> stamp, comments,
schedule impact, disclaimers -> store.
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from pathlib import Path

from specproof.check import _compat
from specproof.check.context import DocContext
from specproof.check.decide import (
    Decision,
    decide_judge,
    decide_missing,
    decide_rule,
    decide_unproven,
    finalize,
    not_applicable,
    usable,
)
from specproof.check.extract import ExtractionResult, extract_all
from specproof.check.identity import identify
from specproof.check.judge import JudgeResult, judge
from specproof.check.missing import MAX_RESCAN_PAGES, salience, scan_pages, text_coverage
from specproof.check.options import CheckOptions
from specproof.contracts import (
    ComplianceReport,
    Coverage,
    DocRole,
    DocumentInfo,
    Finding,
    Op,
    ProjectContext,
    Requirement,
    RequirementSet,
    VariantContext,
    Verdict,
)
from specproof.contracts.enums import STAMP_LABELS
from specproof.contracts.ids import stable_id
from specproof.index.bm25 import Batch, PageRetriever, batch_requirements
from specproof.ingest.models import PageData, Table
from specproof.ingest.pipeline import ingest_path, load_flags, load_pages, load_tables
from specproof.llm import LLMGateway
from specproof.llm.cost import percentile
from specproof.store import Store

log = logging.getLogger(__name__)

TOP_PAGES = 2
JUDGE_PAGES = 6
SYNTHETIC_MARK = "SYNTHETIC"


def _is_synthetic(pages: list[PageData]) -> bool:
    """Our generated documents print the word SYNTHETIC on their first page."""
    return bool(pages) and SYNTHETIC_MARK in pages[0].text


def load_context(store: Store, submittal_path: Path) -> DocContext:
    """Ingest (or reuse) the submittal and load pages, tables and security flags."""
    res = ingest_path(store, submittal_path, DocRole.SUBMITTAL)
    info = res.info
    pages = load_pages(store, info.doc_id)
    if not info.synthetic and _is_synthetic(pages):
        info = info.model_copy(update={"synthetic": True})
        store.update_document(info)
    tables: dict[int, list[Table]] = {}
    for t in load_tables(store, info.doc_id):
        tables.setdefault(t.page, []).append(t)
    return DocContext(
        info=info,
        pages={p.page: p for p in pages},
        tables=tables,
        flags=load_flags(store, info.doc_id),
    )


def _is_judged(req: Requirement, options: CheckOptions) -> bool:
    return req.op == Op.QUALITATIVE or options.llm_decides_numbers


def _rescan_batches(
    reqs: list[Requirement], ctx: DocContext, seen: dict[str, set[int]]
) -> tuple[list[Batch], dict[str, list[int]]]:
    """Requirements without evidence whose terms appear on pages not yet shown to the model."""
    scan_hits: dict[str, list[int]] = {}
    new_pages: dict[str, list[int]] = {}
    for r in reqs:
        hits = scan_pages(r, ctx)
        scan_hits[r.req_id] = hits
        fresh = [p for p in hits if p not in seen.get(r.req_id, set())][:MAX_RESCAN_PAGES]
        if fresh:
            new_pages[r.req_id] = fresh
    return batch_requirements(new_pages, table_pages=ctx.table_pages()), scan_hits


def _coverage(reqs: list[Requirement], findings: list[Finding]) -> Coverage:
    by = Counter(f.verdict.value for f in findings)
    covered = {f.req_id for f in findings}
    return Coverage(
        requirements_total=len(reqs),
        findings_total=len(findings),
        by_verdict={v.value: by.get(v.value, 0) for v in Verdict},
        auto_decided=sum(1 for f in findings if f.verdict != Verdict.NEEDS_REVIEW),
        needs_review=by.get(Verdict.NEEDS_REVIEW.value, 0),
        unaccounted=sum(1 for r in reqs if r.req_id not in covered),
    )


def _disclaimers(info: DocumentInfo) -> list[str]:
    rev = f" (revision {info.revision})" if info.revision else ""
    out = [
        f"Findings apply only to the cited document revision: {info.file_name}{rev}. "
        "They say nothing about other revisions, options or products.",
        "This is a recommendation. A qualified person must review and apply the stamp.",
    ]
    if info.synthetic:
        out.insert(0, "SYNTHETIC document: a generated sample, not a real product or vendor.")
    return out


def _summary(cov: Coverage, stamp: str, provisional: bool) -> str:
    parts = [f"{n} {v.replace('_', ' ')}" for v, n in cov.by_verdict.items() if n]
    label = STAMP_LABELS[_compat.Stamp(stamp)]
    prov = " (provisional: critical items need a person)" if provisional else ""
    return (
        f"{cov.requirements_total} requirements checked: {', '.join(parts)}. "
        f"Recommended stamp {stamp} ({label}){prov}."
    )


async def check_submittal(
    reqset: RequirementSet,
    submittal_path: Path,
    *,
    gateway: LLMGateway,
    project: ProjectContext | None = None,
    proposed_variant: str | None = None,
    options: CheckOptions | None = None,
) -> ComplianceReport:
    """Check one submittal against a requirement set; exactly one finding per requirement."""
    options = options or CheckOptions()
    store = Store(gateway.settings.store_dir)
    ctx = load_context(store, Path(submittal_path))
    tau = (
        0.0
        if options.no_abstention
        else (options.tau if options.tau is not None else _compat.load_tau())
    )
    reqs = list(reqset.requirements)
    by_id = {r.req_id: r for r in reqs}

    identity = await identify(ctx, gateway, proposed_variant)
    variant = identity.variant

    checkable = [r for r in reqs if r.checkable_from_product_data]
    judged = [r for r in checkable if _is_judged(r, options)]
    ruled = [r for r in checkable if not _is_judged(r, options)]

    retriever = PageRetriever(
        list(ctx.pages.values()), [t for ts in ctx.tables.values() for t in ts], ctx.vocab
    )
    hits = {r.req_id: retriever.top_pages(r, TOP_PAGES) for r in ruled}
    batches = batch_requirements(hits, table_pages=ctx.table_pages())
    # One judge context for all qualitative requirements: the pages most of them point at.
    votes_for_page = Counter(p for r in judged for p in retriever.top_pages(r, TOP_PAGES))
    ranked = sorted(votes_for_page, key=lambda p: (-votes_for_page[p], p))
    judge_pages = ranked[:JUDGE_PAGES] or ctx.page_numbers[:JUDGE_PAGES]

    extraction, votes = await asyncio.gather(
        extract_all(
            batches,
            by_id,
            ctx,
            gateway,
            variant=variant.resolved_variant,
            no_quote_verification=options.no_quote_verification,
        ),
        judge(judged, judge_pages, ctx, gateway),
    )

    # Missing logic: scan, then one re-extraction from pages not yet shown.
    lacking = [r for r in ruled if not usable(extraction.verified.get(r.req_id, []), variant)]
    rescans, scan_hits = _rescan_batches(lacking, ctx, extraction.pages_seen)
    if rescans:
        extraction.merge(
            await extract_all(
                rescans,
                by_id,
                ctx,
                gateway,
                variant=variant.resolved_variant,
                no_quote_verification=options.no_quote_verification,
            )
        )

    report_id = stable_id(
        "rpt",
        reqset.reqset_id,
        ctx.info.doc_id,
        variant.resolved_variant or "",
        options.model_dump_json(),
    )
    coverage_ratio = text_coverage(ctx)
    findings: list[Finding] = []
    for r in reqs:
        d = _decide_one(r, ctx, extraction, votes, scan_hits, variant, coverage_ratio)
        findings.append(finalize(r, d, report_id, tau))

    stamp, provisional, stamp_conf = _compat.stamp_for(findings, reqs)
    comments = _compat.comments_for(findings, reqs)
    by_req = {c.req_id: c.text for c in comments}
    findings = [f.model_copy(update={"reviewer_comment": by_req.get(f.req_id)}) for f in findings]
    schedule = _compat.schedule_impact(stamp, project) if project is not None else None
    cov = _coverage(reqs, findings)

    lat = gateway.meter.latencies_ms
    if lat:
        msg = (
            f"llm latency p50={percentile(lat, 50)} ms p95={percentile(lat, 95)} ms "
            f"over {len(lat)} live calls"
        )
        log.info(msg)
        gateway.meter.warn(msg)
    log.info("submittal check %s: %d calls", report_id, gateway.meter.llm_calls)
    ablations = [
        name
        for name in ("no_quote_verification", "llm_decides_numbers", "no_abstention")
        if getattr(options, name)
    ]
    disclaimers = _disclaimers(ctx.info)
    if ablations:
        for name in ablations:
            gateway.meter.warn(f"ablation:{name}")
        disclaimers.append(
            "EVALUATION ABLATION RUN (" + ", ".join(ablations) + "): safeguards are switched "
            "off on purpose; do not use these findings."
        )

    report = ComplianceReport(
        report_id=report_id,
        project_id=project.project_id if project else reqset.project_id,
        reqset_id=reqset.reqset_id,
        spec_section=reqset.spec_section,
        submittal=ctx.info,
        vendor_as_stated=identity.vendor_as_stated,
        variant=variant,
        stamp_recommendation=stamp,
        stamp_provisional=provisional,
        stamp_confidence=round(max(0.0, min(1.0, stamp_conf)), 4),
        summary=_summary(cov, stamp.value, provisional),
        coverage=cov,
        findings=findings,
        reviewer_comments=comments,
        schedule_impact=schedule,
        security_flags=ctx.flags,
        disclaimers=disclaimers,
        run=gateway.run_meta(),
    )
    store.save("reports", report.report_id, report)
    return report


def _decide_one(
    r: Requirement,
    ctx: DocContext,
    extraction: ExtractionResult,
    votes: dict[str, JudgeResult],
    scan_hits: dict[str, list[int]],
    variant: VariantContext,
    coverage_ratio: float,
) -> Decision:
    if not r.checkable_from_product_data:
        return not_applicable(r)
    if r.req_id in votes:
        jr = votes[r.req_id]
        if jr.verdict == Verdict.MISSING:
            hits = scan_pages(r, ctx)
            if hits:
                return decide_unproven(r, hits, 0)
            return decide_missing(r, coverage_ratio, salience(r, ctx))
        return decide_judge(r, jr, ctx)
    items = usable(extraction.verified.get(r.req_id, []), variant)
    if items:
        return decide_rule(r, items, ctx, variant)
    if r.req_id in extraction.failed:
        d = decide_unproven(r, scan_hits.get(r.req_id) or [], 0)
        d.flags.append("extraction_failed")
        d.rationale = "The extraction call returned unusable output; a person should check."
        return d
    hits = scan_hits[r.req_id] if r.req_id in scan_hits else scan_pages(r, ctx)
    other_variants = extraction.verified.get(r.req_id, [])
    rejected = [x for x in extraction.rejected if x.req_id == r.req_id]
    if hits or other_variants or rejected:
        # The model pointed at something (even if unproven): a person decides, never `missing`.
        pages = hits or sorted({v.page for v in other_variants} | {x.page or 0 for x in rejected})
        d = decide_unproven(r, [p for p in pages if p], len(rejected))
        if other_variants:
            d.flags.append("variant_value_missing")
        return d
    return decide_missing(r, coverage_ratio, salience(r, ctx))
