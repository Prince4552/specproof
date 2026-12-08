"""BM25 retrieval over page text blocks and serialized table rows (ARCHITECTURE §3.2 step 3).

Chunks are page blocks plus table rows ("header: value | header: value"). A requirement's query
is its vocabulary terms (`load_vocab().terms(parameter)`) plus keywords from its text and spec
quote. Pages are ranked by their best chunk. Requirements whose top pages overlap are batched
into one extraction call (at most `max_per_batch` requirements and `max_pages` pages each).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from rank_bm25 import BM25Plus  # type: ignore[import-untyped]

from specproof.contracts import Requirement
from specproof.ingest.models import PageData, Table
from specproof.ingest.normalize import normalize_text
from specproof.vocab import Vocab, load_vocab

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
STOPWORDS = frozenset(
    """
    a an and are as at be by for from in into is it of on or per shall should the this to
    with without must may will each all any not than that which be been being have has
    provide provided furnish equipment unit units system
    """.split()  # noqa: SIM905
)


def tokenize(text: str) -> list[str]:
    """Lowercase word and number tokens (stopwords kept: BM25 down-weights them)."""
    return _TOKEN.findall(normalize_text(text))


def keywords(text: str) -> list[str]:
    """Content tokens of a requirement: tokens minus stopwords and 1-letter tokens."""
    return [t for t in tokenize(text) if t not in STOPWORDS and len(t) > 1]


@dataclass(frozen=True)
class Chunk:
    page: int
    kind: str  # "block" | "row"
    text: str


@dataclass
class Batch:
    """Requirements sent together to one extraction call, with the pages they share."""

    req_ids: list[str]
    pages: list[int]
    table_pages: list[int] = field(default_factory=list)


def build_chunks(pages: Sequence[PageData], tables: Sequence[Table]) -> list[Chunk]:
    """Page text blocks (or text lines for pages without blocks) plus table rows."""
    chunks: list[Chunk] = []
    for p in pages:
        if p.blocks:
            chunks.extend(Chunk(p.page, "block", b.text) for b in p.blocks if b.text.strip())
        else:
            chunks.extend(Chunk(p.page, "block", ln) for ln in p.text.splitlines() if ln.strip())
    for t in tables:
        head = " ".join(h for h in t.header if h)
        for row in t.serialized_rows():
            chunks.append(Chunk(t.page, "row", f"{head} {row}"))
    return chunks


class PageRetriever:
    """BM25 over the chunks of one document."""

    def __init__(
        self, pages: Sequence[PageData], tables: Sequence[Table], vocab: Vocab | None = None
    ) -> None:
        self.vocab = vocab or load_vocab()
        self.pages = [p.page for p in pages]
        self.chunks = build_chunks(pages, tables)
        self._bm25 = (
            BM25Plus([tokenize(c.text) or ["_"] for c in self.chunks]) if self.chunks else None
        )

    def query(self, req: Requirement) -> list[str]:
        """Vocabulary terms (weighted twice) plus keywords from the requirement and its quote."""
        terms: list[str] = []
        for term in self.vocab.terms(req.parameter):
            terms.extend(keywords(term) * 2)
        terms.extend(keywords(req.text))
        terms.extend(keywords(req.source.quote))
        if req.target and req.target.unit:
            terms.extend(keywords(req.target.unit))
        for v in req.allowed_values:
            terms.extend(keywords(v))
        return terms

    def page_scores(self, terms: list[str]) -> dict[int, float]:
        """Best chunk score per page (0 when a page has no matching chunk)."""
        if self._bm25 is None or not terms:
            return {}
        raw = self._bm25.get_scores(terms)
        # BM25+ gives every chunk delta x idf per query term; subtract that floor.
        floor = sum(float(self._bm25.idf.get(q, 0.0)) * self._bm25.delta for q in terms)
        out: dict[int, float] = {}
        for chunk, s in zip(self.chunks, raw, strict=True):
            gain = float(s) - floor
            if gain > 1e-9:
                out[chunk.page] = max(out.get(chunk.page, 0.0), gain)
        return out

    def top_pages(self, req: Requirement, k: int = 2) -> list[int]:
        """Up to `k` pages with matching text, best first (page number breaks ties)."""
        scores = self.page_scores(self.query(req))
        ranked = sorted(scores, key=lambda p: (-scores[p], p))
        return ranked[:k]


def batch_requirements(
    hits: dict[str, list[int]],
    *,
    table_pages: set[int] | None = None,
    max_per_batch: int = 12,
    max_pages: int = 4,
) -> list[Batch]:
    """Group requirements that share pages. Requirements with no hit pages are left out.

    Greedy and deterministic: requirements are visited in the given order; each joins the first
    batch whose page union stays within `max_pages` and whose size stays under `max_per_batch`,
    preferring batches that already contain one of its pages.
    """
    batches: list[Batch] = []
    for rid, pages in hits.items():
        if not pages:
            continue
        best: Batch | None = None
        for b in batches:
            if len(b.req_ids) >= max_per_batch:
                continue
            union = set(b.pages) | set(pages)
            if len(union) > max_pages:
                continue
            if set(b.pages) & set(pages):
                best = b
                break
            if best is None:
                best = b
        if best is None:
            best = Batch(req_ids=[], pages=[])
            batches.append(best)
        best.req_ids.append(rid)
        for p in pages:
            if p not in best.pages:
                best.pages.append(p)
    tp = table_pages or set()
    for b in batches:
        b.pages.sort()
        b.table_pages = [p for p in b.pages if p in tp]
    return batches
