"""Ingest a document into the store: original bytes, pages, paragraphs (specs), tables, flags."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from specproof.contracts import DocRole, DocumentInfo, SecurityFlag
from specproof.errors import DocNotFoundError
from specproof.ingest.docx import check_supported, parse_docx
from specproof.ingest.models import PageData, Paragraph, SpecMeta, Table
from specproof.ingest.pdf import parse_pdf
from specproof.ingest.spec_paragraphs import parse_spec
from specproof.ingest.tables import extract_tables
from specproof.security.scan import scan_pdf, scan_text
from specproof.store import Store, atomic_write_text, read_jsonl, write_jsonl


@dataclass
class IngestResult:
    info: DocumentInfo
    pages: int
    paragraphs: int
    tables: int
    flags: int
    needs_ocr_pages: list[int] = field(default_factory=list)
    spec: SpecMeta | None = None


def ingest_bytes(
    store: Store,
    data: bytes,
    file_name: str,
    role: DocRole,
    *,
    force: bool = False,
    **meta: Any,
) -> IngestResult:
    """Parse and persist; re-ingesting the same bytes reuses stored artifacts unless `force`."""
    ext = check_supported(file_name)
    info = store.put_document(data, file_name, role, **meta)
    doc_id = info.doc_id
    have_all = store.pages_path(doc_id).exists() and store.flags_path(doc_id).exists()
    if role == DocRole.SPEC and not store.paragraphs_path(doc_id).exists():
        have_all = False  # first seen with another role: parse the spec structure now
    if not force and have_all:
        return summarize(store, info)
    pages = parse_pdf(data) if ext == ".pdf" else parse_docx(data)
    write_jsonl(store.pages_path(doc_id), pages)
    spec_meta: SpecMeta | None = None
    if role == DocRole.SPEC:
        spec_meta, paragraphs = parse_spec(pages)
        write_jsonl(store.paragraphs_path(doc_id), paragraphs)
        atomic_write_text(
            store.document_dir(doc_id) / "spec_meta.json", spec_meta.model_dump_json()
        )
    tables = extract_tables(data) if ext == ".pdf" else []
    write_jsonl(store.tables_path(doc_id), tables)
    if ext == ".pdf":
        flags = scan_pdf(data, doc_id, info.file_name, revision=info.revision)
    else:
        flags = scan_text(pages[0].text, doc_id, info.file_name, revision=info.revision)
    atomic_write_text(
        store.flags_path(doc_id), json.dumps([f.model_dump(mode="json") for f in flags], indent=1)
    )
    if info.pages != len(pages) or (spec_meta and not info.title and spec_meta.title):
        update: dict[str, Any] = {"pages": None if ext == ".docx" else len(pages)}
        if spec_meta and not info.title and spec_meta.title:
            update["title"] = f"SECTION {spec_meta.section} {spec_meta.title}"
        info = info.model_copy(update=update)
        store.update_document(info)
    return summarize(store, info)


def ingest_path(store: Store, path: Path, role: DocRole, **meta: Any) -> IngestResult:
    return ingest_bytes(store, Path(path).read_bytes(), Path(path).name, role, **meta)


def summarize(store: Store, info: DocumentInfo) -> IngestResult:
    pages = load_pages(store, info.doc_id)
    return IngestResult(
        info=info,
        pages=len(pages),
        paragraphs=len(load_paragraphs(store, info.doc_id)),
        tables=len(load_tables(store, info.doc_id)),
        flags=len(load_flags(store, info.doc_id)),
        needs_ocr_pages=[p.page for p in pages if p.needs_ocr],
        spec=load_spec_meta(store, info.doc_id),
    )


def load_pages(store: Store, doc_id: str) -> list[PageData]:
    if not store.has_document(doc_id):
        raise DocNotFoundError(f"document {doc_id} is not in the store")
    return read_jsonl(store.pages_path(doc_id), PageData)


def load_paragraphs(store: Store, doc_id: str) -> list[Paragraph]:
    return read_jsonl(store.paragraphs_path(doc_id), Paragraph)


def load_tables(store: Store, doc_id: str) -> list[Table]:
    return read_jsonl(store.tables_path(doc_id), Table)


def load_flags(store: Store, doc_id: str) -> list[SecurityFlag]:
    path = store.flags_path(doc_id)
    if not path.exists():
        return []
    return [SecurityFlag.model_validate(x) for x in json.loads(path.read_text(encoding="utf-8"))]


def load_spec_meta(store: Store, doc_id: str) -> SpecMeta | None:
    path = store.document_dir(doc_id) / "spec_meta.json"
    if not path.exists():
        return None
    return SpecMeta.model_validate_json(path.read_text(encoding="utf-8"))
