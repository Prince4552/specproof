"""Versioned prompt templates (`src/specproof/prompts/*.md`).

File format:
    ---
    name: spec_extract
    version: 1
    role: extract_strong
    ---
    ## system
    ...jinja2...
    ## user
    ...jinja2...

The shared untrusted-content preamble (`_preamble.md`) is prepended to every system prompt.
Documents are wrapped in `<document id="…" page="…">` tags by `render_documents`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import jinja2
import yaml

from specproof.errors import InvalidInputError

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
PREAMBLE_VERSION = "1"  # bump when prompts/_preamble.md changes
CHARS_PER_TOKEN = 3.5  # conservative estimate for budgeting context

_env = jinja2.Environment(
    undefined=jinja2.StrictUndefined, autoescape=False, keep_trailing_newline=False
)


@dataclass(frozen=True)
class DocBlock:
    """One piece of document text shown to the model (a page or a table)."""

    doc_id: str
    page: int | None
    text: str


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    role: str
    system_template: str
    user_template: str

    def render(self, **variables: Any) -> tuple[str, str]:
        """Return (system, user) text."""
        system = _env.from_string(self.system_template).render(**variables).strip()
        user = _env.from_string(self.user_template).render(**variables).strip()
        preamble = _preamble()
        return (f"{preamble}\n\n{system}" if preamble else system), user

    @property
    def full_version(self) -> str:
        """Prompt version plus the shared preamble version, e.g. '1+p1'."""
        return f"{self.version}+p{PREAMBLE_VERSION}"


def _parse(text: str, source: str) -> Prompt:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        raise InvalidInputError(f"prompt {source}: missing front matter")
    meta = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)
    parts = re.split(r"^## (system|user)\s*$", body, flags=re.M)
    sections = {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    for key in ("name", "version", "role"):
        if key not in meta:
            raise InvalidInputError(f"prompt {source}: front matter needs {key!r}")
    if "system" not in sections or "user" not in sections:
        raise InvalidInputError(f"prompt {source}: needs '## system' and '## user' sections")
    return Prompt(
        name=str(meta["name"]),
        version=str(meta["version"]),
        role=str(meta["role"]),
        system_template=sections["system"],
        user_template=sections["user"],
    )


@lru_cache(maxsize=64)
def load_prompt(name: str, prompts_dir: Path = PROMPTS_DIR) -> Prompt:
    """Load `<prompts_dir>/<name>.md`."""
    path = prompts_dir / f"{name}.md"
    if not path.exists():
        raise InvalidInputError(f"no prompt named {name!r} in {prompts_dir}")
    prompt = _parse(path.read_text(encoding="utf-8"), str(path))
    if prompt.name != name:
        raise InvalidInputError(f"prompt file {path} declares name {prompt.name!r}")
    return prompt


@lru_cache(maxsize=1)
def _preamble() -> str:
    path = PROMPTS_DIR / "_preamble.md"
    if not path.exists():
        return ""
    text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    return text.strip()


def _neutralize(text: str) -> str:
    """Stop document text from closing or opening our wrapper tags."""
    return re.sub(r"<\s*(/?)\s*document\b", r"‹\1document", text, flags=re.I)


def render_documents(blocks: list[DocBlock], max_chars: int | None = None) -> str:
    """Wrap blocks in `<document>` tags, keeping blocks in order until `max_chars` is reached.

    Blocks are assumed to be ordered by relevance (retrieval order); the tail is dropped first.
    """
    out: list[str] = []
    used = 0
    for b in blocks:
        page = f' page="{b.page}"' if b.page is not None else ""
        chunk = f'<document id="{b.doc_id}"{page}>\n{_neutralize(b.text).strip()}\n</document>'
        if max_chars is not None and out and used + len(chunk) > max_chars:
            break
        if max_chars is not None and not out and len(chunk) > max_chars:
            chunk = chunk[: max_chars - 12] + "\n</document>"
        out.append(chunk)
        used += len(chunk) + 2
    return "\n\n".join(out)


def estimate_tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN) + 1
