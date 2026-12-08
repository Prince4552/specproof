"""Project overrides for bracketed guide-spec options (`projects/<id>/spec_overrides.yaml`).

Applied when `status` is `approved`, or `draft-autopilot` (autopilot mode: applied with a
RunMeta warning). Every substitution is recorded as an `Override`. The substituted text keeps an
offset map back to the original paragraph text, so a quote the model copies from the effective
text can be mapped back to the verbatim words printed on the spec page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from specproof.contracts import Override
from specproof.ingest.models import Paragraph
from specproof.ingest.spec_paragraphs import find_brackets

PROJECTS_DIR = Path(__file__).resolve().parents[3] / "projects"
APPLY_STATUSES = ("approved", "draft-autopilot")
KEEP = "<keep>"
OMIT = "<omit>"
NOT_APPROVED_WARNING = "overrides not human-approved"


class OverrideChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    paragraph_id: str
    original_text: str
    chosen_text: str
    rationale: str = ""


class SectionOverrides(BaseModel):
    model_config = ConfigDict(extra="ignore")
    source_id: str | None = None
    choices: list[OverrideChoice] = Field(default_factory=list)


class OverridesFile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    status: str = "draft"
    approved_by: str | None = None
    sections: dict[str, SectionOverrides] = Field(default_factory=dict)

    @property
    def applicable(self) -> bool:
        return self.status in APPLY_STATUSES

    def for_section(self, section: str) -> list[OverrideChoice]:
        want = _sec(section)
        for key, sec in self.sections.items():
            if _sec(key) == want:
                return sec.choices
        return []


def _sec(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def load_overrides(project_id: str, projects_dir: Path = PROJECTS_DIR) -> OverridesFile | None:
    """Read `projects/<id>/spec_overrides.yaml`, or None when the project has none."""
    path = projects_dir / project_id / "spec_overrides.yaml"
    if not path.exists():
        return None
    return OverridesFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


@dataclass
class EffectiveText:
    """Paragraph text after overrides, with a map from each char to an original span."""

    original: str
    text: str
    spans: list[tuple[int, int]] = field(default_factory=list)
    applied: list[Override] = field(default_factory=list)

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        """Original [start, end) covering effective text [start, end)."""
        if not self.spans or end <= start:
            return start, end
        return self.spans[start][0], self.spans[end - 1][1]


def identity(text: str) -> EffectiveText:
    return EffectiveText(text, text, [(i, i + 1) for i in range(len(text))])


def _matches(group_text: str, wanted: str) -> bool:
    g, w = _ws(group_text), _ws(wanted)
    if w.endswith("...") or w.endswith("…"):
        prefix = w.rstrip(".…").rstrip()
        return g.startswith(prefix)
    return g == w


def _inner(group_text: str) -> str:
    """Text inside a one-option group; a leading space (word separator) is kept."""
    t = group_text.strip()
    if not (t.startswith("[") and t.endswith("]")):
        return t
    inner = t[1:-1]
    lead = " " if inner[:1].isspace() else ""
    return lead + inner.strip()


def _chosen(group_text: str, chosen: str) -> str:
    """A choice inherits the option's leading space ('[ as shown]' -> ' as shown')."""
    if group_text.startswith("[ ") and chosen and chosen[0] not in " ,.;:":
        return " " + chosen
    return chosen


def apply_choices(
    para: Paragraph, choices: list[OverrideChoice], approved_by: str | None = None
) -> EffectiveText:
    """Substitute this paragraph's bracket groups by the project's choices."""
    mine = [c for c in choices if c.paragraph_id == para.paragraph_id]
    if not mine:
        return identity(para.text)
    groups = find_brackets(para.text)
    used: set[int] = set()
    plan: list[tuple[int, int, str, OverrideChoice]] = []
    for c in mine:
        for gi, g in enumerate(groups):
            if gi in used or not _matches(g.text, c.original_text):
                continue
            used.add(gi)
            if c.chosen_text == OMIT:
                new = ""
            elif c.chosen_text == KEEP:
                new = _inner(g.text)
            else:
                new = _chosen(g.text, c.chosen_text)
            plan.append((g.start, g.end, new, c))
            break
    plan.sort(key=lambda x: x[0])
    out: list[str] = []
    spans: list[tuple[int, int]] = []
    applied: list[Override] = []
    pos = 0
    text = para.text
    for start, end, new, c in plan:
        out.append(text[pos:start])
        spans.extend((i, i + 1) for i in range(pos, start))
        out.append(new)
        spans.extend((start, end) for _ in new)
        pos = end
        applied.append(
            Override(
                paragraph_id=para.paragraph_id,
                original_text=_ws(text[start:end])[:600],
                chosen_text=new.strip(),
                rationale=c.rationale,
                approved_by=approved_by,
            )
        )
    out.append(text[pos:])
    spans.extend((i, i + 1) for i in range(pos, len(text)))
    return EffectiveText(text, "".join(out), spans, applied)
