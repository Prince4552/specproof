"""CSI/UFGS spec structure: PART 1/2/3, numbered paragraphs, titles and page spans.

Spec-writer NOTE blocks (text between lines of asterisks) and page footers are stripped.
Every top-level bracketed option `[ … ]` is recorded with its position in the paragraph text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from specproof.ingest.models import Bracket, PageData, Paragraph, SpecMeta

_ASTERISKS = re.compile(r"^\s*([\[\]]*)\s*\*{10,}\s*$")
_FOOTER = re.compile(r"^\s*SECTION\s+\d{2}\s?\d{2}\s?\d{2}(?:\.\d+)?\s+Page\s+\d+\s*$", re.I)
_TOC_END = re.compile(r"--\s*End of Section Table of Contents\s*--", re.I)
_SECTION = re.compile(r"^\s*SECTION\s+(\d{2}\s?\d{2}\s?\d{2}(?:\.\d+)?)\s*$", re.I)
_PART = re.compile(r"^\s*([\[\]]*)\s*PART\s+([1-3])\s+(.+?)\s*$")
_HEADING = re.compile(r"^\s*([\[\]]*)\s*(\d{1,2}(?:\.\d{1,2}){1,5})\.?\s{2,}(\S.{0,118})$")
_END = re.compile(r"^\s*--\s*End of Section\s*--\s*$", re.I)


@dataclass
class _Line:
    page: int | None
    text: str


def _lines(pages: list[PageData]) -> list[_Line]:
    out: list[_Line] = []
    for p in pages:
        page_no = None if p.virtual else p.page
        for raw in p.text.splitlines():
            out.append(_Line(page_no, raw.rstrip()))
    return out


def strip_notes(lines: list[_Line]) -> tuple[list[_Line], int]:
    """Drop NOTE blocks fenced by asterisk lines and page footers."""
    kept: list[_Line] = []
    in_note = False
    notes = 0
    for ln in lines:
        am = _ASTERISKS.match(ln.text)
        if am:
            if am.group(1) and not in_note:
                kept.append(_Line(ln.page, am.group(1)))  # bracket glued to the fence
            in_note = not in_note
            if in_note:
                notes += 1
            continue
        if in_note or _FOOTER.match(ln.text):
            continue
        kept.append(ln)
    return kept, notes


def find_brackets(text: str) -> list[Bracket]:
    """Top-level bracket groups. Adjacent groups like '[a][b][c]' form one option group."""
    spans: list[tuple[int, int]] = []
    depth = 0
    start = 0
    for i, ch in enumerate(text):
        if ch == "[":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "]" and depth > 0:
            depth -= 1
            if depth == 0:
                spans.append((start, i + 1))
    groups: list[list[tuple[int, int]]] = []
    for s, e in spans:
        if groups and text[groups[-1][-1][1] : s].strip() == "":
            groups[-1].append((s, e))
        else:
            groups.append([(s, e)])
    out = []
    for g in groups:
        s, e = g[0][0], g[-1][1]
        options = [text[a + 1 : b - 1].strip() for a, b in g]
        out.append(Bracket(text=text[s:e], start=s, end=e, options=options))
    return out


def parse_spec(pages: list[PageData]) -> tuple[SpecMeta, list[Paragraph]]:
    """Split a spec into numbered paragraphs (body only; the table of contents is skipped)."""
    lines = _lines(pages)
    toc_end = next((i for i, ln in enumerate(lines) if _TOC_END.search(ln.text)), -1)
    body, notes = strip_notes(lines[toc_end + 1 :])
    meta = SpecMeta(notes_stripped=notes)
    for i, ln in enumerate(body[:80]):
        m = _SECTION.match(ln.text)
        if m:
            meta.section = re.sub(r"\s+", " ", m.group(1)).strip()
            if len(meta.section.replace(" ", "")) == 6 and " " not in meta.section:
                s = meta.section
                meta.section = f"{s[:2]} {s[2:4]} {s[4:]}"
            nxt = next((b.text.strip() for b in body[i + 1 : i + 4] if b.text.strip()), "")
            meta.title = nxt or None
            break

    paragraphs: list[Paragraph] = []
    part: int | None = None
    cur_id: str | None = None
    cur_title = ""
    cur_lines: list[_Line] = []

    def flush() -> None:
        if cur_id is None:
            return
        text = "\n".join(ln.text for ln in cur_lines).strip()
        pages_ = [ln.page for ln in cur_lines if ln.page is not None and ln.text.strip()]
        paragraphs.append(
            Paragraph(
                paragraph_id=cur_id,
                part=part,
                title=cur_title,
                text=text,
                page_start=min(pages_) if pages_ else None,
                page_end=max(pages_) if pages_ else None,
                brackets=find_brackets(text),
            )
        )

    for ln in body:
        if _END.match(ln.text):
            break
        pm = _PART.match(ln.text)
        if pm and pm.group(3).strip().isupper():
            # A closing bracket glued to the PART line ends the previous optional paragraph.
            closing = pm.group(1).rstrip("[")
            if closing and cur_lines:
                cur_lines.append(_Line(ln.page, closing))
            flush()
            cur_id = None
            cur_lines = []
            part = int(pm.group(2))
            continue
        hm = _HEADING.match(ln.text)
        if hm and part is not None and hm.group(2).split(".")[0] == str(part):
            title = hm.group(3).strip()
            prefix = hm.group(1)
            if len(title) <= 120 and not title[0].isdigit():
                # A heading may carry bracket marks of optional paragraphs: ']', '[', ']['.
                closing = prefix[: len(prefix) - len(prefix.lstrip("]"))]
                opening = prefix[len(closing) :]
                if closing and cur_lines:
                    cur_lines.append(_Line(ln.page, closing))
                flush()
                cur_id = hm.group(2)
                cur_title = title
                cur_lines = [_Line(ln.page, opening)] if opening else []
                continue
        if cur_id is not None:
            cur_lines.append(ln)
    flush()
    return meta, paragraphs
