"""`specproof fetch-data` / `register-manual`: download public documents listed in
`data/sources.yaml` into `$SPECPROOF_DATA_DIR/raw/` (never committed) and record their hashes in
`data/manifest.lock.json`."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import yaml
from pydantic import BaseModel, ConfigDict

from specproof.config import REPO_ROOT, Settings
from specproof.store import atomic_write_text

SOURCES_YAML = REPO_ROOT / "data" / "sources.yaml"
MANIFEST = REPO_ROOT / "data" / "manifest.lock.json"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)


class Source(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    role: str
    title: str
    filename: str
    url: str | None = None
    fallback_urls: list[str] = []
    manual: bool = False
    manufacturer: str | None = None
    product_family: str | None = None
    equipment_class: str | None = None
    split: str | None = None


class ManifestEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    url: str | None
    filename: str
    sha256: str | None
    bytes: int | None
    retrieved_at: str | None
    status: str  # OK | FAILED | MANUAL_NEEDED | MANUAL_OK
    detail: str = ""
    split: str | None = None


def load_sources(path: Path = SOURCES_YAML) -> list[Source]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [Source.model_validate(d) for d in data.get("documents", [])]


def load_manifest(path: Path = MANIFEST) -> dict[str, ManifestEntry]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {e["id"]: ManifestEntry.model_validate(e) for e in raw.get("documents", [])}


def save_manifest(entries: dict[str, ManifestEntry], path: Path = MANIFEST) -> None:
    body: dict[str, Any] = {
        "note": "Hashes of third-party documents. "
        "Files live in $SPECPROOF_DATA_DIR/raw, never in git.",
        "documents": [entries[k].model_dump() for k in sorted(entries)],
    }
    atomic_write_text(path, json.dumps(body, indent=2) + "\n")


def _looks_like(data: bytes, filename: str) -> bool:
    if filename.lower().endswith(".pdf"):
        return data[:5] == b"%PDF-"
    if filename.lower().endswith(".docx"):
        return data[:2] == b"PK"
    return bool(data)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_one(src: Source, raw_dir: Path, client: httpx.Client) -> ManifestEntry:
    target = raw_dir / src.filename
    if target.exists() and _looks_like(target.read_bytes()[:8], src.filename):
        data = target.read_bytes()
        return ManifestEntry(
            id=src.id,
            url=src.url,
            filename=src.filename,
            sha256=hashlib.sha256(data).hexdigest(),
            bytes=len(data),
            retrieved_at=_now(),
            status="OK",
            detail="already present",
            split=src.split,
        )
    manual = raw_dir / "manual" / src.filename
    if manual.exists():
        data = manual.read_bytes()
        return ManifestEntry(
            id=src.id,
            url=src.url,
            filename=f"manual/{src.filename}",
            sha256=hashlib.sha256(data).hexdigest(),
            bytes=len(data),
            retrieved_at=_now(),
            status="MANUAL_OK",
            split=src.split,
        )
    if src.manual or not src.url:
        return ManifestEntry(
            id=src.id,
            url=src.url,
            filename=src.filename,
            sha256=None,
            bytes=None,
            retrieved_at=None,
            status="MANUAL_NEEDED",
            detail="save it by hand into raw/manual/",
            split=src.split,
        )
    errors = []
    for url in [src.url, *src.fallback_urls]:
        try:
            resp = client.get(url)
        except httpx.HTTPError as exc:
            errors.append(f"{url}: {type(exc).__name__}")
            continue
        if resp.status_code != 200 or not _looks_like(resp.content, src.filename):
            errors.append(f"{url}: HTTP {resp.status_code} {resp.headers.get('content-type', '')}")
            continue
        raw_dir.mkdir(parents=True, exist_ok=True)
        target.write_bytes(resp.content)
        return ManifestEntry(
            id=src.id,
            url=url,
            filename=src.filename,
            sha256=hashlib.sha256(resp.content).hexdigest(),
            bytes=len(resp.content),
            retrieved_at=_now(),
            status="OK",
            split=src.split,
        )
    return ManifestEntry(
        id=src.id,
        url=src.url,
        filename=src.filename,
        sha256=None,
        bytes=None,
        retrieved_at=None,
        status="FAILED",
        detail="; ".join(errors)[:500],
        split=src.split,
    )


def fetch_all(settings: Settings, only: list[str] | None = None) -> dict[str, ManifestEntry]:
    entries = load_manifest()
    headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"}
    with httpx.Client(headers=headers, follow_redirects=True, timeout=60.0) as client:
        for src in load_sources():
            if only and src.id not in only:
                continue
            entries[src.id] = fetch_one(src, settings.raw_dir, client)
    save_manifest(entries)
    return entries


def register_manual(settings: Settings) -> dict[str, ManifestEntry]:
    """Hash files a person saved into raw/manual/ and update the manifest."""
    entries = load_manifest()
    manual_dir = settings.manual_dir
    for src in load_sources():
        path = manual_dir / src.filename
        if path.exists():
            data = path.read_bytes()
            entries[src.id] = ManifestEntry(
                id=src.id,
                url=src.url,
                filename=f"manual/{src.filename}",
                sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data),
                retrieved_at=_now(),
                status="MANUAL_OK",
                split=src.split,
            )
    save_manifest(entries)
    return entries


def local_path(settings: Settings, source_id: str) -> Path | None:
    """Where a fetched document is on disk, if it is there."""
    entry = load_manifest().get(source_id)
    if entry is None or entry.status not in ("OK", "MANUAL_OK"):
        return None
    path = settings.raw_dir / entry.filename
    return path if path.exists() else None
