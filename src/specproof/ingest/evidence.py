"""`get_evidence`: locate a quote (or take a box) on a page and return the proof crop."""

from __future__ import annotations

from specproof.contracts import Evidence, SourceRef
from specproof.errors import InvalidInputError
from specproof.ingest.locate import locate_on_page
from specproof.ingest.pipeline import load_pages
from specproof.ingest.render import png_base64, render_crop
from specproof.store import Store


def get_evidence(
    store: Store,
    doc_id: str,
    page: int,
    quote: str | None = None,
    bbox: list[float] | None = None,
    render_image: bool = True,
) -> Evidence:
    info = store.get_document(doc_id)
    pages = {p.page: p for p in load_pages(store, doc_id)}
    if page not in pages:
        raise InvalidInputError(f"{doc_id} has no page {page}")
    pdata = pages[page]
    score = 100.0
    text = quote or ""
    if quote:
        loc = locate_on_page(pdata, quote)
        if loc is None:
            raise InvalidInputError(f"quote not found on page {page} of {info.file_name}")
        bbox, score = loc.bbox, loc.score
    elif bbox is None:
        raise InvalidInputError("give a quote or a bbox")
    excerpt = " ".join(pdata.text.split())
    if quote:
        k = excerpt.casefold().find(" ".join(quote.split()).casefold()[:40])
        if k >= 0:
            excerpt = excerpt[max(0, k - 200) : k + len(quote) + 200]
    excerpt = excerpt[:1200]
    src = SourceRef(
        doc_id=doc_id,
        file_name=info.file_name,
        page=None if pdata.virtual else page,
        quote=(text or excerpt[:200])[:600],
        bbox=bbox,
        match_score=score,
        url=info.url,
        doc_revision=info.revision,
    )
    image = None
    if render_image and not pdata.virtual:
        png = render_crop(store.original_path(doc_id), page, bbox, store.render_dir(doc_id))
        image = png_base64(png)
    return Evidence(source=src, page_text_excerpt=excerpt, image_png_base64=image)
