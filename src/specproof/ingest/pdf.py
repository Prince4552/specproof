"""PDF parsing with PyMuPDF: per-page words with boxes, blocks, text and an OCR hint."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from specproof.errors import ParseFailedError
from specproof.ingest.models import Block, PageData, Word

MIN_TEXT_CHARS = 50


def open_pdf(source: Path | bytes) -> pymupdf.Document:
    try:
        if isinstance(source, bytes):
            return pymupdf.open(stream=source, filetype="pdf")
        return pymupdf.open(str(source))
    except (RuntimeError, ValueError, pymupdf.FileDataError) as exc:  # type: ignore[attr-defined]
        raise ParseFailedError(f"cannot open PDF: {exc}") from exc


def parse_pdf(source: Path | bytes) -> list[PageData]:
    """Return one `PageData` per page (1-based)."""
    doc = open_pdf(source)
    pages: list[PageData] = []
    try:
        for i, page in enumerate(doc, start=1):
            words = [
                Word(
                    text=str(w[4]),
                    x0=float(w[0]),
                    y0=float(w[1]),
                    x1=float(w[2]),
                    y1=float(w[3]),
                    block=int(w[5]),
                    line=int(w[6]),
                )
                for w in page.get_text("words", sort=False)
            ]
            blocks = [
                Block(
                    text=str(b[4]).strip(),
                    bbox=[float(b[0]), float(b[1]), float(b[2]), float(b[3])],
                )
                for b in page.get_text("blocks", sort=False)
                if int(b[6]) == 0 and str(b[4]).strip()
            ]
            text = page.get_text("text", sort=False)
            pages.append(
                PageData(
                    page=i,
                    width=float(page.rect.width),
                    height=float(page.rect.height),
                    text=text,
                    words=words,
                    blocks=blocks,
                    needs_ocr=len(text.strip()) < MIN_TEXT_CHARS,
                )
            )
    finally:
        doc.close()
    return pages
