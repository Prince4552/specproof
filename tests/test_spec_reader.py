"""SpecReader (M4) with FakeLLM and a reportlab spec: verify/drop, overrides, flags, PART tags."""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
from typing import Any

import pytest

from specproof.config import Settings
from specproof.contracts import LLMMode, Op, QuantityKind, ReqCategory, RequirementSet
from specproof.contracts.enums import Qualifier
from specproof.contracts.llm_io import RequirementDraft, RequirementDraftBatch
from specproof.ingest.models import PageData
from specproof.ingest.spec_paragraphs import parse_spec
from specproof.llm.cache import LLMCache
from specproof.llm.fake import FakeLLM
from specproof.llm.gateway import LLMGateway
from specproof.llm.provider import ChatRequest
from specproof.spec_reader import overrides as ov_mod
from specproof.spec_reader.normalize import allowed_for, canonical_parameter, decide_op
from specproof.spec_reader.overrides import OverrideChoice, apply_choices
from specproof.spec_reader.review import curate, to_markdown, write_gold
from specproof.spec_reader.units import to_quantity
from specproof.store import Store
from specproof.vocab import load_vocab

SPEC = """SECTION 99 99 98
SYNTHETIC SWITCHGEAR (TEST ONLY)
PART 1   GENERAL
1.1   PRODUCT DATA
Submit catalog data showing the short-circuit rating.
1.2   DELIVERY
Deliver equipment in crates.
PART 2   PRODUCTS
2.1   RATINGS
a.  Voltage rating:  [480Y/277][208Y/120] volts AC.
b.  Short-circuit current rating:  65,000 rms symmetrical amperes minimum.
c.  Main bus:  as indicated.
2.2   LISTING
Switchgear must be listed to UL 1558 and IEEE C37.20.1.
[2.3   OPTIONAL HEATER
Provide a heater of 250 watts.
]PART 3   EXECUTION
3.1   INSTALLATION
Install per the manufacturer instructions and the drawings.
-- End of Section --
"""


def make_pdf(path: Path, text: str = SPEC) -> Path:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter, invariant=1)
    y = 740
    for line in text.splitlines():
        c.drawString(72, y, line)
        y -= 14
    c.save()
    path.write_bytes(buf.getvalue())
    return path


def draft(pid: str, quote: str, **kw: Any) -> RequirementDraft:
    base: dict[str, Any] = {
        "paragraph_id": pid,
        "quote": quote,
        "text": kw.pop("text", quote[:40]),
        "category": ReqCategory.ELECTRICAL_RATING,
        "parameter": "x",
        "op": Op.EXISTS,
        "value_text": None,
        "value": None,
        "value_max": None,
        "unit": None,
        "qualifier": Qualifier.UNSPECIFIED,
        "allowed_values": [],
        "conditions": [],
        "mandatory": True,
        "checkable_from_product_data": True,
        "ambiguity": [],
    }
    return RequirementDraft(**(base | kw))


def responder(req: ChatRequest, model: type) -> RequirementDraftBatch:
    user = req.messages[0]["content"]
    overridden = "[480Y/277]" not in user
    volt_quote = (
        "Voltage rating: 480Y/277 volts AC"
        if overridden
        else "Voltage rating: [480Y/277][208Y/120] volts AC"
    )
    drafts = [
        draft(
            "1.1",
            "Submit catalog data showing the short-circuit rating",
            parameter="product_data",
        ),
        draft(
            "2.1",
            volt_quote,
            parameter="rated voltage",
            op=Op.ONE_OF,
            value_text="480Y/277 volts AC",
            value=480,
            unit="V",
        ),
        draft(
            "2.1",
            "Short-circuit current rating: 65,000 rms symmetrical amperes minimum",
            parameter="short_circuit_rating_ka",
            op=Op.EQ,
            value_text="65,000 rms symmetrical amperes",
            value=65000,
            unit="A",
        ),
        # not in the document: dropped
        draft(
            "2.1",
            "Short-circuit current rating: 100,000 rms symmetrical amperes",
            value_text="100,000 amperes",
            value=100000,
            unit="A",
        ),
        # number in value_text missing from the quote: dropped
        draft("2.1", "Main bus: as indicated", value_text="42 kA", value=42, unit="kA"),
        draft("2.1", "Main bus: as indicated", parameter="main_bus_ampacity", op=Op.EXISTS),
        draft(
            "2.2",
            "listed to UL 1558 and IEEE C37.20.1",
            category=ReqCategory.SAFETY_LISTING,
            parameter="listings",
            op=Op.CONTAINS_ALL,
            allowed_values=["UL 1558", "IEEE C37.20.1"],
        ),
        # paragraph not in this batch: dropped
        draft("9.9", "Deliver equipment in crates"),
    ]
    if "PARAGRAPH 2.3" in user:
        drafts.append(
            draft(
                "2.3",
                "Provide a heater of 250 watts",
                value_text="250 watts",
                value=250,
                unit="W",
                parameter="heater",
            )
        )
    return RequirementDraftBatch(requirements=drafts, skipped_paragraph_ids=[], notes=None)


def write_overrides(root: Path, status: str, approved_by: str | None = None) -> None:
    d = root / "alpha"
    d.mkdir(parents=True, exist_ok=True)
    data = {
        "status": status,
        "approved_by": approved_by,
        "sections": {
            "99 99 98": {
                "choices": [
                    {
                        "paragraph_id": "2.1",
                        "original_text": "[480Y/277][208Y/120]",
                        "chosen_text": "480Y/277",
                        "rationale": "test",
                    }
                ]
            }
        },
    }
    (d / "spec_overrides.yaml").write_text(json.dumps(data), encoding="utf-8")


def run_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: str | None
) -> tuple[RequirementSet, FakeLLM, Store]:
    projects = tmp_path / "projects"
    projects.mkdir(parents=True, exist_ok=True)
    if status is not None:
        write_overrides(projects, status, "reviewer" if status == "approved" else None)
    monkeypatch.setattr(ov_mod, "PROJECTS_DIR", projects)
    s = Settings(_env_file=None, var_dir=tmp_path / "var", provider="fake")  # type: ignore[call-arg]
    fake = FakeLLM({"spec_extract": responder})
    gw = LLMGateway(s, provider=fake, mode=LLMMode.LIVE, cache=LLMCache(s.cache_dir, None))
    from specproof.spec_reader.pipeline import extract_requirements

    pdf = make_pdf(tmp_path / "spec.pdf")
    rs = asyncio.run(extract_requirements(pdf, gateway=gw, project_id="alpha"))
    return rs, fake, Store(s.store_dir)


def by_param(rs: RequirementSet, name: str) -> list:  # type: ignore[type-arg]
    return [r for r in rs.requirements if r.parameter == name]


def test_verified_vs_dropped_and_part_tags(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rs, fake, store = run_reader(tmp_path, monkeypatch, "approved")
    assert rs.spec_section == "99 99 98"
    assert rs.dropped_unverified == 3
    assert store.exists("reqsets", rs.reqset_id)
    # PART 1 delivery paragraph is not sent; the optional heater was not chosen -> skipped
    user = fake.calls_for("spec_extract")[0].request.messages[0]["content"]
    assert "PARAGRAPH 1.1" in user and "PARAGRAPH 1.2" not in user
    assert "PARAGRAPH 2.3" not in user and "PARAGRAPH 3.1" not in user
    assert not by_param(rs, "heater")
    # every quote was located on the page and is page text
    for r in rs.requirements:
        assert r.source.page == 1 and r.source.match_score >= 92
    sccr = by_param(rs, "short_circuit_rating")[0]
    assert sccr.op == Op.GE  # code decides from "minimum"
    assert sccr.target is not None and sccr.target.kind == QuantityKind.CURRENT
    assert sccr.target.norm_value == 65000 and sccr.severity.value == "critical"
    assert sccr.req_id.startswith("999998/2.1#")
    # PART 1 product data -> documentation; PART 3 listed, not checkable, without model call
    doc = by_param(rs, "product_data")[0]
    assert doc.category == ReqCategory.DOCUMENTATION
    part3 = [r for r in rs.requirements if r.paragraph_id == "3.1"]
    assert len(part3) == 1 and not part3[0].checkable_from_product_data
    assert "drawing" not in part3[0].ambiguity  # flags only from known set
    # compound listing split into atomic requirements sharing one quote
    listings = by_param(rs, "listings")
    assert [r.allowed_values for r in listings] == [["UL 1558"], ["IEEE C37.20.1"]]
    assert listings[0].source.quote == listings[1].source.quote
    assert "as_indicated" in by_param(rs, "main_bus_ampacity")[0].ambiguity


def test_approved_overrides_applied_with_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rs, _, _ = run_reader(tmp_path, monkeypatch, "approved")
    assert len(rs.overrides_applied) == 1
    o = rs.overrides_applied[0]
    assert o.chosen_text == "480Y/277" and o.approved_by == "reviewer"
    volt = by_param(rs, "system_voltage")[0]
    assert "unresolved_bracket" not in volt.ambiguity
    # the stored quote is the page text (with the brackets), never the substituted text
    assert "[480Y/277][208Y/120]" in volt.source.quote
    assert "overrides not human-approved" not in rs.run.warnings


def test_autopilot_overrides_warn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rs, _, _ = run_reader(tmp_path, monkeypatch, "draft-autopilot")
    assert len(rs.overrides_applied) == 1
    assert "overrides not human-approved" in rs.run.warnings


def test_draft_overrides_not_applied_and_brackets_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rs, _, _ = run_reader(tmp_path, monkeypatch, "draft")
    assert rs.overrides_applied == []
    assert any("not applied" in w for w in rs.run.warnings)
    volt = by_param(rs, "system_voltage")[0]
    assert "unresolved_bracket" in volt.ambiguity
    # without project choices, optional paragraphs are still read
    assert by_param(rs, "heater")


def test_no_overrides_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rs, _, _ = run_reader(tmp_path, monkeypatch, None)
    assert rs.overrides_applied == [] and len(rs.requirements) >= 5


def test_reqset_id_is_deterministic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a, _, _ = run_reader(tmp_path / "a", monkeypatch, "approved")
    b, _, _ = run_reader(tmp_path / "b", monkeypatch, "approved")
    assert a.reqset_id == b.reqset_id and a.reqset_id.startswith("rqs_")


def test_markdown_and_curation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rs, _, _ = run_reader(tmp_path, monkeypatch, "approved")
    md = to_markdown(rs)
    assert "| req_id |" in md and "## Ambiguities" in md
    drop = rs.requirements[0].req_id
    cur = curate(rs, [drop])
    assert len(cur.requirements) == len(rs.requirements) - 1
    out = write_gold(cur, tmp_path / "gold" / "99-99-98" / "requirements.gold.json", [drop], "x")
    assert RequirementSet.model_validate_json(out.read_text(encoding="utf-8"))
    note = (out.parent / "CURATION.md").read_text(encoding="utf-8")
    assert "curated_by: build-agent" in note and "human_spot_check: pending" in note
    with pytest.raises(ValueError):
        curate(rs, ["nope"])


# -- units, overrides, ops ---------------------------------------------------------------------


def test_units_never_cross_power_kinds() -> None:
    assert to_quantity("750 kVA", 750, None, "kVA").kind == QuantityKind.APPARENT_POWER
    kw = to_quantity("675 kW", 675, None, "kW")
    assert kw.kind == QuantityKind.REAL_POWER and kw.norm_value == 675000 and kw.norm_unit == "W"
    assert to_quantity("10 kvar", 10, None, "kvar").kind == QuantityKind.REACTIVE_POWER
    t = to_quantity("77 F", 77, None, "degrees F")
    assert t.kind == QuantityKind.TEMPERATURE and t.norm_value == pytest.approx(25)
    mm = to_quantity("6.35 mm", 6.35, None, "mm")
    assert mm.norm_unit == "m" and mm.norm_value == pytest.approx(0.00635)
    assert to_quantity("65 kA", 65, None, "kA").norm_value == 65000
    assert to_quantity("5 percent", 5, None, "percent").kind == QuantityKind.RATIO


def test_override_matching_keep_omit_prefix() -> None:
    from specproof.ingest.models import Paragraph

    text = "Rated[ as shown] at [_____] volts.\n[\nProvide a long optional sentence here.\n]"
    para = Paragraph(paragraph_id="2.1", part=2, title="T", text=text, page_start=1, page_end=1)
    from specproof.ingest.spec_paragraphs import find_brackets

    para.brackets = find_brackets(text)
    choices = [
        OverrideChoice(paragraph_id="2.1", original_text="[ as shown]", chosen_text="<omit>"),
        OverrideChoice(paragraph_id="2.1", original_text="[_____]", chosen_text="480"),
        OverrideChoice(
            paragraph_id="2.1", original_text="[ Provide a long...", chosen_text="<keep>"
        ),
    ]
    eff = apply_choices(para, choices, "me")
    assert eff.text == "Rated at 480 volts.\n Provide a long optional sentence here."
    s = eff.text.index("480")
    o0, o1 = eff.original_span(s, s + 3)
    assert text[o0:o1] == "[_____]"
    assert len(eff.applied) == 3 and eff.applied[1].approved_by == "me"


def test_decide_op_and_vocab() -> None:
    d = draft("2.1", "not exceeding 5 percent", value_text="5 percent", value=5, unit="%",
              op=Op.EQ)  # fmt: skip
    assert decide_op(d, d.quote) == Op.LE
    d2 = draft("2.1", "94 to 96 percent", value=94, value_max=96, unit="%")
    assert decide_op(d2, d2.quote) == Op.BETWEEN
    d3 = draft("2.1", "UL 1558", allowed_values=["UL 1558"], op=Op.EXISTS)
    assert decide_op(d3, d3.quote) == Op.ONE_OF
    d4 = draft("2.1", "Arc-resistant Type 2B", value_text="Arc-resistant Type 2B", op=Op.EQ)
    assert decide_op(d4, d4.quote) == Op.ONE_OF and allowed_for(d4) == ["Arc-resistant Type 2B"]
    vocab = load_vocab()
    assert canonical_parameter("short_circuit_rating_ka", vocab) == "short_circuit_rating"
    assert canonical_parameter("Rated Voltage", vocab) == "system_voltage"
    assert canonical_parameter("frobnicator_level", vocab) == "frobnicator_level"


def test_part_line_with_glued_bracket_ends_optional_paragraph() -> None:
    _, paras = parse_spec([PageData(page=1, text=SPEC)])
    by = {p.paragraph_id: p for p in paras}
    assert by["2.3"].text.rstrip().endswith("]") and by["3.1"].part == 3


@pytest.mark.data
def test_real_ufgs_switchgear_structure() -> None:
    from specproof.config import get_settings
    from specproof.ingest.pdf import parse_pdf

    path = get_settings().data_dir / "UFGS-26-23-00.pdf"
    if not path.exists():
        pytest.skip("UFGS-26-23-00.pdf not downloaded")
    meta, paras = parse_spec(parse_pdf(path))
    assert meta.section == "26 23 00"
    assert any(p.paragraph_id == "3.1" and p.part == 3 for p in paras)
    assert len({p.paragraph_id for p in paras if p.part == 2}) >= 35
