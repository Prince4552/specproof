"""Fictional mini spec for the smoke set: YAML -> PDF -> gold `RequirementSet`.

The PDF imitates the CSI/UFGS layout so the M2 paragraph parser reads it. Every gold
requirement's `SourceRef` is located in that PDF by the M2 quote locator, never typed in.
Output is deterministic (reportlab `invariant=1`, fixed run metadata) so CI can compare hashes.
"""

from __future__ import annotations

import io
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field
from reportlab.lib.pagesizes import letter  # type: ignore[import-untyped]
from reportlab.pdfgen import canvas  # type: ignore[import-untyped]

from specproof.config import REPO_ROOT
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
    SourceRef,
)
from specproof.contracts.ids import req_id, stable_id
from specproof.errors import ParseFailedError
from specproof.ingest.locate import locate
from specproof.ingest.pipeline import ingest_bytes, load_pages, load_paragraphs
from specproof.store import Store
from specproof.vocab import load_severity

SMOKE_DIR = REPO_ROOT / "eval" / "datasets" / "smoke"
MINI_SPEC_YAML = SMOKE_DIR / "mini_spec.yaml"
MINI_SPEC_PDF = SMOKE_DIR / "mini_spec.pdf"
SMOKE_GOLD = SMOKE_DIR / "requirements.gold.json"
FIXED_TIME = datetime(2026, 12, 8, tzinfo=UTC)

_QUALIFIER = {
    Op.GE: Qualifier.MIN,
    Op.GT: Qualifier.MIN,
    Op.LE: Qualifier.MAX,
    Op.LT: Qualifier.MAX,
    Op.EQ: Qualifier.EXACT,
    Op.BETWEEN: Qualifier.RANGE,
    Op.SUPPORTS: Qualifier.RANGE,
}


class SpecParagraph(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    part: int
    lines: list[str] = Field(default_factory=list)


class SpecItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paragraph: str
    spec_text: str
    parameter: str
    category: ReqCategory
    op: Op
    value: float | None = None
    value_max: float | None = None
    unit: str | None = None
    kind: QuantityKind = QuantityKind.OTHER
    allowed_values: list[str] = Field(default_factory=list)
    conditions: list[Condition] = Field(default_factory=list)
    checkable: bool = True


class MiniSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    section: str
    title: str
    equipment_class: str | None = None
    project_id: str = "alpha"
    paragraphs: list[SpecParagraph]
    requirements: list[SpecItem]


class GoldBuildError(ParseFailedError):
    """A gold quote could not be located in the generated spec PDF."""


def load_mini_spec(path: Path = MINI_SPEC_YAML) -> MiniSpec:
    """Read the mini-spec YAML."""
    return MiniSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def spec_lines(spec: MiniSpec) -> list[str]:
    """The spec body as printed, one string per line."""
    out = [
        "SYNTHETIC: fictional mini specification written by the SpecProof team.",
        f"SECTION {spec.section}",
        spec.title,
        "",
    ]
    parts = {1: "GENERAL", 2: "PRODUCTS", 3: "EXECUTION"}
    part = 0
    for para in spec.paragraphs:
        if para.part != part:
            part = para.part
            out += [f"PART {part}   {parts.get(part, 'OTHER')}", ""]
        out.append(f"{para.id}   {para.title}")
        out += para.lines
        out += [r.spec_text for r in spec.requirements if r.paragraph == para.id]
        out.append("")
    out.append("-- End of Section --")
    return out


def render_mini_spec(spec: MiniSpec) -> bytes:
    """Deterministic PDF bytes of the mini spec."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter, invariant=1)
    c.setTitle(f"SECTION {spec.section} (SYNTHETIC)")
    c.setAuthor("SpecProof team (synthetic)")
    page = 1
    y = 740.0

    def footer() -> None:
        c.setFont("Helvetica", 8)
        c.drawString(72, 40, f"SECTION {spec.section}  Page {page}")

    for line in spec_lines(spec):
        if y < 72:
            footer()
            c.showPage()
            page += 1
            y = 740.0
        indent = 90 if line[:2] in {f"{ch}." for ch in "abcdefghijklmnop"} else 72
        c.setFont("Helvetica", 10)
        c.drawString(indent, y, line)
        y -= 14
    footer()
    c.showPage()
    c.save()
    return buf.getvalue()


def _target(item: SpecItem) -> Quantity | None:
    if item.value is None:
        return None
    phrase = item.spec_text.split(": ", 1)[-1].rstrip(".")
    return Quantity(
        text=phrase,
        value=item.value,
        value_max=item.value_max,
        unit=item.unit,
        kind=item.kind,
        qualifier=_QUALIFIER.get(item.op, Qualifier.UNSPECIFIED),
    )


def _plain(spec_text: str) -> str:
    head, _, rest = spec_text.partition(" ")
    return rest if len(head) == 2 and head.endswith(".") else spec_text


def build_gold(spec: MiniSpec, pdf: bytes, file_name: str = "mini_spec.pdf") -> RequirementSet:
    """Ingest the spec PDF into a temporary store and locate every gold quote in it."""
    sev = load_severity()
    with tempfile.TemporaryDirectory() as td:
        store = Store(Path(td))
        res = ingest_bytes(store, pdf, file_name, DocRole.SPEC, synthetic=True)
        info = res.info
        pages = load_pages(store, info.doc_id)
        paras = {p.paragraph_id: p for p in load_paragraphs(store, info.doc_id)}
    counters: dict[str, int] = {}
    reqs: list[Requirement] = []
    for item in spec.requirements:
        para = paras.get(item.paragraph)
        if para is None:
            raise GoldBuildError(f"paragraph {item.paragraph} not parsed from the mini spec")
        span = (para.page_start or 1, para.page_end or len(pages))
        hit = locate(pages, item.spec_text, span=span)
        if hit is None or hit.score < 100:
            raise GoldBuildError(f"quote not located: {item.spec_text!r}")
        counters[item.paragraph] = counters.get(item.paragraph, 0) + 1
        source = SourceRef(
            doc_id=info.doc_id,
            file_name=info.file_name,
            page=hit.page,
            paragraph_id=item.paragraph,
            quote=item.spec_text,
            bbox=[round(v, 2) for v in hit.bbox] if hit.bbox else None,
            match_score=hit.score,
        )
        reqs.append(
            Requirement(
                req_id=req_id(spec.section, item.paragraph, counters[item.paragraph]),
                spec_section=spec.section,
                paragraph_id=item.paragraph,
                text=_plain(item.spec_text),
                category=item.category,
                parameter=item.parameter,
                op=item.op,
                target=_target(item),
                allowed_values=item.allowed_values,
                conditions=item.conditions,
                checkable_from_product_data=item.checkable,
                severity=sev.severity_for(item.category, item.parameter),
                source=source,
            )
        )
    return RequirementSet(
        reqset_id=stable_id("rs", spec.project_id, spec.section, info.doc_id),
        project_id=spec.project_id,
        spec_section=spec.section,
        spec_title=spec.title,
        equipment_class=spec.equipment_class,
        spec_doc=info,
        requirements=reqs,
        paragraphs_scanned=len(paras),
        dropped_unverified=0,
        run=RunMeta(
            run_id=f"run_gold_{spec.section.replace(' ', '')}",
            started_at=FIXED_TIME,
            duration_ms=0,
            mode=LLMMode.REPLAY,
            warnings=[
                "gold set hand-written by the SpecProof team for a fictional mini spec; "
                "every quote located in the PDF by code"
            ],
        ),
    )


def build_mini_spec(
    yaml_path: Path = MINI_SPEC_YAML, out_dir: Path = SMOKE_DIR
) -> tuple[Path, Path, RequirementSet]:
    """Write `mini_spec.pdf` and `requirements.gold.json` into `out_dir`."""
    spec = load_mini_spec(yaml_path)
    pdf = render_mini_spec(spec)
    gold = build_gold(spec, pdf)
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / "mini_spec.pdf"
    gold_path = out_dir / "requirements.gold.json"
    pdf_path.write_bytes(pdf)
    gold_path.write_text(gold.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    return pdf_path, gold_path, gold
