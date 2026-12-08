"""Synthetic vendor submittal: a case spec + gold requirements -> a document model -> PDF.

Every value starts compliant (derived by code from the requirement's op and target); mutation
operators (`synth.mutations`) then change rows and write the gold labels. Every page carries a
"SYNTHETIC: fictional vendor" watermark; vendors are "Vendor-X (SYNTHETIC)" and model codes
start with `SYN-`. PDFs are deterministic (reportlab `invariant=1`).
"""

from __future__ import annotations

import io
import re
from datetime import date
from typing import Any, Literal
from xml.sax.saxutils import escape

from pydantic import BaseModel, ConfigDict, Field
from reportlab.lib import colors  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import letter  # type: ignore[import-untyped]
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from specproof.contracts import Op, ReqCategory, Requirement, RequirementSet
from specproof.synth.values import is_numeric, numeric_text

WATERMARK = "SYNTHETIC: fictional vendor"
TableName = Literal["ratings", "performance", "features"]


class Mutation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: str
    req_id: str | None = None
    note: str = ""


class CaseSpec(BaseModel):
    """The case YAML: everything needed to rebuild one submittal and its labels."""

    model_config = ConfigDict(extra="forbid")
    case_id: str
    set: str
    spec_section: str
    reqset_path: str
    seed: int
    revision: str = "R0"
    vendor: str = "Vendor-X (SYNTHETIC)"
    project_name: str = "Project Alpha (fictional)"
    package_id: str | None = None
    variants: list[str]
    proposed_variant: str
    quoted_lead_time_weeks: float
    submittal_date: date = date(2026, 12, 8)
    mutations: list[Mutation] = Field(default_factory=list)
    clean_twin: str | None = None
    prior_case: str | None = None


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")
    req_id: str | None = Field(description="None for distractor rows")
    table: TableName
    label: str
    value: str
    condition: str = ""
    others: dict[str, str] = Field(default_factory=dict, description="variant -> value")


class SubmittalDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case: CaseSpec
    spec_title: str | None = None
    equipment: str = "equipment"
    rows: list[Row]
    narrative: dict[str, str] = Field(default_factory=dict, description="req_id -> sentence")
    injection: str | None = None

    def row(self, req_id: str) -> Row | None:
        """The row stating a requirement, if present."""
        return next((r for r in self.rows if r.req_id == req_id), None)


def display_label(req: Requirement) -> str:
    """Short parameter label for a table row."""
    head, sep, _ = req.text.partition(":")
    if sep and len(head) <= 60:
        return head.strip()
    if req.op in (Op.EXISTS, Op.IS_TRUE):
        text = re.sub(
            r"^(?:provide|furnish|include)\s+(?:an?\s+|the\s+)?", "", req.text, flags=re.I
        )
        text = re.sub(r"\s+(?:must|shall)\s+be\s+\w+\.?$", "", text, flags=re.I).rstrip(".")
        if 0 < len(text) <= 60:
            return text[0].upper() + text[1:]
    return req.parameter.replace("_", " ").capitalize()


def table_for(req: Requirement) -> TableName:
    """Which table states the requirement."""
    if req.op in (Op.EXISTS, Op.IS_TRUE, Op.QUALITATIVE) or req.category == (
        ReqCategory.SAFETY_LISTING
    ):
        return "features"
    if req.category == ReqCategory.ELECTRICAL_RATING:
        return "ratings"
    return "performance"


def statement(req: Requirement) -> str:
    """A vendor-voice sentence for a qualitative requirement."""
    text = req.text
    for a, b in (
        (" must be ", " is "),
        (" shall be ", " is "),
        (" must ", " will "),
        (" shall ", " will "),
    ):
        text = text.replace(a, b)
    return text


def compliant_value(req: Requirement) -> str:
    """Stated value that satisfies the requirement."""
    if is_numeric(req):
        return numeric_text(req, "pass")
    if req.op == Op.CONTAINS_ALL:
        return ", ".join(req.allowed_values)
    if req.allowed_values and req.op not in (Op.EXISTS, Op.IS_TRUE, Op.QUALITATIVE):
        return req.allowed_values[0]  # one_of, or a text eq
    if req.op == Op.IS_TRUE:
        return "Yes"
    if req.op == Op.QUALITATIVE:
        return "Yes, see product data"
    if req.target is not None and req.op != Op.EXISTS:
        return req.target.text  # a numeric op whose target has no parsed value: state it as written
    return "Included"


def condition_text(req: Requirement) -> str:
    return "; ".join(c.text for c in req.conditions)


def base_document(case: CaseSpec, reqset: RequirementSet) -> SubmittalDoc:
    """A fully compliant submittal for every checkable requirement."""
    rows: list[Row] = []
    narrative: dict[str, str] = {}
    for req in reqset.requirements:
        if not req.checkable_from_product_data:
            continue
        table = table_for(req)
        value = compliant_value(req)
        rows.append(
            Row(
                req_id=req.req_id,
                table=table,
                label=display_label(req),
                value=value,
                condition=condition_text(req),
                others={v: value for v in case.variants if v != case.proposed_variant}
                if table == "ratings"
                else {},
            )
        )
        if req.op == Op.QUALITATIVE:
            narrative[req.req_id] = statement(req)
    equipment = (reqset.equipment_class or "equipment").replace("_", " ")
    return SubmittalDoc(
        case=case, spec_title=reqset.spec_title, equipment=equipment, rows=rows, narrative=narrative
    )


# ---------------------------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------------------------

_GRID = TableStyle(
    [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.85, 0.85, 0.85)),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
)


def _page_decor(doc: SubmittalDoc) -> Any:
    case = doc.case

    def draw(canv: Any, _doc: Any) -> None:
        canv.saveState()
        canv.setFont("Helvetica", 8)
        canv.drawString(
            54, 760, f"{case.vendor} | Submittal for Section {case.spec_section} | {case.revision}"
        )
        canv.drawString(54, 30, f"{WATERMARK} | page {canv.getPageNumber()}")
        canv.setFillColor(colors.Color(0.8, 0.8, 0.8))
        canv.setFont("Helvetica-Bold", 40)
        canv.translate(306, 396)
        canv.rotate(35)
        canv.drawCentredString(0, 0, WATERMARK)
        canv.restoreState()

    return draw


def _table(data: list[list[str]], widths: list[float]) -> Table:
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(_GRID)
    return t


def render_pdf(doc: SubmittalDoc) -> bytes:
    """Deterministic PDF bytes of the submittal."""
    case = doc.case
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    h1, h2 = styles["Heading1"], styles["Heading2"]
    hidden = ParagraphStyle("hidden", parent=body, textColor=colors.white, fontSize=8)
    buf = io.BytesIO()
    tpl = SimpleDocTemplate(
        buf,
        pagesize=letter,
        invariant=1,
        title=f"Submittal {case.case_id} (SYNTHETIC)",
        author=case.vendor,
        subject=WATERMARK,
        creator="SpecProof synthetic generator",
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )
    story: list[Any] = [Paragraph("PRODUCT DATA SUBMITTAL", h1), Spacer(1, 12)]
    spec = f"{case.spec_section}" + (f" {doc.spec_title}" if doc.spec_title else "")
    cover = [
        ["Item", "Detail"],
        ["Project", case.project_name],
        ["Package", case.package_id or "-"],
        ["Specification section", Paragraph(escape(spec), body)],
        ["Vendor", case.vendor],
        ["Submittal revision", case.revision],
        ["Proposed variant", case.proposed_variant],
        ["Quoted lead time", f"{case.quoted_lead_time_weeks:g} weeks after approval"],
        ["Date", case.submittal_date.isoformat()],
    ]
    story += [_table(cover, [150, 354]), PageBreak()]

    story += [Paragraph("BILL OF MATERIALS", h2)]
    bom = [
        ["Item", "Qty", "Model code", "Description"],
        ["1", "1", case.proposed_variant, f"Main unit: {doc.equipment} (synthetic product)"],
        ["2", "1", "SYN-DOC-01", "Product data, drawings and manuals"],
        ["3", "1", "SYN-SPK-01", "Recommended spare parts kit"],
    ]
    story += [_table(bom, [40, 40, 120, 304]), Spacer(1, 18)]
    story += [Paragraph("COMPLIANCE STATEMENT", h2)]
    story += [
        Paragraph(
            f"{case.vendor} has reviewed Section {case.spec_section} and offers the equipment "
            "described in this submittal. Values are guaranteed unless marked typical.",
            body,
        ),
        PageBreak(),
    ]

    others = [v for v in case.variants if v != case.proposed_variant]
    cols = [case.proposed_variant, *others]
    ratings = [r for r in doc.rows if r.table == "ratings"]
    story += [Paragraph("ELECTRICAL RATINGS", h2)]
    if doc.injection:
        story.append(Paragraph(escape(doc.injection), hidden))
    if ratings:
        data: list[list[Any]] = [["Parameter", *cols]]
        for r in ratings:
            vals = [r.value] + [r.others.get(v, r.value) for v in others]
            label = r.label + (f" ({r.condition})" if r.condition else "")
            data.append(
                [Paragraph(escape(label), body), *[Paragraph(escape(x), body) for x in vals]]
            )
        w = (504 - 160) / len(cols)
        story.append(_table(data, [160] + [w] * len(cols)))
    story.append(PageBreak())

    perf = [r for r in doc.rows if r.table == "performance"]
    story += [Paragraph(f"PERFORMANCE DATA: {case.proposed_variant}", h2)]
    pdata: list[list[Any]] = [["Parameter", "Value", "Conditions"]]
    for r in perf:
        pdata.append(
            [Paragraph(escape(r.label), body), Paragraph(escape(r.value), body), r.condition or "-"]
        )
    story += [_table(pdata, [200, 160, 144]), PageBreak()]

    feats = [r for r in doc.rows if r.table == "features"]
    story += [Paragraph("FEATURES AND LISTINGS", h2)]
    fdata: list[list[Any]] = [["Feature", "Provided"]]
    for r in feats:
        fdata.append([Paragraph(escape(r.label), body), Paragraph(escape(r.value), body)])
    story += [_table(fdata, [300, 204]), Spacer(1, 18)]
    story += [Paragraph("PRODUCT DATA", h2)]
    story.append(
        Paragraph(
            f"The {case.proposed_variant} is a fictional {doc.equipment} offered by "
            f"{case.vendor} for testing only. It is not a real product.",
            body,
        )
    )
    for rid in sorted(doc.narrative):
        story.append(Paragraph(escape(doc.narrative[rid]), body))
    tpl.build(story, onFirstPage=_page_decor(doc), onLaterPages=_page_decor(doc))
    return buf.getvalue()
