"""Record/replay cache (ADR-0004).

Key = sha256 over provider, model, prompt name+version, system, messages, output schema, params.
Entries live in `$SPECPROOF_VAR_DIR/llm_cache/<key>.json`; curated entries are exported to
`fixtures/llm_replay/` (committed) so CI and the keyless demo run with no model at all.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from specproof.config import REPO_ROOT
from specproof.store import atomic_write_text

FIXTURES_DIR = REPO_ROOT / "fixtures" / "llm_replay"


class CacheEntry(BaseModel):
    key: str
    prompt: str
    prompt_version: str
    provider: str
    model: str
    output_json: str
    # Set when the model's output was unusable (ContractViolationError): replay then reproduces
    # the failure, so code paths that react to it (e.g. a larger retry) replay faithfully.
    error: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def cache_key(
    *,
    provider: str,
    model: str,
    prompt: str,
    prompt_version: str,
    system: str,
    messages: list[dict[str, str]],
    schema: dict[str, Any],
    params: dict[str, Any],
) -> str:
    payload = json.dumps(
        {
            "provider": provider,
            "model": model,
            "prompt": prompt,
            "version": prompt_version,
            "system": system,
            "messages": messages,
            "schema": schema,
            "params": params,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class LLMCache:
    """Reads from the working cache and the committed fixtures; writes to the working cache."""

    def __init__(self, cache_dir: Path, fixtures_dir: Path | None = FIXTURES_DIR) -> None:
        self.cache_dir = Path(cache_dir)
        self.fixtures_dir = Path(fixtures_dir) if fixtures_dir else None

    def _paths(self, key: str) -> list[Path]:
        paths = [self.cache_dir / f"{key}.json"]
        if self.fixtures_dir is not None:
            paths.append(self.fixtures_dir / f"{key}.json")
        return paths

    def get(self, key: str) -> CacheEntry | None:
        for path in self._paths(key):
            if path.exists():
                return CacheEntry.model_validate_json(path.read_text(encoding="utf-8"))
        return None

    def put(self, entry: CacheEntry) -> Path:
        path = self.cache_dir / f"{entry.key}.json"
        atomic_write_text(path, entry.model_dump_json(indent=1))
        return path

    def export(self, keys: list[str], dest: Path | None = None) -> list[Path]:
        """Copy entries for `keys` into the fixtures folder (for `specproof replay export`)."""
        target = Path(dest) if dest else self.fixtures_dir
        if target is None:
            return []
        target.mkdir(parents=True, exist_ok=True)
        copied: list[Path] = []
        for key in dict.fromkeys(keys):
            src = self.cache_dir / f"{key}.json"
            if src.exists():
                dst = target / src.name
                shutil.copyfile(src, dst)
                copied.append(dst)
        return copied
