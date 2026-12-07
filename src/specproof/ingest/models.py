"""Internal ingest models (not contracts): pages, words, paragraphs, tables."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Word(_M):
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    block: int
    line: int


class Block(_M):
    text: str
    bbox: list[float]


class PageData(_M):
    """One page. DOCX documents become a single virtual page with `virtual=True`."""

    page: int = Field(ge=1)
    width: float = 0.0
    height: float = 0.0
    text: str
    words: list[Word] = Field(default_factory=list)
    blocks: list[Block] = Field(default_factory=list)
    needs_ocr: bool = False
    virtual: bool = False


class Bracket(_M):
    """A top-level bracketed option group in a guide spec, e.g. '[480Y/277][208Y/120]'."""

    text: str
    start: int
    end: int
    options: list[str]


class Paragraph(_M):
    paragraph_id: str
    part: int | None
    title: str
    text: str
    page_start: int | None
    page_end: int | None
    brackets: list[Bracket] = Field(default_factory=list)


class SpecMeta(_M):
    section: str | None = None
    title: str | None = None
    notes_stripped: int = 0


class TableCell(_M):
    text: str
    bbox: list[float] | None = None


class Table(_M):
    page: int
    index: int
    bbox: list[float]
    header: list[str]
    rows: list[list[TableCell]]
    col_ranges: list[list[float]]

    def serialized_rows(self) -> list[str]:
        """Rows as 'header: value | header: value' strings for retrieval."""
        out = []
        for row in self.rows:
            parts = []
            for i, cell in enumerate(row):
                head = self.header[i] if i < len(self.header) else f"col{i + 1}"
                if cell.text:
                    parts.append(f"{head}: {cell.text}" if head else cell.text)
            if parts:
                out.append(" | ".join(parts))
        return out
