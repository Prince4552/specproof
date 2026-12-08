"""Verify attribute drafts against the page (ARCHITECTURE §3.2 step 5, §4.1, §4.5).

A draft becomes a `ProductAttribute` only when:
- its quote is located on the stated page (or another page the model was shown) by the locator;
  the stored quote is the locator's verbatim `page_quote`;
- every number it claims (value, value_max) appears in the located text;
- a `variant_label` is printed on the page and, inside a table, in the heading of the column
  whose x-range holds the value.
The qualifier is re-read from the located text (and table headings): a printed "typical",
"nominal" or "up to" always wins over the model. Conditions whose numbers are not printed
with the value are dropped. Failures discard the draft with a logged reason.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Literal

from specproof.check import _compat
from specproof.check.context import DocContext
from specproof.check.identity import looks_like_variant
from specproof.contracts import Condition, ProductAttribute, Qualifier, Requirement
from specproof.contracts.llm_io import AttributeDraft
from specproof.ingest.locate import LocateResult, find_bounded, words_in_box
from specproof.ingest.models import PageData, Table, Word
from specproof.ingest.normalize import normalize_text, numbers_in, numbers_present
from specproof.ingest.tables import column_for_x

log = logging.getLogger(__name__)

UnitSource = Literal["explicit", "header", "none"]
TABLE_ROW_SCORE = 92.0  # quote rebuilt from a table row: lowest accepted locator score
_TYPICAL = re.compile(r"\btyp(?:ical|ically|\.)?(?=\W|$)")
_NOMINAL = re.compile(r"\bnom(?:inal|\.)?(?=\W|$)")
_UP_TO = re.compile(r"\bup to\b")
_RANGE = re.compile(r"\d\s*(?:-|–|to)\s*\d")


@dataclass
class Verified:
    attr: ProductAttribute
    unit_source: UnitSource
    page: int


@dataclass
class Rejected:
    req_id: str
    page: int | None
    reason: str


def num_str(v: float) -> str:
    """Canonical number string, matching `numbers_in` ('65000.0' -> '65000')."""
    got = numbers_in(f"{v:.6f}")
    return got[0] if got else str(v)


def _center(w: Word) -> tuple[float, float]:
    return (w.x0 + w.x1) / 2, (w.y0 + w.y1) / 2


def _inside(pt: tuple[float, float], box: list[float]) -> bool:
    return box[0] - 1 <= pt[0] <= box[2] + 1 and box[1] - 1 <= pt[1] <= box[3] + 1


def _value_words(page: PageData, loc: LocateResult, value: float | None) -> list[Word]:
    """Page words inside the located box that carry the value (else the last word)."""
    if loc.bbox is None or not page.words:
        return []
    words = [w for w in page.words if _inside(_center(w), loc.bbox)]
    if value is not None:
        want = num_str(value)
        hits = [w for w in words if want in numbers_in(w.text)]
        if hits:
            return hits
    return words[-1:]


@dataclass
class TableHit:
    table: Table
    col: int | None
    header: str
    row_label: str
    cell_text: str = ""


def _table_hit(ctx: DocContext, page: int, word: Word | None) -> TableHit | None:
    if word is None:
        return None
    pt = _center(word)
    for t in ctx.tables.get(page, []):
        if not _inside(pt, t.bbox):
            continue
        col = column_for_x(t, pt[0])
        header = t.header[col] if col is not None and col < len(t.header) else ""
        row_label = cell_text = ""
        for row in t.rows:
            boxes = [c.bbox for c in row if c.bbox]
            if any(b[1] - 1 <= pt[1] <= b[3] + 1 for b in boxes):
                row_label = row[0].text if row else ""
                if col is not None and col < len(row):
                    cell_text = row[col].text
                break
        return TableHit(t, col, header, row_label, cell_text)
    return None


def _has(text: str, needle: str) -> bool:
    n = normalize_text(needle)
    return bool(n) and find_bounded(text, n) >= 0


def read_qualifier(text: str, model_q: Qualifier) -> Qualifier:
    """Qualifier from printed words; the model's guess only fills in when nothing is printed."""
    t = normalize_text(text)
    if _TYPICAL.search(t):
        return Qualifier.TYPICAL
    if _NOMINAL.search(t):
        return Qualifier.NOMINAL
    if _UP_TO.search(t):
        return Qualifier.UP_TO
    # Code decides: a model's "typical"/"nominal"/"up to" counts only when printed.
    if model_q in (Qualifier.TYPICAL, Qualifier.NOMINAL, Qualifier.UP_TO):
        return Qualifier.UNSPECIFIED
    return model_q


_LOAD_PCT = re.compile(
    r"\bat\s+(\d{1,3}(?:\.\d+)?)\s*(?:%|percent)\s*(?:of\s+)?(?:rated\s+)?load\b"
)
_FULL_LOAD = re.compile(r"\b(?:at\s+)?full\s+load\b")


def printed_conditions(text: str) -> list[Condition]:
    """Load conditions printed with the value ("at 50% load", "at full load"), read by code."""
    t = text.lower()
    m = _LOAD_PCT.search(t)
    if m:
        v = float(m.group(1))
        return [Condition(key="load_pct", op="eq", value=v, unit="percent", text=m.group(0))]
    m = _FULL_LOAD.search(t)
    if m:
        return [Condition(key="load_pct", op="eq", value=100.0, unit="percent", text=m.group(0))]
    return []


def _conditions(draft: AttributeDraft, context_text: str) -> list[Condition]:
    have = set(numbers_in(context_text))
    out: list[Condition] = []
    for c in draft.conditions:
        nums = [num_str(v) for v in (c.value, c.value_max) if v is not None]
        if not nums or not all(n in have for n in nums):
            log.info("condition %s dropped: its numbers are not printed with the value", c.key)
            continue
        out.append(
            Condition(
                key=c.key, op=c.op, value=c.value, value_max=c.value_max, unit=c.unit, text=c.text
            )
        )
    if not any(c.key == "load_pct" for c in out):
        out += printed_conditions(context_text)
    return out


def verify_draft(
    draft: AttributeDraft,
    req: Requirement,
    ctx: DocContext,
    *,
    shown_pages: list[int] | None = None,
    no_quote_verification: bool = False,
) -> Verified | Rejected:
    """Turn one draft into a verified attribute, or say why not.

    If the quote is not located (or points at the wrong table column), a table row whose label
    shares a word with the quote and whose cell in the draft's variant column holds the value
    is tried (every number in the model's quote must be in that row); its quote is rebuilt from
    the page's own words (match_score 92).
    """
    if not draft.found or not draft.quote:
        return Rejected(draft.req_id, draft.page, "no quote")
    loc = ctx.locate(draft.quote, draft.page, shown_pages)
    if loc is None and no_quote_verification:
        return _unverified(draft, req, ctx)
    first: Verified | Rejected = (
        _check(draft, req, ctx, loc)
        if loc is not None
        else Rejected(draft.req_id, draft.page, "quote not located on the page")
    )
    if isinstance(first, Verified):
        return first
    cell = table_locate(draft, ctx, shown_pages)
    if cell is not None:
        second = _check(draft, req, ctx, cell)
        if isinstance(second, Verified):
            log.info("draft for %s verified from a table row on page %d", draft.req_id, cell.page)
            return second
    return first


def table_locate(
    draft: AttributeDraft, ctx: DocContext, shown_pages: list[int] | None = None
) -> LocateResult | None:
    """Locate a table value by row label words + value (+ variant column), from page words."""
    if draft.value is None:
        return None
    want = num_str(draft.value)
    qwords = {w for w in re.findall(r"[a-z]{3,}", normalize_text(draft.quote or ""))}
    label = (draft.variant_label or "").strip() or None
    order = [p for p in [draft.page, *(shown_pages or [])] if p is not None and p in ctx.pages]
    best: tuple[int, LocateResult] | None = None
    for pno in dict.fromkeys(order):
        page = ctx.pages[pno]
        for t in ctx.tables.get(pno, []):
            for row in t.rows:
                if not row or row[0].bbox is None:
                    continue
                overlap = len(qwords & set(re.findall(r"[a-z]{3,}", normalize_text(row[0].text))))
                if overlap == 0:
                    continue
                for ci, cell in enumerate(row[1:], start=1):
                    if cell.bbox is None or want not in numbers_in(cell.text):
                        continue
                    head = t.header[ci] if ci < len(t.header) else ""
                    if label and not _has(normalize_text(head), label):
                        continue
                    box = [
                        row[0].bbox[0],
                        min(row[0].bbox[1], cell.bbox[1]),
                        cell.bbox[2],
                        max(row[0].bbox[3], cell.bbox[3]),
                    ]
                    text = words_in_box(page, box)
                    if not text or not numbers_present(draft.quote or "", text):
                        continue
                    loc = LocateResult(pno, TABLE_ROW_SCORE, box, normalize_text(text), (), text)
                    if best is None or overlap > best[0]:
                        best = (overlap, loc)
    return best[1] if best else None


def _check(
    draft: AttributeDraft, req: Requirement, ctx: DocContext, loc: LocateResult
) -> Verified | Rejected:
    page = ctx.pages[loc.page]
    located = loc.page_quote or loc.matched_text
    label = (draft.variant_label or "").strip() or None
    hits = [_table_hit(ctx, loc.page, w) for w in _value_words(page, loc, draft.value)]
    hit = next(
        (h for h in hits if h and label and _has(normalize_text(h.header), label)),
        hits[0] if hits else None,
    )
    context_text = " ".join([located, hit.header, hit.row_label] if hit else [located])
    # Values must be printed in the located quote or the cell that holds them. Headings and
    # row labels give only the unit, variant and conditions: a model number like "SYN-500"
    # or a condition like "at 50% load" must never pass as the value (CLAUDE.md rule 1).
    value_text = " ".join([located, hit.cell_text] if hit else [located])
    have_nums = set(numbers_in(value_text))
    if (
        draft.value is not None
        and draft.value_max is not None
        and num_str(draft.value) in have_nums
        and num_str(draft.value_max) not in have_nums
        and not _RANGE.search(value_text)
    ):
        # The page prints one value and no range; an unprinted range end (often the spec's
        # own limit copied by the model) is dropped, never trusted.
        log.info("range end %s for %s not printed; dropped", draft.value_max, draft.req_id)
        draft = draft.model_copy(update={"value_max": None})
    for v in (draft.value, draft.value_max):
        if v is not None and num_str(v) not in have_nums:
            return Rejected(draft.req_id, loc.page, f"number {num_str(v)} not in the located text")
    norm_located = normalize_text(located)
    norm_context = normalize_text(context_text)
    conflict = ctx.vocab.opposing_conflict(
        f"{req.parameter.replace('_', ' ')} {req.text}", context_text
    )
    if conflict is not None:  # e.g. an "Input voltage" row offered for the output voltage
        return Rejected(draft.req_id, loc.page, conflict)
    if label is not None and not _has(ctx.norm_page_text(loc.page), label):
        return Rejected(draft.req_id, loc.page, f"variant label {label!r} not on the page")
    multi_variant_table = (
        hit is not None and sum(1 for h in hit.table.header[1:] if h and looks_like_variant(h)) >= 2
    )
    if hit is not None and multi_variant_table and hit.col not in (None, 0):
        if label is not None and not _has(normalize_text(hit.header), label):
            return Rejected(
                draft.req_id,
                loc.page,
                f"value is in column {hit.header!r}, not variant {label!r}",
            )
        if label is None and looks_like_variant(hit.header):
            label = hit.header  # verbatim column heading printed on the page
    unit_source: UnitSource = "none"
    unit = draft.unit
    if unit and _has(norm_located, unit):
        unit_source = "explicit"
    elif unit and _has(norm_context, unit):
        unit_source = "header"
    elif unit:
        log.info("unit %r for %s not printed with the value; dropped", unit, draft.req_id)
        unit = None
    if draft.value_text and _has(norm_context, draft.value_text):
        text = draft.value_text
    elif hit is not None and hit.col not in (None, 0) and hit.cell_text:
        text = hit.cell_text  # the table cell that holds the value, verbatim
    else:
        text = located
    qualifier = read_qualifier(context_text, draft.qualifier)
    kind = _kind_hint(req, ctx)
    quantity = _compat.make_quantity(
        text=text,
        value=draft.value,
        value_max=draft.value_max,
        unit=unit,
        qualifier=qualifier,
        kind_hint=kind,
    )
    attr = ProductAttribute(
        parameter=req.parameter,
        value=quantity,
        conditions=_conditions(draft, context_text),
        variant_label=label,
        source=ctx.ref(loc),
        extraction_confidence=round(min(1.0, loc.score / 100.0), 4),
    )
    return Verified(attr=attr, unit_source=unit_source, page=loc.page)


def _kind_hint(req: Requirement, ctx: DocContext) -> str | None:
    if req.target is not None and req.target.kind.value != "other":
        return req.target.kind.value
    entry = ctx.vocab.get(req.parameter)
    return entry.kind.value if entry else None


def _unverified(draft: AttributeDraft, req: Requirement, ctx: DocContext) -> Verified:
    """Ablation `no_quote_verification`: keep the model's text with match_score 0."""
    from specproof.contracts import SourceRef

    quantity = _compat.make_quantity(
        text=draft.value_text or draft.quote or "",
        value=draft.value,
        value_max=draft.value_max,
        unit=draft.unit,
        qualifier=draft.qualifier,
        kind_hint=_kind_hint(req, ctx),
    )
    page = draft.page if draft.page in ctx.pages else None
    src = SourceRef(
        doc_id=ctx.info.doc_id,
        file_name=ctx.info.file_name,
        page=page,
        quote=(draft.quote or "")[:600] or "(unverified)",
        bbox=None,
        match_score=0.0,
        url=ctx.info.url,
        doc_revision=ctx.info.revision,
    )
    attr = ProductAttribute(
        parameter=req.parameter,
        value=quantity,
        conditions=[
            Condition(
                key=c.key, op=c.op, value=c.value, value_max=c.value_max, unit=c.unit, text=c.text
            )
            for c in draft.conditions
        ],
        variant_label=draft.variant_label,
        source=src,
        extraction_confidence=0.0,
    )
    return Verified(attr=attr, unit_source="explicit" if draft.unit else "none", page=page or 0)
