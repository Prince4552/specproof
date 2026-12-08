"""Build a gold RequirementSet from a curated YAML (eval/gold/<section>/gold.yaml).

The YAML is written by reading the spec text. Every quote must be located verbatim on the spec
page by the M2 locator, or the build fails: gold sets carry the same proof as SpecProof output.
Targets reflect Project Alpha's choices for bracketed options (projects/alpha/spec_overrides.yaml).

Usage: uv run python scripts/build_gold.py eval/gold/26-23-00/gold.yaml data/raw/UFGS-26-23-00.pdf
"""

from __future__ import annotations

import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import yaml

from specproof.contracts import (
    Condition,
    DocRole,
    LLMMode,
    Op,
    Qualifier,
    Quantity,
    QuantityKind,
    ReqCategory,
    Requirement,
    RequirementSet,
    RunMeta,
    Severity,
    SourceRef,
)
from specproof.contracts.ids import req_id, stable_id
from specproof.ingest.locate import locate
from specproof.ingest.pipeline import ingest_path, load_pages, load_paragraphs
from specproof.store import Store
from specproof.vocab import load_severity, load_vocab


def main(yaml_path: Path, spec_pdf: Path) -> Path:
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    store = Store(Path(tempfile.mkdtemp()) / "store")
    ing = ingest_path(store, spec_pdf, DocRole.SPEC, url=data.get("url"))
    pages = load_pages(store, ing.info.doc_id)
    paras = {p.paragraph_id: p for p in load_paragraphs(store, ing.info.doc_id)}
    sev_rules, vocab = load_severity(), load_vocab()
    section = data["section"]
    counters: dict[str, int] = {}
    reqs: list[Requirement] = []
    errors: list[str] = []
    for item in data["requirements"]:
        pid = str(item["paragraph"])
        para = paras.get(pid)
        if para is None:
            errors.append(f"{pid}: paragraph not found")
            continue
        span = (para.page_start or 1, para.page_end or para.page_start or len(pages))
        loc = locate(pages, item["quote"], page_hint=span[0], span=span)
        if loc is None or loc.score < 92:
            errors.append(f"{pid}: quote not located: {item['quote']!r}")
            continue
        counters[pid] = counters.get(pid, 0) + 1
        cat = ReqCategory(item.get("category", "electrical_rating"))
        param = item["parameter"]
        t = item.get("target")
        target = None
        if t is not None:
            entry = vocab.get(param)
            kind = QuantityKind(t.get("kind") or (entry.kind.value if entry else "other"))
            target = Quantity(
                text=str(t["text"]),
                value=t.get("value"),
                value_max=t.get("value_max"),
                unit=t.get("unit"),
                norm_value=t.get("norm_value", t.get("value")),
                norm_value_max=t.get("norm_value_max", t.get("value_max")),
                norm_unit=t.get("norm_unit", t.get("unit")),
                kind=kind,
                qualifier=Qualifier(t.get("qualifier", "unspecified")),
            )
        sev = (
            Severity(item["severity"]) if "severity" in item else sev_rules.severity_for(cat, param)
        )
        reqs.append(
            Requirement(
                req_id=req_id(section, pid, counters[pid]),
                spec_section=section,
                paragraph_id=pid,
                text=item["text"],
                category=cat,
                parameter=param,
                op=Op(item["op"]),
                target=target,
                allowed_values=[str(v) for v in item.get("allowed_values", [])],
                conditions=[Condition(**c) for c in item.get("conditions", [])],
                mandatory=item.get("mandatory", True),
                checkable_from_product_data=item.get("checkable", True),
                severity=sev,
                ambiguity=item.get("ambiguity", []),
                source=SourceRef(
                    doc_id=ing.info.doc_id,
                    file_name=spec_pdf.name,
                    page=loc.page,
                    paragraph_id=pid,
                    quote=loc.page_quote,
                    bbox=loc.bbox,
                    match_score=loc.score,
                    url=data.get("url"),
                ),
            )
        )
    if errors:
        raise SystemExit("gold build failed:\n" + "\n".join(errors))
    now = datetime(2026, 12, 8, tzinfo=UTC)  # fixed: no model call, reproducible JSON
    rs = RequirementSet(
        reqset_id=stable_id("reqset", "gold", section, ing.info.doc_id),
        project_id="alpha",
        spec_section=section,
        spec_title=data.get("title"),
        equipment_class=data.get("equipment_class"),
        spec_doc=ing.info,
        requirements=reqs,
        paragraphs_scanned=len(paras),
        dropped_unverified=0,
        run=RunMeta(
            run_id=stable_id("run", "gold", section),
            started_at=now,
            duration_ms=0,
            mode=LLMMode.REPLAY,
            warnings=[
                "gold set curated by the build agent from the spec text; "
                "human_spot_check: pending; targets use Project Alpha choices (draft-autopilot)"
            ],
        ),
    )
    out = yaml_path.parent / "requirements.gold.json"
    out.write_text(rs.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    n_chk = sum(r.checkable_from_product_data for r in reqs)
    print(f"{out}: {len(reqs)} requirements ({n_chk} checkable)")
    return out


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
