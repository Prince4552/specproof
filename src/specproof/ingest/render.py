"""Page crops with the quote boxed (evidence images), cached in the store."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path

import pymupdf

from specproof.ingest.pdf import open_pdf

PADDING = 36.0  # points around the box
ZOOM = 2.0


def render_crop(
    source: Path | bytes, page: int, bbox: list[float] | None, cache_dir: Path | None = None
) -> bytes:
    """PNG bytes of the area around `bbox` on `page` (1-based) with a red box; whole page if
    `bbox` is None."""
    key = hashlib.sha256(f"{page}:{bbox}".encode()).hexdigest()[:16]
    if cache_dir is not None:
        cached = cache_dir / f"p{page}_{key}.png"
        if cached.exists():
            return cached.read_bytes()
    doc = open_pdf(source)
    try:
        pg = doc[page - 1]
        if bbox is not None:
            rect = pymupdf.Rect(*bbox)
            grown = rect + (-2, -2, 2, 2)  # noqa: RUF005 - pymupdf Rect arithmetic
            pg.draw_rect(grown, color=(0.85, 0.1, 0.1), width=1.6)
            clip = pymupdf.Rect(
                max(0, rect.x0 - PADDING * 3),
                max(0, rect.y0 - PADDING),
                min(pg.rect.width, rect.x1 + PADDING * 3),
                min(pg.rect.height, rect.y1 + PADDING),
            )
        else:
            clip = pg.rect
        png = pg.get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM), clip=clip).tobytes("png")
    finally:
        doc.close()
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / f"p{page}_{key}.png").write_bytes(png)
    return png


def png_base64(png: bytes) -> str:
    return base64.b64encode(png).decode("ascii")
