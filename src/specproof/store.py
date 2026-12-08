"""Content-addressed file store (ADR-0005).

Layout under `<root>` (default `$SPECPROOF_VAR_DIR/store`):
    documents/<doc_id>/{meta.json, original.<ext>, pages.jsonl, paragraphs.jsonl,
                        tables.jsonl, flags.json, render/}
    <kind>/<artifact_id>.json   for kind in ARTIFACT_KINDS
Writes are atomic (temp file + rename), so parallel processes never see half a file.
"""

from __future__ import annotations

import os
import re
import tempfile
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from specproof.contracts import DocRole, DocumentInfo
from specproof.contracts.ids import doc_id_from_sha256, sha256_bytes
from specproof.contracts.models import DOC_ID_PATTERN
from specproof.errors import DocNotFoundError, InvalidInputError

M = TypeVar("M", bound=BaseModel)

_DOC_ID_RE = re.compile(DOC_ID_PATTERN.strip("^$"))
_RESERVED_META = {"doc_id", "sha256", "file_name", "role"}

ARTIFACT_KINDS = (
    "reqsets",
    "check_terms",
    "reports",
    "equivalents",
    "backchecks",
    "matrices",
    "drafts",
    "attrsheets",
)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write `data` to `path` atomically (temp file in the same folder, then rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        for attempt in range(50):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:  # Windows: target briefly locked by a reader/writer
                if attempt == 49:
                    raise
                time.sleep(0.01 * (attempt + 1))
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def write_jsonl(path: Path, items: Iterable[BaseModel]) -> int:
    """Write models as JSON lines atomically; returns the count."""
    lines = [item.model_dump_json() for item in items]
    atomic_write_text(path, "".join(line + "\n" for line in lines))
    return len(lines)


def read_jsonl(path: Path, model: type[M]) -> list[M]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [model.model_validate_json(line) for line in fh if line.strip()]


class Store:
    """Documents by content hash plus JSON artifacts by id."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    # -- documents ---------------------------------------------------------

    def document_dir(self, doc_id: str) -> Path:
        """Folder of one document; rejects anything that is not a `doc_<16 hex>` id."""
        if not _DOC_ID_RE.fullmatch(doc_id or ""):
            raise InvalidInputError(f"bad document id {doc_id!r}")
        return self.root / "documents" / doc_id

    def put_document(
        self,
        data: bytes,
        file_name: str,
        role: DocRole,
        **meta: Any,
    ) -> DocumentInfo:
        """Store bytes under their sha256 and return (or update) the `DocumentInfo`."""
        if not data:
            raise InvalidInputError(f"empty document: {file_name}")
        sha = sha256_bytes(data)
        doc_id = doc_id_from_sha256(sha)
        ddir = self.document_dir(doc_id)
        reserved = _RESERVED_META & set(meta)
        if reserved:
            raise InvalidInputError(f"metadata may not set {sorted(reserved)}")
        ext = Path(file_name).suffix.lower() or ".bin"
        if not any(ddir.glob("original.*")):
            atomic_write_bytes(ddir / f"original{ext}", data)
        given = {k: v for k, v in meta.items() if v is not None}
        if self.has_document(doc_id):
            # Same bytes seen before: keep the first registration, only fill unset fields.
            data_ = self.get_document(doc_id).model_dump()
            data_ |= {k: v for k, v in given.items() if data_.get(k) in (None, "", False)}
            info = DocumentInfo.model_validate(data_)
        else:
            info = DocumentInfo.model_validate(
                {"doc_id": doc_id, "sha256": sha, "file_name": Path(file_name).name, "role": role}
                | given
            )
        atomic_write_text(ddir / "meta.json", info.model_dump_json(indent=2))
        return info

    def update_document(self, info: DocumentInfo) -> None:
        atomic_write_text(
            self.document_dir(info.doc_id) / "meta.json", info.model_dump_json(indent=2)
        )

    def has_document(self, doc_id: str) -> bool:
        return (self.document_dir(doc_id) / "meta.json").exists()

    def get_document(self, doc_id: str) -> DocumentInfo:
        path = self.document_dir(doc_id) / "meta.json"
        if not path.exists():
            raise DocNotFoundError(f"document {doc_id} is not in the store")
        return DocumentInfo.model_validate_json(path.read_text(encoding="utf-8"))

    def original_path(self, doc_id: str) -> Path:
        ddir = self.document_dir(doc_id)
        for p in sorted(ddir.glob("original.*")):
            return p
        raise DocNotFoundError(f"original file for {doc_id} is missing")

    def list_documents(self, role: DocRole | None = None) -> list[DocumentInfo]:
        base = self.root / "documents"
        if not base.exists():
            return []
        docs = [
            DocumentInfo.model_validate_json((d / "meta.json").read_text(encoding="utf-8"))
            for d in sorted(base.iterdir())
            if (d / "meta.json").exists()
        ]
        return [d for d in docs if role is None or d.role == role]

    def pages_path(self, doc_id: str) -> Path:
        return self.document_dir(doc_id) / "pages.jsonl"

    def paragraphs_path(self, doc_id: str) -> Path:
        return self.document_dir(doc_id) / "paragraphs.jsonl"

    def tables_path(self, doc_id: str) -> Path:
        return self.document_dir(doc_id) / "tables.jsonl"

    def flags_path(self, doc_id: str) -> Path:
        return self.document_dir(doc_id) / "flags.json"

    def render_dir(self, doc_id: str) -> Path:
        return self.document_dir(doc_id) / "render"

    # -- artifacts ---------------------------------------------------------

    def artifact_path(self, kind: str, artifact_id: str) -> Path:
        if kind not in ARTIFACT_KINDS:
            raise InvalidInputError(f"unknown artifact kind {kind!r}")
        if not artifact_id or any(c in artifact_id for c in "/\\:") or ".." in artifact_id:
            raise InvalidInputError(f"bad artifact id {artifact_id!r}")
        return self.root / kind / f"{artifact_id}.json"

    def save(self, kind: str, artifact_id: str, obj: BaseModel) -> Path:
        path = self.artifact_path(kind, artifact_id)
        atomic_write_text(path, obj.model_dump_json(indent=2))
        return path

    def load(self, kind: str, artifact_id: str, model: type[M]) -> M:
        path = self.artifact_path(kind, artifact_id)
        if not path.exists():
            raise DocNotFoundError(f"{kind} artifact {artifact_id} not found")
        return model.model_validate_json(path.read_text(encoding="utf-8"))

    def exists(self, kind: str, artifact_id: str) -> bool:
        return self.artifact_path(kind, artifact_id).exists()

    def list_ids(self, kind: str) -> list[str]:
        folder = self.root / kind
        return sorted(p.stem for p in folder.glob("*.json")) if folder.exists() else []

    def save_text(self, kind: str, name: str, text: str) -> Path:
        """Side files such as rendered reports (`<id>.md`, `<id>.html`)."""
        stem, _, ext = name.rpartition(".")
        if not stem or not ext.isalnum():
            raise InvalidInputError(f"bad side-file name {name!r}")
        path = self.artifact_path(kind, stem).with_suffix(f".{ext}")
        atomic_write_text(path, text)
        return path


def default_store() -> Store:
    from specproof.config import get_settings

    return Store(get_settings().store_dir)
