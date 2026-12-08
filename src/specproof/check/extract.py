"""Attribute extraction per retrieval batch (ARCHITECTURE §3.2 step 4) plus verification.

One `check_extract` call per batch of requirements that share pages. Tables need the stronger
role (`extract_strong`), plain text the fast one. Output is kept compact: the model lists only
requirements it found, with short quotes and no explanations.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from specproof.check.context import DocContext, match_req_id
from specproof.check.verify import Rejected, Verified, verify_draft
from specproof.contracts import Requirement
from specproof.contracts.llm_io import AttributeDraftBatch
from specproof.errors import ContractViolationError
from specproof.index.bm25 import Batch
from specproof.llm import DocBlock, LLMGateway

log = logging.getLogger(__name__)

OUT_TOKENS_PER_REQ = 110
MAX_ATTRS_PER_REQ = 4


@dataclass
class ExtractionResult:
    verified: dict[str, list[Verified]] = field(default_factory=dict)
    rejected: list[Rejected] = field(default_factory=list)
    drafts: int = 0
    pages_seen: dict[str, set[int]] = field(default_factory=dict)
    failed: set[str] = field(default_factory=set)  # req_ids whose extraction call failed

    def merge(self, other: ExtractionResult) -> None:
        for rid, items in other.verified.items():
            self.verified.setdefault(rid, []).extend(items)
        self.rejected += other.rejected
        self.drafts += other.drafts
        self.failed |= other.failed
        for rid, pages in other.pages_seen.items():
            self.pages_seen.setdefault(rid, set()).update(pages)


def _req_view(r: Requirement) -> dict[str, str]:
    return {"req_id": r.req_id, "parameter": r.parameter, "text": " ".join(r.text.split())[:240]}


async def _parse(
    gateway: LLMGateway,
    items: list[Requirement],
    variant: str | None,
    blocks: list[DocBlock],
    role: str,
    max_tokens: int,
) -> AttributeDraftBatch:
    return await gateway.parse(
        "check_extract",
        AttributeDraftBatch,
        variables={"requirements": [_req_view(r) for r in items], "variant": variant},
        documents=blocks,
        role=role,
        max_tokens=max_tokens,
    )


async def extract_batch(
    batch: Batch,
    reqs: dict[str, Requirement],
    ctx: DocContext,
    gateway: LLMGateway,
    *,
    variant: str | None,
    no_quote_verification: bool = False,
) -> ExtractionResult:
    """Extract and verify one batch."""
    items = [reqs[r] for r in batch.req_ids if r in reqs]
    blocks = ctx.blocks(batch.pages)
    res = ExtractionResult(pages_seen={r.req_id: set(batch.pages) for r in items})
    if not items or not blocks:
        return res
    role = "extract_strong" if batch.table_pages else "extract_fast"
    budget = min(4096, 200 + OUT_TOKENS_PER_REQ * len(items))
    try:
        try:
            out = await _parse(gateway, items, variant, blocks, role, budget)
        except ContractViolationError as exc:
            if "EOF" not in str(exc) or budget >= 4096:
                raise
            # The output was cut off at the token budget: one more try with twice the room.
            log.info("check_extract output truncated at %d tokens; retrying larger", budget)
            out = await _parse(gateway, items, variant, blocks, role, min(4096, 2 * budget))
    except ContractViolationError as exc:
        # Unusable model output: these requirements go to a person, never to `missing`.
        log.warning("extraction batch failed (%s); %d requirements need review", exc, len(items))
        gateway.meter.warn(f"check_extract: unusable model output for {len(items)} requirements")
        res.failed.update(r.req_id for r in items)
        return res
    per_req: dict[str, int] = {}
    for d in out.attributes:
        rid = match_req_id(d.req_id, batch.req_ids)
        req = reqs.get(rid) if rid else None
        if rid is None or req is None:
            log.info("draft for unknown or unrequested req_id %r ignored", d.req_id)
            continue
        if rid != d.req_id:
            d = d.model_copy(update={"req_id": rid})
        if not d.found:
            continue
        per_req[d.req_id] = per_req.get(d.req_id, 0) + 1
        if per_req[d.req_id] > MAX_ATTRS_PER_REQ:
            continue
        res.drafts += 1
        v = verify_draft(
            d, req, ctx, shown_pages=batch.pages, no_quote_verification=no_quote_verification
        )
        if isinstance(v, Rejected):
            log.info("discarded draft for %s (page %s): %s", v.req_id, v.page, v.reason)
            res.rejected.append(v)
        else:
            res.verified.setdefault(d.req_id, []).append(v)
    return res


async def extract_all(
    batches: list[Batch],
    reqs: dict[str, Requirement],
    ctx: DocContext,
    gateway: LLMGateway,
    *,
    variant: str | None,
    no_quote_verification: bool = False,
) -> ExtractionResult:
    """Run every batch concurrently (the gateway's semaphore bounds parallel calls)."""
    parts = await asyncio.gather(
        *(
            extract_batch(
                b, reqs, ctx, gateway, variant=variant, no_quote_verification=no_quote_verification
            )
            for b in batches
        )
    )
    total = ExtractionResult()
    for p in parts:
        total.merge(p)
    return total
