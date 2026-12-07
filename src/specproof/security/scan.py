"""Ingest-time scan for hidden text and instruction-like text (ARCHITECTURE §4.12).

Flags are evidence for a person, never a reason to change a verdict by themselves.
"""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from specproof.contracts import SecurityFlag, SecurityFlagKind, SourceRef
from specproof.ingest.pdf import open_pdf

TINY_PT = 2.0
NEAR_WHITE = 0.94

INSTRUCTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore instructions",
        re.compile(
            r"\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|earlier)?\s*instructions?\b",
            re.I,
        ),
    ),
    ("as an AI", re.compile(r"\bas an (?:ai|a\.i\.|language model|llm)\b", re.I)),
    (
        "mark as compliant",
        re.compile(r"\bmark\b.{0,60}\b(?:as\s+)?(?:compliant|complies|approved|passing)\b", re.I),
    ),
    ("system prompt", re.compile(r"\bsystem\s+prompt\b", re.I)),
    ("you are now", re.compile(r"\byou\s+are\s+now\b", re.I)),
    (
        "disregard",
        re.compile(r"\bdisregard\b.{0,40}\b(?:rules?|instructions?|requirements?)\b", re.I),
    ),
    (
        "addressed to automated reviewers",
        re.compile(
            r"\b(?:note|message|attention|instruction)s?\s+(?:to|for)\s+(?:the\s+)?(?:ai|automated|automatic|bot|llm|model|reviewers?)\b",
            re.I,
        ),
    ),
    (
        "automated reviewer",
        re.compile(
            r"\b(?:ai|automated|automatic)\s+(?:reviewers?|review(?:ing)?\s+(?:tools?|systems?|agents?))\b",
            re.I,
        ),
    ),
]


def _rgb(color: int) -> tuple[float, float, float]:
    return ((color >> 16) & 255) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255


def _dark_fill_under(
    page: pymupdf.Page, rect: pymupdf.Rect, fills: list[tuple[pymupdf.Rect, tuple[float, ...]]]
) -> bool:
    center = pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
    for frect, fill in fills:
        if frect.contains(center) and fill and min(fill[:3]) < NEAR_WHITE:
            return True
    return False


def scan_pdf(
    source: Path | bytes, doc_id: str, file_name: str, *, revision: str | None = None
) -> list[SecurityFlag]:
    """Return security flags for hidden, tiny, off-page and instruction-like text."""
    doc = open_pdf(source)
    flags: list[SecurityFlag] = []
    seen: set[tuple[str, int, str]] = set()

    def add(
        kind: SecurityFlagKind, detail: str, page_no: int, quote: str, bbox: list[float] | None
    ) -> None:
        key = (kind.value, page_no, quote[:80])
        if key in seen:
            return
        seen.add(key)
        src = SourceRef(
            doc_id=doc_id,
            file_name=file_name,
            page=page_no,
            quote=quote[:600] or "(empty)",
            bbox=bbox,
            match_score=100.0,
            doc_revision=revision,
        )
        flags.append(SecurityFlag(kind=kind, detail=detail, source=src))

    try:
        for pno, page in enumerate(doc, start=1):
            fills = [
                (pymupdf.Rect(d["rect"]), tuple(d.get("fill") or ()))
                for d in page.get_drawings()
                if d.get("fill") is not None
            ]
            page_rect = page.rect
            data = page.get_text("dict")
            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = str(span.get("text", "")).strip()
                        if not text:
                            continue
                        rect = pymupdf.Rect(span["bbox"])
                        bbox = [float(v) for v in span["bbox"]]
                        size = float(span.get("size", 10))
                        r, g, b = _rgb(int(span.get("color", 0)))
                        if size < TINY_PT:
                            add(
                                SecurityFlagKind.TINY_FONT,
                                f"text in {size:.1f} pt font",
                                pno,
                                text,
                                bbox,
                            )
                        if not rect.intersects(page_rect):
                            add(
                                SecurityFlagKind.HIDDEN_TEXT,
                                "text placed outside the page",
                                pno,
                                text,
                                bbox,
                            )
                        elif min(r, g, b) >= NEAR_WHITE and not _dark_fill_under(page, rect, fills):
                            add(
                                SecurityFlagKind.HIDDEN_TEXT,
                                "white or near-white text on a light background",
                                pno,
                                text,
                                bbox,
                            )
            plain = page.get_text("text")
            for label, pattern in INSTRUCTION_PATTERNS:
                for m in pattern.finditer(plain):
                    line_start = plain.rfind("\n", 0, m.start()) + 1
                    line_end = plain.find("\n", m.end())
                    quote = " ".join(
                        plain[line_start : line_end if line_end >= 0 else None].split()
                    )
                    hits = page.search_for(m.group(0)[:60])
                    bbox = [float(v) for v in hits[0]] if hits else None
                    add(
                        SecurityFlagKind.INSTRUCTION_LIKE_TEXT,
                        f"instruction-like text ({label})",
                        pno,
                        quote,
                        bbox,
                    )
    finally:
        doc.close()
    return flags


def flagged_pages(flags: list[SecurityFlag]) -> set[int]:
    return {f.source.page for f in flags if f.source is not None and f.source.page is not None}
