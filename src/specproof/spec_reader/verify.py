"""Verify model drafts against the spec (ARCHITECTURE §4.1).

A draft survives only when its quote is located on a page inside its paragraph's page span and
every number in its `value_text` (and its value/value_max) appears in the quote. When overrides
changed the paragraph, the quote is first found in the effective text and mapped back to the
original words, which are then located on the page; the stored quote is always page text.
"""

from __future__ import annotations

import re

from specproof.contracts import DocumentInfo, SourceRef
from specproof.contracts.llm_io import RequirementDraft
from specproof.ingest.locate import locate
from specproof.ingest.models import PageData, Paragraph
from specproof.ingest.normalize import numbers_in
from specproof.spec_reader.overrides import EffectiveText

MAX_QUOTE = 600


def _num(x: float) -> str:
    return numbers_in(repr(abs(float(x))))[0]


def numbers_ok(draft: RequirementDraft) -> bool:
    """Every number in value_text, value and value_max appears in the quote (sign ignored)."""
    have = {n.lstrip("-") for n in numbers_in(draft.quote)}
    want = [n.lstrip("-") for n in numbers_in(draft.value_text or "")]
    want += [_num(v) for v in (draft.value, draft.value_max) if v is not None]
    return all(n in have for n in want)


def find_in_effective(eff: EffectiveText, quote: str) -> tuple[int, int] | None:
    """Whitespace- and case-insensitive position of `quote` in the effective text."""
    words = quote.split()
    if not words:
        return None
    pattern = r"\s*".join(re.escape(w) for w in words)
    m = re.search(pattern, eff.text, flags=re.I)
    return (m.start(), m.end()) if m else None


def locate_quote(
    draft_quote: str,
    para: Paragraph,
    eff: EffectiveText,
    pages: list[PageData],
    doc: DocumentInfo,
) -> SourceRef | None:
    """SourceRef for a draft quote, located inside the paragraph's page span; else None."""
    if para.page_start is None:
        return None
    span = (para.page_start, para.page_end or para.page_start)
    candidates: list[str] = []
    pos = find_in_effective(eff, draft_quote)
    if pos is not None and eff.applied:
        s, e = eff.original_span(*pos)
        original = eff.original[s:e].strip()
        if original and len(original) <= MAX_QUOTE:
            candidates.append(original)
    candidates.append(draft_quote)
    for cand in candidates:
        res = locate(pages, cand, page_hint=span[0], span=span)
        if res is None or not span[0] <= res.page <= span[1]:
            continue
        quote = res.page_quote[:MAX_QUOTE]
        return SourceRef(
            doc_id=doc.doc_id,
            file_name=doc.file_name,
            page=None if any(p.virtual for p in pages) else res.page,
            paragraph_id=para.paragraph_id,
            quote=quote,
            bbox=res.bbox,
            match_score=res.score,
            url=doc.url,
            doc_revision=doc.revision,
        )
    return None
