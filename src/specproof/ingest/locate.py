"""Quote locator (ARCHITECTURE §4.1).

Normalize page words and the quote, try an exact match first, then rapidfuzz
`partial_ratio_alignment`, map character offsets back to words and union their boxes.
Quotes under 20 characters must match exactly; longer ones need a score ≥ 92. Every number in
the quote must appear in the matched text.
"""

from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from specproof.ingest.models import PageData, Word
from specproof.ingest.normalize import normalize_text, numbers_present

MIN_FUZZY_LEN = 20
MIN_SCORE = 92.0


@dataclass(frozen=True)
class LocateResult:
    page: int
    score: float
    bbox: list[float] | None
    matched_text: str
    word_indices: tuple[int, ...]


@dataclass
class _PageIndex:
    text: str
    char_word: list[int]  # word index for every char of `text` (-1 for joining spaces)


def _ordered_words(page: PageData) -> list[Word]:
    return sorted(page.words, key=lambda w: (w.block, w.line, w.x0))


def _index(words: list[Word]) -> _PageIndex:
    parts: list[str] = []
    char_word: list[int] = []
    for i, w in enumerate(words):
        token = normalize_text(w.text)
        if not token:
            continue
        nxt = words[i + 1] if i + 1 < len(words) else None
        line_end = nxt is None or (nxt.block, nxt.line) != (w.block, w.line)
        hyphen_join = (
            line_end
            and token.endswith("-")
            and len(token) > 1
            and token[-2].isalpha()
            and nxt is not None
            and nxt.text[:1].islower()
        )
        if hyphen_join:
            token = token[:-1]
        parts.append(token)
        char_word.extend([i] * len(token))
        if not hyphen_join:
            parts.append(" ")
            char_word.append(-1)
    return _PageIndex("".join(parts), char_word)


def find_bounded(hay: str, needle: str) -> int:
    """First occurrence of `needle` not glued to letters/digits on either side, or -1."""
    start = 0
    while True:
        pos = hay.find(needle, start)
        if pos < 0:
            return -1
        before = hay[pos - 1] if pos > 0 else " "
        after = hay[pos + len(needle)] if pos + len(needle) < len(hay) else " "
        ok_before = not (needle[0].isalnum() and before.isalnum())
        ok_after = not (needle[-1].isalnum() and after.isalnum())
        if ok_before and ok_after:
            return pos
        start = pos + 1


def _bbox(words: list[Word], idx: list[int]) -> list[float] | None:
    sel = [words[i] for i in idx]
    if not sel:
        return None
    return [
        min(w.x0 for w in sel),
        min(w.y0 for w in sel),
        max(w.x1 for w in sel),
        max(w.y1 for w in sel),
    ]


def locate_on_page(page: PageData, quote: str) -> LocateResult | None:
    """Locate `quote` on one page, or return None."""
    q = normalize_text(quote)
    if not q:
        return None
    if page.virtual or not page.words:
        hay = normalize_text(page.text)
        pos = find_bounded(hay, q)
        if pos >= 0:
            return LocateResult(page.page, 100.0, None, hay[pos : pos + len(q)], ())
        if len(q) < MIN_FUZZY_LEN:
            return None
        al = fuzz.partial_ratio_alignment(q, hay, score_cutoff=MIN_SCORE)
        if al is None:
            return None
        matched = hay[al.dest_start : al.dest_end]
        if not numbers_present(quote, matched):
            return None
        return LocateResult(page.page, round(al.score, 2), None, matched, ())
    words = _ordered_words(page)
    index = _index(words)
    pos = find_bounded(index.text, q)
    if pos >= 0:
        start, end, score = pos, pos + len(q), 100.0
    else:
        if len(q) < MIN_FUZZY_LEN:
            return None
        al = fuzz.partial_ratio_alignment(q, index.text, score_cutoff=MIN_SCORE)
        if al is None:
            return None
        start, end, score = al.dest_start, al.dest_end, round(al.score, 2)
    matched = index.text[start:end]
    if not numbers_present(quote, matched):
        return None
    idx = sorted({w for w in index.char_word[start:end] if w >= 0})
    return LocateResult(page.page, score, _bbox(words, idx), matched, tuple(idx))


def locate(
    pages: list[PageData],
    quote: str,
    page_hint: int | None = None,
    span: tuple[int, int] | None = None,
) -> LocateResult | None:
    """Best location across pages; the hinted page is tried first, then the span, then all."""
    order: list[PageData] = []
    by_no = {p.page: p for p in pages}
    if page_hint is not None and page_hint in by_no:
        order.append(by_no[page_hint])
    if span is not None:
        order += [p for p in pages if span[0] <= p.page <= span[1] and p not in order]
    else:
        order += [p for p in pages if p not in order]
    best: LocateResult | None = None
    for p in order:
        r = locate_on_page(p, quote)
        if r is not None and (best is None or r.score > best.score):
            best = r
            if r.score >= 100.0:
                break
    return best
