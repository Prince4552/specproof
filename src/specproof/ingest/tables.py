"""Table extraction with PyMuPDF `find_tables()`: cells with boxes, header, column x-ranges."""

from __future__ import annotations

import logging
from pathlib import Path

from specproof.ingest.models import Table, TableCell
from specproof.ingest.pdf import open_pdf

log = logging.getLogger(__name__)


def _clean(text: object) -> str:
    return " ".join(str(text or "").split())


def extract_tables(source: Path | bytes) -> list[Table]:
    doc = open_pdf(source)
    tables: list[Table] = []
    try:
        for pno in range(1, doc.page_count + 1):
            page = doc[pno - 1]
            try:
                found = page.find_tables()
            except Exception as exc:  # pragma: no cover - PyMuPDF edge cases
                log.warning("find_tables failed on page %d: %s", pno, exc)
                continue
            for ti, tab in enumerate(found.tables):
                data = tab.extract()
                if not data:
                    continue
                header_names = [_clean(h) for h in (tab.header.names or [])]
                body_start = 0 if getattr(tab.header, "external", False) else 1
                if not any(header_names):
                    header_names = [_clean(c) for c in data[0]]
                    body_start = 1
                rows: list[list[TableCell]] = []
                for r_i, row in enumerate(data[body_start:], start=body_start):
                    cell_boxes = tab.rows[r_i].cells if r_i < len(tab.rows) else []
                    cells = []
                    for c_i, val in enumerate(row):
                        box = cell_boxes[c_i] if c_i < len(cell_boxes) else None
                        cells.append(
                            TableCell(
                                text=_clean(val), bbox=[float(v) for v in box] if box else None
                            )
                        )
                    rows.append(cells)
                col_ranges: list[list[float]] = []
                ref_cells = tab.rows[0].cells if tab.rows else []
                for c in ref_cells:
                    col_ranges.append([float(c[0]), float(c[2])] if c else [0.0, 0.0])
                tables.append(
                    Table(
                        page=pno,
                        index=ti,
                        bbox=[float(v) for v in tab.bbox],
                        header=header_names,
                        rows=rows,
                        col_ranges=col_ranges,
                    )
                )
    finally:
        doc.close()
    return tables


def column_for_x(table: Table, x: float) -> int | None:
    """Index of the column whose x-range contains `x`."""
    for i, (x0, x1) in enumerate(table.col_ranges):
        if x0 - 1 <= x <= x1 + 1:
            return i
    return None
