"""The ingested submittal as SubmittalCheck sees it: pages, tables, flags and helpers."""

from __future__ import annotations

from dataclasses import dataclass, field

from specproof.contracts import DocumentInfo, SecurityFlag, SourceRef
from specproof.ingest.locate import LocateResult, locate_on_page
from specproof.ingest.models import PageData, Table
from specproof.ingest.normalize import normalize_text
from specproof.llm import DocBlock
from specproof.vocab import Vocab, load_vocab

MAX_DOC_CHARS = 35_000  # ~10k tokens of page text per call


@dataclass
class DocContext:
    info: DocumentInfo
    pages: dict[int, PageData]
    tables: dict[int, list[Table]] = field(default_factory=dict)
    flags: list[SecurityFlag] = field(default_factory=list)
    vocab: Vocab = field(default_factory=load_vocab)

    @property
    def page_numbers(self) -> list[int]:
        return sorted(self.pages)

    def norm_page_text(self, page: int) -> str:
        p = self.pages.get(page)
        return normalize_text(p.text) if p else ""

    def flagged_pages(self) -> set[int]:
        return {f.source.page for f in self.flags if f.source and f.source.page is not None}

    def table_pages(self) -> set[int]:
        return {p for p, ts in self.tables.items() if ts}

    def blocks(self, pages: list[int], max_chars: int = MAX_DOC_CHARS) -> list[DocBlock]:
        """Page texts as document blocks, in the given order, within a character budget."""
        out: list[DocBlock] = []
        used = 0
        for no in pages:
            p = self.pages.get(no)
            if p is None or not p.text.strip():
                continue
            text = p.text
            if out and used + len(text) > max_chars:
                break
            out.append(DocBlock(doc_id=self.info.doc_id, page=None if p.virtual else no, text=text))
            used += len(text)
        return out

    def locate(
        self, quote: str, page: int | None, others: list[int] | None = None
    ) -> LocateResult | None:
        """Locate a quote on the stated page first, then on `others` (pages the model saw)."""
        order: list[int] = []
        if page is not None and page in self.pages:
            order.append(page)
        order += [p for p in (others or []) if p in self.pages and p not in order]
        for no in order:
            loc = locate_on_page(self.pages[no], quote)
            if loc is not None:
                return loc
        return None

    def ref(self, loc: LocateResult) -> SourceRef:
        """SourceRef from a located quote (verbatim page words, never the model's text)."""
        virtual = self.pages[loc.page].virtual
        return SourceRef(
            doc_id=self.info.doc_id,
            file_name=self.info.file_name,
            page=None if virtual else loc.page,
            quote=(loc.page_quote or loc.matched_text)[:600],
            bbox=loc.bbox,
            match_score=loc.score,
            url=self.info.url,
            doc_revision=self.info.revision,
        )


def match_req_id(given: str, wanted: list[str]) -> str | None:
    """The requested req_id a model meant: exact, else the single id that contains (or is
    contained in) the given one after trimming spaces. Ambiguous or unknown -> None."""
    g = "".join(given.split())
    if g in wanted:
        return g
    hits = [w for w in wanted if g and (g in w or w in g)]
    return hits[0] if len(hits) == 1 else None
