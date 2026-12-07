"""Contract tests: examples validate, round-trip, schemas export, LLM shapes are API-safe."""

import json
import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from specproof.contracts import (
    STAMP_LABELS,
    ComplianceReport,
    DocumentRef,
    Stamp,
    Verdict,
)
from specproof.contracts.examples import ALL_EXAMPLES, example_compliance_report
from specproof.contracts.ids import doc_id_from_sha256, req_id, stable_id
from specproof.contracts.llm_io import LLM_IO_MODELS
from specproof.contracts.schema_tools import export_all, structured_output_issues


@pytest.mark.parametrize("name", sorted(ALL_EXAMPLES))
def test_examples_validate_and_round_trip(name: str) -> None:
    obj = ALL_EXAMPLES[name]()
    restored = type(obj).model_validate_json(obj.model_dump_json())
    assert restored == obj


def test_examples_are_marked_synthetic() -> None:
    report = example_compliance_report()
    assert report.submittal.synthetic is True
    assert "synthetic" in (report.vendor_as_stated or "").lower()


def test_report_forbids_unknown_fields() -> None:
    data = json.loads(example_compliance_report().model_dump_json())
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        ComplianceReport.model_validate(data)


def test_requires_human_approval_cannot_be_false() -> None:
    data = json.loads(example_compliance_report().model_dump_json())
    data["requires_human_approval"] = False
    with pytest.raises(ValidationError):
        ComplianceReport.model_validate(data)


def test_coverage_invariant_holds_in_example() -> None:
    report = example_compliance_report()
    assert report.coverage.unaccounted == 0
    assert report.coverage.findings_total == len(report.findings)


def test_document_ref_exactly_one() -> None:
    DocumentRef(path="a.pdf")
    with pytest.raises(ValidationError):
        DocumentRef()
    with pytest.raises(ValidationError):
        DocumentRef(path="a.pdf", url="https://example.com/a.pdf")
    with pytest.raises(ValidationError):
        DocumentRef(content_base64="AAAA")


def test_stamp_labels_complete() -> None:
    assert set(STAMP_LABELS) == set(Stamp)


def test_verdict_values_stable() -> None:
    assert [v.value for v in Verdict] == [
        "complies",
        "deviates",
        "missing",
        "needs_review",
        "not_applicable",
    ]


@pytest.mark.parametrize("model", LLM_IO_MODELS, ids=lambda m: m.__name__)
def test_llm_io_is_structured_output_safe(model: type) -> None:
    issues, _warnings = structured_output_issues(model)
    assert issues == []


def test_schema_export_writes_files() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        paths = export_all(Path(tmp))
        assert any(p.name == "ComplianceReport.schema.json" for p in paths)
        for p in paths:
            json.loads(p.read_text())


def test_ids_are_deterministic() -> None:
    assert stable_id("rpt", "a", "b") == stable_id("rpt", "a", "b")
    assert stable_id("rpt", "a", "b") != stable_id("rpt", "b", "a")
    assert doc_id_from_sha256("ab" * 32) == "doc_abababababababab"
    assert req_id("26 23 00", "2.2.1", 3) == "262300/2.2.1#3"
