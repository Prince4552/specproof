"""Quote locator (ARCHITECTURE §4.1).

Normalize page words and the quote, try an exact (word-bounded) match first, then rapidfuzz
`partial_ratio_alignment`, map character offsets back to words and union their boxes.
Quotes under 20 characters must match exactly; longer ones need a score ≥ 92. Every number in
the quote (with its sign) must appear in the matched text, and a fuzzy match must keep the same
polarity words (not/no/without/min/max/…), so a match can never reverse the page's meaning.
`LocateResult.page_quote` is rebuilt from the page's own words: callers store that, never the
caller's text, as `SourceRef.quote`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from specproof.ingest.models import PageData, Word
from specproof.ingest.normalize import normalize_text, numbers_present

MIN_FUZZY_LEN = 20
MIN_SCORE = 92.0
POLARITY_WORDS = frozenset(
    {
        "not", "no", "non", "without", "except", "excluding", "never", "neither", "nor",
        "min", "max", "minimum", "maximum", "least", "most", "less", "more", "greater", "fewer",
        "above", "below", "under", "over", "exceed", "exceeds", "exceeding", "shall", "may",
        "must", "should", "only", "typical", "nominal", "approximately", "up",
    }
)  # fmt: skip
_POLARITY_SYMBOLS = (">=", "<=", "<", ">", "+/-")
_TOKEN = re.compile(r"[a-z]+")


@dataclass(frozen=True)
class LocateResult:
    page: int
    score: float
    bbox: list[float] | None
    matched_text: str
    word_indices: tuple[int, ...]
    page_quote: str  # verbatim page words for the match


@dataclass
class _PageIndex:
    text: str
    char_word: list[int]  # word index for every char of `text` (-1 for joining spaces)


def polarity(text: str) -> tuple[frozenset[str], tuple[bool, ...]]:
    norm = normalize_text(text)
    words = frozenset(w for w in _TOKEN.findall(norm) if w in POLARITY_WORDS)
    symbols = tuple(s in norm for s in _POLARITY_SYMBOLS)
    return words, symbols


def same_polarity(quote: str, matched: str) -> bool:
    return polarity(quote) == polarity(matched)


def _words_for(page: PageData) -> list[Word]:
    if page.words:
        return sorted(page.words, key=lambda w: (w.block, w.line, w.x0))
    # Virtual (DOCX) or text-only page: tokens without boxes, one "line" per text line.
    out: list[Word] = []
    for ln_no, line in enumerate(page.text.splitlines()):
        for tok in line.split():
            out.append(Word(text=tok, x0=0, y0=0, x1=0, y1=0, block=0, line=ln_no))
    return out


def _index(words: list[Word], *, keep_hyphen: bool = False) -> _PageIndex:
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
        if hyphen_join and not keep_hyphen:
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
    sel = [words[i] for i in idx if words[i].x1 > words[i].x0]
    if not sel:
        return None
    return [
        min(w.x0 for w in sel),
        min(w.y0 for w in sel),
        max(w.x1 for w in sel),
        max(w.y1 for w in sel),
    ]


def _result(
    page: PageData, words: list[Word], index: _PageIndex, start: int, end: int, score: float
) -> LocateResult:
    idx = sorted({w for w in index.char_word[start:end] if w >= 0})
    page_quote = " ".join(words[i].text for i in idx)
    return LocateResult(
        page=page.page,
        score=score,
        bbox=None if page.virtual else _bbox(words, idx),
        matched_text=index.text[start:end],
        word_indices=tuple(idx),
        page_quote=page_quote,
    )


def locate_on_page(page: PageData, quote: str) -> LocateResult | None:
    """Locate `quote` on one page, or return None."""
    q = normalize_text(quote)
    if not q:
        return None
    words = _words_for(page)
    if not words:
        return None
    indexes = [_index(words), _index(words, keep_hyphen=True)]
    for index in indexes:
        pos = find_bounded(index.text, q)
        if pos >= 0:
            return _result(page, words, index, pos, pos + len(q), 100.0)
    if len(q) < MIN_FUZZY_LEN:
        return None
    index = indexes[0]
    al = fuzz.partial_ratio_alignment(q, index.text, score_cutoff=MIN_SCORE)
    if al is None:
        return None
    matched = index.text[al.dest_start : al.dest_end]
    if not numbers_present(quote, matched) or not same_polarity(quote, matched):
        return None
    return _result(page, words, index, al.dest_start, al.dest_end, round(al.score, 2))


def locate(
    pages: list[PageData],
    quote: str,
    page_hint: int | None = None,
    span: tuple[int, int] | None = None,
) -> LocateResult | None:
    """Best location across pages; the hinted page is tried first, then the span (or all)."""
    by_no = {p.page: p for p in pages}
    order: list[int] = []
    if page_hint is not None and page_hint in by_no:
        order.append(page_hint)
    seen = set(order)
    for p in pages:
        if p.page in seen or (span is not None and not span[0] <= p.page <= span[1]):
            continue
        order.append(p.page)
        seen.add(p.page)
    best: LocateResult | None = None
    for no in order:
        r = locate_on_page(by_no[no], quote)
        if r is not None and (best is None or r.score > best.score):
            best = r
            if r.score >= 100.0:
                break
    return best


def words_in_box(page: PageData, bbox: list[float]) -> str:
    """Page words whose centers fall inside `bbox`, in reading order."""
    x0, y0, x1, y1 = bbox
    sel = [
        w
        for w in _words_for(page)
        if x0 <= (w.x0 + w.x1) / 2 <= x1 and y0 <= (w.y0 + w.y1) / 2 <= y1
    ]
    return " ".join(w.text for w in sel)
