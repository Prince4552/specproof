"""Document identity and variant resolution (ARCHITECTURE §3.2 step 2, §4.5).

One model call on the first pages returns a `DocIdentityDraft` and a `VariantDraft` together.
Code keeps only names whose quote it located and that appear in the located text. Variant
precedence: caller's `proposed_variant` > cover sheet / bill of materials (quoted) > a single
variant printed in the document > unresolved.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from specproof.check.context import DocContext
from specproof.contracts import DocumentInfo, SourceRef, VariantContext
from specproof.contracts.llm_io import DocIdentityDraft, LLMContract, VariantDraft
from specproof.errors import ContractViolationError
from specproof.ingest.locate import find_bounded
from specproof.ingest.normalize import normalize_text
from specproof.llm import LLMGateway

log = logging.getLogger(__name__)

IDENTITY_PAGES = 2
_BOM = re.compile(r"\b(bill of materials?|b\.?o\.?m\.?|parts list)\b", re.I)


class IdentityAndVariant(LLMContract):
    """Combined output of `prompts/doc_identity.md` (composed of frozen contract shapes)."""

    identity: DocIdentityDraft
    variant: VariantDraft


@dataclass
class Identity:
    info: DocumentInfo  # submittal info with verified manufacturer / family / revision filled
    vendor_as_stated: str | None
    variant: VariantContext
    source: SourceRef | None = None


def _in(text: str, needle: str | None) -> bool:
    """`needle` printed in normalized `text`, not glued to other letters or digits."""
    n = normalize_text(needle or "")
    return bool(n) and find_bounded(text, n) >= 0


def labels_in_document(ctx: DocContext, labels: list[str]) -> list[str]:
    """Labels printed somewhere in the document (verbatim from the model, checked by code)."""
    all_text = " ".join(ctx.norm_page_text(p) for p in ctx.page_numbers)
    out: list[str] = []
    for lab in labels:
        lab = lab.strip()
        if lab and _in(all_text, lab) and lab not in out:
            out.append(lab)
    return out


def looks_like_variant(header: str) -> bool:
    """A column heading that names a model or rating: it carries a digit ('SYN-500', '500 kVA')."""
    return any(ch.isdigit() for ch in header)


def _table_variant_headers(ctx: DocContext) -> list[str]:
    """Column headings of tables with two or more model/rating columns (candidate variants)."""
    out: list[str] = []
    for tables in ctx.tables.values():
        for t in tables:
            heads = [h for h in t.header[1:] if h and looks_like_variant(h)]
            if len(heads) >= 2:
                out += [h for h in heads if h not in out]
    return out


def resolve_variant(
    ctx: DocContext, draft: VariantDraft | None, proposed_variant: str | None
) -> VariantContext:
    """Apply the variant precedence with verified quotes."""
    seen = labels_in_document(ctx, list(draft.variant_labels_seen) if draft else [])
    for h in _table_variant_headers(ctx):
        if h not in seen:
            seen.append(h)
    if proposed_variant:
        return VariantContext(
            resolved_variant=proposed_variant, method="input", candidates_seen=seen
        )
    if draft and draft.proposed_variant and draft.quote:
        loc = ctx.locate(draft.quote, draft.page, ctx.page_numbers[:IDENTITY_PAGES])
        if loc is not None and _in(normalize_text(loc.page_quote), draft.proposed_variant):
            page_text = ctx.norm_page_text(loc.page)
            method = "bill_of_materials" if _BOM.search(page_text) else "cover_sheet"
            return VariantContext(
                resolved_variant=draft.proposed_variant,
                method=method,
                candidates_seen=seen,
                source=ctx.ref(loc),
            )
        log.info("variant draft %r dropped: quote not located", draft.proposed_variant)
    if len(seen) == 1:
        return VariantContext(
            resolved_variant=seen[0], method="single_variant", candidates_seen=seen
        )
    return VariantContext(resolved_variant=None, method="unresolved", candidates_seen=seen)


def verify_identity(
    ctx: DocContext, draft: DocIdentityDraft | None
) -> tuple[DocumentInfo, str | None, SourceRef | None]:
    """Fill manufacturer / family / revision / vendor only when printed in the located quote
    (or, for revision and family, on the same page)."""
    info = ctx.info
    if draft is None or not draft.quote:
        return info, None, None
    loc = ctx.locate(draft.quote, draft.page, ctx.page_numbers[:IDENTITY_PAGES])
    if loc is None:
        log.info("identity quote not located; identity left empty")
        return info, None, None
    quote_text = normalize_text(loc.page_quote)
    page_text = ctx.norm_page_text(loc.page)
    update: dict[str, str] = {}
    if not info.manufacturer and _in(quote_text, draft.manufacturer):
        update["manufacturer"] = draft.manufacturer or ""
    if not info.product_family and _in(page_text, draft.product_family):
        update["product_family"] = draft.product_family or ""
    if not info.revision and _in(page_text, draft.revision):
        update["revision"] = draft.revision or ""
    vendor = draft.vendor if _in(quote_text, draft.vendor) else None
    if vendor is None and "manufacturer" in update:
        vendor = update["manufacturer"]
    info = info.model_copy(update=update) if update else info
    return info, vendor, ctx.ref(loc)


async def identify(ctx: DocContext, gateway: LLMGateway, proposed_variant: str | None) -> Identity:
    """One `doc_identity` call on the first pages, then code-side verification."""
    blocks = ctx.blocks(ctx.page_numbers[:IDENTITY_PAGES], max_chars=12_000)
    draft: IdentityAndVariant | None = None
    if blocks:
        try:
            draft = await gateway.parse(
                "doc_identity", IdentityAndVariant, documents=blocks, max_tokens=400
            )
        except ContractViolationError as exc:  # identity is optional: carry on without it
            log.warning("doc_identity failed (%s); identity and variant left to code", exc)
            gateway.meter.warn("doc_identity: unusable model output; identity not resolved")
    info, vendor, src = verify_identity(ctx, draft.identity if draft else None)
    ctx.info = info
    variant = resolve_variant(ctx, draft.variant if draft else None, proposed_variant)
    return Identity(info=info, vendor_as_stated=vendor, variant=variant, source=src)
