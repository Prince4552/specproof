"""DOCX parsing (python-docx). A DOCX has no pages: it becomes one virtual page whose
paragraphs keep their order; SourceRefs for DOCX carry `page=None`."""

from __future__ import annotations

import io
from pathlib import Path

from specproof.errors import ParseFailedError
from specproof.ingest.models import PageData

SUPPORTED = {".pdf", ".docx"}


def parse_docx(source: Path | bytes) -> list[PageData]:
    try:
        import docx  # python-docx
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise ParseFailedError("python-docx is not installed") from exc
    try:
        stream = io.BytesIO(source) if isinstance(source, bytes) else str(source)
        document = docx.Document(stream)
    except Exception as exc:  # python-docx raises several unrelated types
        raise ParseFailedError(f"cannot open DOCX: {exc}") from exc
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(c.text.strip() for c in row.cells))
    text = "\n".join(lines)
    return [PageData(page=1, text=text, virtual=True, needs_ocr=len(text.strip()) < 50)]


def check_supported(file_name: str) -> str:
    ext = Path(file_name).suffix.lower()
    if ext not in SUPPORTED:
        raise ParseFailedError(
            f"{ext or 'this file type'} is not supported; export the document to PDF and retry"
        )
    return ext
