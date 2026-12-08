"""Missing-evidence logic (ARCHITECTURE §3.2 step 8, §4.6).

With no verified evidence for a requirement, scan every page for its vocabulary terms and its
unit. Nothing found -> `missing`, confidence from `missing_confidence(text_coverage, salience)`.
Something found -> the pipeline re-extracts once from those pages; if that still yields no
verified evidence the finding is `needs_review` (something relevant exists but is unproven).
"""

from __future__ import annotations

import re

from specproof.check.context import DocContext
from specproof.contracts import Requirement
from specproof.ingest.locate import find_bounded
from specproof.ingest.normalize import normalize_text

MAX_RESCAN_PAGES = 2
_GENERIC_UNITS = {"v", "a", "w", "%", "m", "s", "h", "c", "f", "k"}


def scan_terms(req: Requirement, ctx: DocContext) -> list[str]:
    """Phrases that would show the document addresses the requirement's parameter."""
    terms: list[str] = []
    for t in ctx.vocab.terms(req.parameter):
        n = normalize_text(t)
        if len(n) >= 3 and n not in terms:
            terms.append(n)
    return terms


def _unit_pattern(req: Requirement) -> re.Pattern[str] | None:
    unit = normalize_text(req.target.unit) if req.target and req.target.unit else ""
    if not unit or unit in _GENERIC_UNITS:
        return None
    return re.compile(r"\d\s*" + re.escape(unit) + r"(?![a-z0-9])")


def scan_pages(req: Requirement, ctx: DocContext) -> list[int]:
    """Pages mentioning the parameter (vocab terms) or a number with the required unit."""
    terms = scan_terms(req, ctx)
    unit_re = _unit_pattern(req)
    hits: list[int] = []
    for no in ctx.page_numbers:
        text = ctx.norm_page_text(no)
        if not text:
            continue
        if any(find_bounded(text, t) >= 0 for t in terms) or (unit_re and unit_re.search(text)):
            hits.append(no)
    return hits


def text_coverage(ctx: DocContext) -> float:
    """Share of pages with extractable text."""
    pages = list(ctx.pages.values())
    if not pages:
        return 0.0
    good = sum(1 for p in pages if p.text.strip() and not p.needs_ocr)
    return good / len(pages)


def salience(req: Requirement, ctx: DocContext) -> str:
    """How often datasheets state the parameter: high / medium / low (medium if unknown)."""
    entry = ctx.vocab.get(req.parameter)
    return entry.salience if entry else "medium"
