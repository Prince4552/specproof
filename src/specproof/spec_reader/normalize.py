"""Normalize verified drafts: canonical parameter, op, quantity, severity, ambiguity, splitting.

Code decides wherever a rule can: the op from wording cues and the value shape, the quantity kind
from the unit, the severity from `config/severity.yaml`, and ambiguity flags from the text.
"""

from __future__ import annotations

import re

from specproof.contracts import (
    Condition,
    Op,
    Qualifier,
    Quantity,
    QuantityKind,
    ReqCategory,
    Requirement,
)
from specproof.contracts.llm_io import RequirementDraft
from specproof.spec_reader.units import to_quantity
from specproof.vocab import Vocab

AMBIGUITY_FLAGS = (
    "unresolved_bracket",
    "as_indicated",
    "drawing_reference",
    "section_reference",
    "conflicting",
)
_AS_INDICATED = re.compile(r"\bas (indicated|shown|scheduled|specified elsewhere)\b", re.I)
_DRAWINGS = re.compile(r"\b(drawings?|plans|schedules?|one-line|single-line)\b", re.I)
_SECTION_REF = re.compile(r"\bSection\s+\d{2}\s?\d{2}\s?\d{2}\b", re.I)
_GE_CUES = re.compile(r"\b(minimum|at least|not less than|no less than|or more|or greater)\b", re.I)
_LE_CUES = re.compile(
    r"\b(maximum|not exceed(ing)?|not more than|no more than|or less|less than|up to)\b", re.I
)
MAX_TEXT_TARGET = 40
_UNIT_SUFFIX = re.compile(
    r"_(ka|kva|kw|kvar|v|a|amps|hz|pct|percent|db|dba|c|f|mm|in|s|ms|min|minutes|kv)$"
)


def snake(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "requirement"


def canonical_parameter(raw: str, vocab: Vocab) -> str:
    """Canonical vocab name when known, else the model's name in snake_case."""
    name = snake(raw)
    for cand in (name, _UNIT_SUFFIX.sub("", name)):
        hit = vocab.canonical(cand.replace("_", " "))
        if hit:
            return hit
    return name


def allowed_for(draft: RequirementDraft) -> list[str]:
    """Allowed values; a short textual target ("Type 2B", "copper") becomes the one value."""
    if draft.allowed_values:
        return [a for a in draft.allowed_values if a.strip()]
    vt = (draft.value_text or "").strip()
    if (
        draft.value is None
        and vt
        and len(vt) <= MAX_TEXT_TARGET
        and draft.op in (Op.EQ, Op.ONE_OF, Op.CONTAINS_ALL)
    ):
        return [vt]
    return []


def decide_op(draft: RequirementDraft, quote: str) -> Op:
    """Op from the value shape and wording cues; the model's op only when cues are silent."""
    has_value = draft.value is not None
    if has_value and draft.value_max is not None:
        return Op.BETWEEN
    if has_value:
        cue_text = f"{draft.value_text or ''} {quote}"
        if draft.qualifier == Qualifier.MIN or _GE_CUES.search(cue_text):
            return Op.GE
        if draft.qualifier in (Qualifier.MAX, Qualifier.UP_TO) or _LE_CUES.search(cue_text):
            return Op.LE
        if draft.op in (Op.GE, Op.LE, Op.GT, Op.LT, Op.EQ, Op.SUPPORTS):
            return draft.op
        return Op.EQ
    allowed = allowed_for(draft)
    if allowed:
        if draft.op in (Op.ONE_OF, Op.CONTAINS_ALL):
            return draft.op
        return Op.ONE_OF if len(allowed) == 1 else Op.CONTAINS_ALL
    if draft.op in (Op.EXISTS, Op.IS_TRUE, Op.QUALITATIVE):
        return draft.op
    return Op.QUALITATIVE


def ambiguity_flags(draft: RequirementDraft, effective_quote: str) -> list[str]:
    """Code-detected flags plus the model's flags restricted to the known set."""
    flags: list[str] = []
    text = f"{effective_quote} {draft.value_text or ''}"
    if "[" in text or "_____" in text:
        flags.append("unresolved_bracket")
    if _AS_INDICATED.search(text):
        flags.append("as_indicated")
    if _DRAWINGS.search(text):
        flags.append("drawing_reference")
    if _SECTION_REF.search(text):
        flags.append("section_reference")
    for f in draft.ambiguity:
        f = snake(f)
        if f in AMBIGUITY_FLAGS and f not in flags and f != "unresolved_bracket":
            flags.append(f)
    return flags


def quantity_for(draft: RequirementDraft, vocab: Vocab, parameter: str) -> Quantity | None:
    """Target Quantity, or None for requirements without a stated value."""
    if draft.value is None and draft.value_max is None:
        return None
    entry = vocab.get(parameter)
    hint = entry.kind if entry and entry.kind != QuantityKind.TEXT else None
    return to_quantity(
        draft.value_text or "",
        draft.value,
        draft.value_max,
        draft.unit,
        draft.qualifier,
        kind_hint=hint,
    )


def conditions_for(draft: RequirementDraft) -> list[Condition]:
    return [
        Condition(
            key=snake(c.key),
            op=c.op,
            value=c.value,
            value_max=c.value_max,
            unit=c.unit,
            text=c.text,
        )
        for c in draft.conditions
    ]


def split_values(op: Op, allowed: list[str]) -> list[list[str]]:
    """Compound `contains_all` lists become one atomic requirement per value."""
    clean = [a.strip() for a in allowed if a.strip()]
    if op == Op.CONTAINS_ALL and len(clean) > 1:
        return [[a] for a in clean]
    return [clean]


def checkable(part: int | None, draft: RequirementDraft, category: ReqCategory) -> bool:
    """PART 3 is never checkable from product data; PART 2 always is; PART 1 follows the
    draft (checkable when it defines submittal content)."""
    if part == 3:
        return False
    if part == 2:
        return True
    return bool(draft.checkable_from_product_data)


def mark_conflicts(reqs: list[Requirement]) -> None:
    """Flag 'conflicting' on requirements that share a parameter but state different targets."""
    by_param: dict[tuple[str, str], list[Requirement]] = {}
    for r in reqs:
        if r.target is None or r.target.norm_value is None:
            continue
        cond = ",".join(sorted(c.text for c in r.conditions))
        by_param.setdefault((r.parameter, cond + r.op), []).append(r)
    for group in by_param.values():
        values = {(r.target.norm_value, r.target.norm_value_max) for r in group if r.target}
        if len(values) > 1:
            for r in group:
                if "conflicting" not in r.ambiguity:
                    r.ambiguity.append("conflicting")
