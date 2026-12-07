"""Per-run audit log: JSON lines in `$SPECPROOF_VAR_DIR/runs/<run_id>/audit.jsonl`.

Hashes only: never document text, prompts or keys.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field


class AuditRecord(BaseModel):
    time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run_id: str
    role: str
    provider: str
    model: str
    prompt: str
    prompt_version: str
    cache_key: str
    system_sha256: str
    messages_sha256: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    replay_hit: bool
    validation_retries: int
    error: str | None = None


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def messages_digest(messages: list[dict[str, str]]) -> str:
    return sha256_text(json.dumps(messages, sort_keys=True, ensure_ascii=False))


class AuditLog:
    def __init__(self, runs_dir: Path, run_id: str) -> None:
        self.path = Path(runs_dir) / run_id / "audit.jsonl"
        self._lock = threading.Lock()

    def write(self, record: AuditRecord) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(record.model_dump_json() + "\n")

    def records(self) -> list[AuditRecord]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [AuditRecord.model_validate_json(line) for line in lines if line.strip()]
