"""Generic engineering vocabulary and severity rules, loaded from `config/`.

Shared by SpecReader (parameter normalization), SubmittalCheck (retrieval synonyms,
salience for missing-evidence confidence) and severity assignment. Files hold generic
engineering terms only: never manufacturer, product or eval-case names (CLAUDE.md rule 3).
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from specproof.contracts import QuantityKind, ReqCategory, Severity

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
VOCAB_PATH = CONFIG_DIR / "vocab" / "electrical.yaml"
SEVERITY_PATH = CONFIG_DIR / "severity.yaml"

Salience = Literal["high", "medium", "low"]
SALIENCE_FACTOR: dict[str, float] = {"high": 1.0, "medium": 0.8, "low": 0.6}


class VocabEntry(BaseModel):
    """One canonical parameter with the words documents use for it."""

    name: str = Field(description="canonical snake_case parameter name")
    synonyms: list[str] = Field(default_factory=list)
    kind: QuantityKind = QuantityKind.OTHER
    salience: Salience = "medium"
    condition_sensitive: bool = False


class Vocab(BaseModel):
    parameters: list[VocabEntry]
    opposing_terms: list[tuple[str, str]] = Field(
        default_factory=list,
        description="pairs naming different things (input/output): a quote that names only "
        "the other side of a pair the requirement names is about something else",
    )

    def opposing_conflict(self, requirement_text: str, quote: str) -> str | None:
        """The term the quote names instead of the requirement's, or None if no conflict."""
        req, q = _words(requirement_text), _words(quote)
        for a, b in self.opposing_terms:
            for mine, other in ((a, b), (b, a)):
                if mine in req and other not in req and other in q and mine not in q:
                    return f"quote names '{other}', the requirement is about '{mine}'"
        return None

    def get(self, name: str) -> VocabEntry | None:
        """Entry for a canonical name, or None."""
        return next((p for p in self.parameters if p.name == name), None)

    def canonical(self, text: str) -> str | None:
        """Map a parameter name or phrase to its canonical name, or None if unknown."""
        t = _norm(text)
        for p in self.parameters:
            if t == _norm(p.name) or any(t == _norm(s) for s in p.synonyms):
                return p.name
        return None

    def terms(self, name: str) -> list[str]:
        """Search terms for a parameter: its words plus synonyms."""
        p = self.get(name)
        base = [name.replace("_", " ")]
        return base + (p.synonyms if p else [])


class SeverityRule(BaseModel):
    severity: Severity
    categories: list[ReqCategory] = Field(default_factory=list)
    parameter_patterns: list[str] = Field(default_factory=list, description="regexes")
    fundamental: bool = Field(default=False, description="a deviation here means stamp D")


class SeverityRules(BaseModel):
    default: Severity = Severity.MAJOR
    rules: list[SeverityRule]

    def severity_for(self, category: ReqCategory, parameter: str) -> Severity:
        """First matching rule by parameter pattern, then by category, else the default."""
        for r in self.rules:
            if any(re.search(p, parameter) for p in r.parameter_patterns):
                return r.severity
        for r in self.rules:
            if category in r.categories:
                return r.severity
        return self.default

    def is_fundamental(self, parameter: str) -> bool:
        """True when a deviation on this parameter rejects the submittal (stamp D)."""
        return any(
            r.fundamental and any(re.search(p, parameter) for p in r.parameter_patterns)
            for r in self.rules
        )


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"[a-z0-9]+", text.casefold()))


@lru_cache(maxsize=4)
def load_vocab(path: Path = VOCAB_PATH) -> Vocab:
    """Load the parameter vocabulary."""
    return Vocab.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=4)
def load_severity(path: Path = SEVERITY_PATH) -> SeverityRules:
    """Load severity rules."""
    return SeverityRules.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
