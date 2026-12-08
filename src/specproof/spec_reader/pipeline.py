"""SpecReader pipeline (ARCHITECTURE §3.1).

ingest -> paragraphs -> overrides -> select -> batch -> model drafts -> verify -> normalize
-> RequirementSet, persisted in the Store under `reqsets/<reqset_id>.json`.

Scope (keeps local-model time down): PART 2 paragraphs and PART 1 paragraphs that define
submittal product-data content go to the model. PART 3 paragraphs are listed without a model
call as non-checkable requirements (reports show them as `not_applicable`).
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import yaml

from specproof.contracts import (
    DocRole,
    DocumentInfo,
    Op,
    Override,
    ReqCategory,
    Requirement,
    RequirementSet,
)
from specproof.contracts.ids import req_id, stable_id
from specproof.contracts.llm_io import RequirementDraft, RequirementDraftBatch
from specproof.errors import ContractViolationError, InvalidInputError
from specproof.ingest.locate import locate
from specproof.ingest.models import PageData, Paragraph
from specproof.ingest.pipeline import ingest_path, load_pages
from specproof.ingest.spec_paragraphs import find_brackets, parse_spec
from specproof.llm.gateway import LLMGateway
from specproof.llm.prompts import DocBlock, load_prompt
from specproof.spec_reader import normalize as nz
from specproof.spec_reader import overrides as ov_mod
from specproof.spec_reader.overrides import (
    NOT_APPROVED_WARNING,
    EffectiveText,
    OverrideChoice,
    apply_choices,
    identity,
)
from specproof.spec_reader.verify import locate_quote, numbers_ok
from specproof.store import Store
from specproof.vocab import load_severity, load_vocab

log = logging.getLogger(__name__)

PROMPT = "spec_extract"
BATCH_PARAGRAPHS = 6  # 6–10 per call; 6 keeps each local-model answer short
BATCH_CHARS = 4500
MAX_TOKENS = 4096
MIN_TEXT = 15
PART1_PRODUCT_DATA = re.compile(
    r"product data|regulatory requirements|reference standard compliance", re.I
)
_TESTING = re.compile(r"test|quality control|inspection|commissioning|verification", re.I)


def _sec(s: str) -> str:
    return re.sub(r"\s+", "", s)


def equipment_class_for(project_id: str, section: str) -> str | None:
    """Equipment class of the project package that uses this spec section."""
    path = ov_mod.PROJECTS_DIR / project_id / "project.yaml"
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for pkg in data.get("packages", []) or []:
        if _sec(str(pkg.get("spec_section", ""))) == _sec(section):
            ec = pkg.get("equipment_class")
            return str(ec) if ec else None
    return None


def _whole_optional(text: str) -> bool:
    """True when the whole paragraph is one bracketed optional block."""
    t = text.strip()
    groups = find_brackets(t)
    return len(groups) == 1 and groups[0].start == 0 and groups[0].end == len(t)


def select_paragraphs(
    paragraphs: list[Paragraph], effective: dict[str, EffectiveText], overrides_on: bool
) -> tuple[list[Paragraph], list[Paragraph], int]:
    """(paragraphs for the model, PART 3 paragraphs, optional paragraphs not chosen)."""
    model: list[Paragraph] = []
    part3: list[Paragraph] = []
    skipped_optional = 0
    for p in paragraphs:
        eff = effective[p.paragraph_id]
        if len(eff.text.strip()) < MIN_TEXT:
            continue
        if p.part == 3:
            part3.append(p)
            continue
        if p.part == 1 and not PART1_PRODUCT_DATA.search(p.title):
            continue
        if p.part not in (1, 2):
            continue
        if overrides_on and not eff.applied and _whole_optional(eff.text):
            skipped_optional += 1  # optional paragraph the project did not choose
            continue
        model.append(p)
    return model, part3, skipped_optional


def make_batches(
    paragraphs: list[Paragraph], effective: dict[str, EffectiveText]
) -> list[list[Paragraph]]:
    batches: list[list[Paragraph]] = []
    cur: list[Paragraph] = []
    chars = 0
    for p in paragraphs:
        n = len(effective[p.paragraph_id].text)
        if cur and (len(cur) >= BATCH_PARAGRAPHS or chars + n > BATCH_CHARS):
            batches.append(cur)
            cur, chars = [], 0
        cur.append(p)
        chars += n
    if cur:
        batches.append(cur)
    return batches


def _block(doc_id: str, p: Paragraph, eff: EffectiveText) -> DocBlock:
    part = f"PART {p.part}" if p.part else ""
    return DocBlock(
        doc_id=doc_id,
        page=p.page_start,
        text=f"PARAGRAPH {p.paragraph_id} {p.title} ({part})\n{eff.text.strip()}",
    )


def _category(part: int | None, draft: RequirementDraft) -> ReqCategory:
    if part == 1 and draft.category not in (ReqCategory.DOCUMENTATION, ReqCategory.TESTING):
        return ReqCategory.DOCUMENTATION
    return draft.category


def build_requirements(
    drafts: list[RequirementDraft],
    para: Paragraph,
    eff: EffectiveText,
    pages: list[PageData],
    doc: DocumentInfo,
    section: str,
    start_n: int,
) -> tuple[list[Requirement], int]:
    """Verify and normalize one paragraph's drafts. Returns (requirements, dropped)."""
    vocab = load_vocab()
    sev = load_severity()
    out: list[Requirement] = []
    dropped = 0
    n = start_n
    seen: set[str] = set()
    for d in drafts:
        if not d.quote.strip() or not numbers_ok(d):
            dropped += 1
            continue
        source = locate_quote(d.quote, para, eff, pages, doc)
        if source is None:
            dropped += 1
            continue
        parameter = nz.canonical_parameter(d.parameter, vocab)
        category = _category(para.part, d)
        op = nz.decide_op(d, d.quote)
        target = nz.quantity_for(d, vocab, parameter)
        flags = nz.ambiguity_flags(d, d.quote)
        allowed = nz.allowed_for(d)
        for values in nz.split_values(op, allowed):
            key = json.dumps([parameter, op, d.value_text, values, d.value, d.value_max])
            if key in seen:
                continue
            seen.add(key)
            n += 1
            text = d.text.strip() or d.quote.strip()
            if len(values) == 1 and len(allowed) > 1:
                text = f"{text} ({values[0]})"
            out.append(
                Requirement(
                    req_id=req_id(section, para.paragraph_id, n),
                    spec_section=section,
                    paragraph_id=para.paragraph_id,
                    text=text,
                    category=category,
                    parameter=parameter,
                    op=op,
                    target=target,
                    allowed_values=values,
                    conditions=nz.conditions_for(d),
                    mandatory=d.mandatory,
                    checkable_from_product_data=nz.checkable(para.part, d, category),
                    severity=sev.severity_for(category, parameter),
                    ambiguity=list(flags),
                    source=source,
                )
            )
    return out, dropped


def part3_requirement(
    para: Paragraph, pages: list[PageData], doc: DocumentInfo, section: str
) -> Requirement | None:
    """A non-checkable listing for an execution paragraph, quoted from its first words."""
    if para.page_start is None:
        return None
    words = para.text.split()
    for size in (14, 8, 5):
        quote = " ".join(words[:size])
        if not quote:
            return None
        span = (para.page_start, para.page_end or para.page_start)
        res = locate(pages, quote, page_hint=span[0], span=span)
        if res is not None:
            break
    else:
        return None
    category = ReqCategory.TESTING if _TESTING.search(para.title) else ReqCategory.OTHER
    parameter = nz.snake(para.title)
    flags = []
    if "[" in para.text:
        flags.append("unresolved_bracket")
    from specproof.contracts import SourceRef

    return Requirement(
        req_id=req_id(section, para.paragraph_id, 1),
        spec_section=section,
        paragraph_id=para.paragraph_id,
        text=f"{para.title}: execution requirement (site work, not product data).",
        category=category,
        parameter=parameter,
        op=Op.QUALITATIVE,
        checkable_from_product_data=False,
        severity=load_severity().severity_for(category, parameter),
        ambiguity=flags,
        source=SourceRef(
            doc_id=doc.doc_id,
            file_name=doc.file_name,
            page=res.page,
            paragraph_id=para.paragraph_id,
            quote=res.page_quote[:600],
            bbox=res.bbox,
            match_score=res.score,
            url=doc.url,
            doc_revision=doc.revision,
        ),
    )


async def extract_requirements(
    spec_path: Path,
    *,
    gateway: LLMGateway,
    project_id: str = "alpha",
    section: str | None = None,
    apply_overrides: bool = True,
) -> RequirementSet:
    """Turn a spec section into verified, atomic requirements and persist the set."""
    store = Store(gateway.settings.store_dir)
    ingested = ingest_path(store, Path(spec_path), DocRole.SPEC)
    doc = ingested.info
    pages = load_pages(store, doc.doc_id)
    meta, paragraphs = parse_spec(pages)  # fresh parse: parser fixes apply to stored docs
    sec = section or meta.section
    if not sec:
        raise InvalidInputError(f"{doc.file_name}: no SECTION number found; pass --section")
    if section and meta.section and _sec(section) != _sec(meta.section):
        gateway.meter.warn(f"--section {section} differs from the document's {meta.section}")
    if not paragraphs:
        raise InvalidInputError(f"{doc.file_name}: no numbered spec paragraphs found")

    choices: list[OverrideChoice] = []
    approved_by: str | None = None
    ov = ov_mod.load_overrides(project_id, ov_mod.PROJECTS_DIR) if apply_overrides else None
    overrides_on = False
    if ov is not None and ov.for_section(sec):
        if ov.applicable:
            choices = ov.for_section(sec)
            approved_by = ov.approved_by
            overrides_on = True
            if ov.status != "approved":
                gateway.meter.warn(NOT_APPROVED_WARNING)
        else:
            gateway.meter.warn(
                f"overrides for {project_id} have status {ov.status!r}: not applied; "
                "bracketed options left unresolved and flagged"
            )
    effective = {
        p.paragraph_id: apply_choices(p, choices, approved_by) if choices else identity(p.text)
        for p in paragraphs
    }
    applied: list[Override] = [o for e in effective.values() for o in e.applied]

    model_paras, part3_paras, skipped_optional = select_paragraphs(
        paragraphs, effective, overrides_on
    )
    if skipped_optional:
        gateway.meter.warn(f"{skipped_optional} optional paragraphs not chosen by the project")

    requirements: list[Requirement] = []
    dropped = 0
    batches = make_batches(model_paras, effective)
    for i, batch in enumerate(batches, 1):
        ids = [p.paragraph_id for p in batch]
        log.info("spec_extract batch %d/%d: %s", i, len(batches), ", ".join(ids))
        try:
            result = await gateway.parse(
                PROMPT,
                RequirementDraftBatch,
                variables={"section": sec, "title": meta.title, "paragraph_ids": ", ".join(ids)},
                documents=[_block(doc.doc_id, p, effective[p.paragraph_id]) for p in batch],
                max_tokens=MAX_TOKENS,
            )
        except ContractViolationError as exc:
            gateway.meter.warn(f"batch {', '.join(ids)}: invalid model output ({exc}); skipped")
            continue
        by_para: dict[str, list[RequirementDraft]] = {}
        for d in result.requirements:
            if d.paragraph_id.strip() not in ids:
                dropped += 1
                continue
            by_para.setdefault(d.paragraph_id.strip(), []).append(d)
        for p in batch:
            reqs, drop = build_requirements(
                by_para.get(p.paragraph_id, []), p, effective[p.paragraph_id], pages, doc, sec, 0
            )
            requirements.extend(reqs)
            dropped += drop

    for p in part3_paras:
        r = part3_requirement(p, pages, doc, sec)
        if r is not None:
            requirements.append(r)
    nz.mark_conflicts(requirements)

    version = load_prompt(PROMPT).full_version
    ov_hash = json.dumps([o.model_dump() for o in applied], sort_keys=True)
    reqset_id = stable_id("rqs", doc.doc_id, project_id, sec, ov_hash, f"{PROMPT}@{version}")
    run = gateway.run_meta()
    rs = RequirementSet(
        reqset_id=reqset_id,
        project_id=project_id,
        spec_section=sec,
        spec_title=meta.title,
        equipment_class=equipment_class_for(project_id, sec),
        spec_doc=doc,
        overrides_applied=applied,
        requirements=requirements,
        paragraphs_scanned=len(model_paras) + len(part3_paras),
        dropped_unverified=dropped,
        run=run,
    )
    store.save("reqsets", reqset_id, rs)
    return rs
