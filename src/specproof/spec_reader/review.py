"""Markdown view of a RequirementSet and the (non-interactive) curation tool `review-reqs`."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from specproof.contracts import Requirement, RequirementSet
from specproof.store import atomic_write_text


def _cell(text: str, limit: int = 80) -> str:
    t = re.sub(r"\s+", " ", text).replace("|", "\\|")
    return t if len(t) <= limit else t[: limit - 1] + "…"


def _target(r: Requirement) -> str:
    if r.target is not None:
        return r.target.text or f"{r.target.value} {r.target.unit or ''}".strip()
    return ", ".join(r.allowed_values)


def to_markdown(rs: RequirementSet) -> str:
    """A table of requirements plus the ambiguity list and run summary."""
    checkable = sum(r.checkable_from_product_data for r in rs.requirements)
    lines = [
        f"# Requirements: SECTION {rs.spec_section} {rs.spec_title or ''}".rstrip(),
        "",
        f"- reqset_id: `{rs.reqset_id}` · project: {rs.project_id} · "
        f"equipment class: {rs.equipment_class or 'n/a'}",
        f"- requirements: {len(rs.requirements)} ({checkable} checkable from product data) · "
        f"paragraphs scanned: {rs.paragraphs_scanned} · dropped unverified drafts: "
        f"{rs.dropped_unverified} · overrides applied: {len(rs.overrides_applied)}",
        f"- model calls: {rs.run.llm_calls} (replay hits {rs.run.replay_hits}) · "
        f"tokens in/out: {rs.run.input_tokens}/{rs.run.output_tokens} · "
        f"duration: {rs.run.duration_ms / 1000:.1f} s",
        "",
        "| req_id | parameter | op | target | sev | chk | ambiguity | page | quote |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rs.requirements:
        lines.append(
            f"| {r.req_id} | {r.parameter} | {r.op.value} | {_cell(_target(r), 40)} | "
            f"{r.severity.value} | {'y' if r.checkable_from_product_data else 'n'} | "
            f"{', '.join(r.ambiguity)} | {r.source.page} | {_cell(r.source.quote)} |"
        )
    amb = [r for r in rs.requirements if r.ambiguity]
    lines += ["", f"## Ambiguities ({len(amb)})", ""]
    lines += [f"- `{r.req_id}` {', '.join(r.ambiguity)}: {_cell(r.text, 100)}" for r in amb]
    if rs.run.warnings:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in rs.run.warnings]
    return "\n".join(lines) + "\n"


def curate(rs: RequirementSet, reject: list[str]) -> RequirementSet:
    """Drop rejected req_ids; everything else is accepted as is."""
    unknown = set(reject) - {r.req_id for r in rs.requirements}
    if unknown:
        raise ValueError(f"unknown req_ids: {sorted(unknown)}")
    keep = [r for r in rs.requirements if r.req_id not in set(reject)]
    return rs.model_copy(update={"requirements": keep})


def write_gold(rs: RequirementSet, out: Path, rejected: list[str], source: str) -> Path:
    """Write the curated set and a CURATION.md note next to it."""
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out, rs.model_dump_json(indent=2))
    note = "\n".join(
        [
            "# Curation note",
            "",
            "curated_by: build-agent",
            "human_spot_check: pending",
            f"curated_on: {datetime.now(UTC).date().isoformat()}",
            f"source_reqset: {source} ({rs.reqset_id})",
            f"requirements_kept: {len(rs.requirements)}",
            f"rejected: {', '.join(rejected) if rejected else 'none'}",
            "",
            "A person must spot-check every requirement (quote, parameter, op, target) before",
            "this file is treated as human-verified gold.",
            "",
        ]
    )
    atomic_write_text(out.parent / "CURATION.md", note)
    return out
