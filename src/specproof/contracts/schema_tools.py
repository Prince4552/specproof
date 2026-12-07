"""Export JSON Schemas and check LLM output shapes against Claude structured-output limits.

Run:  uv run python -m specproof.contracts.schema_tools [out_dir]
"""

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from specproof.contracts import llm_io, mcp_io, models

FORBIDDEN_KEYWORDS = ("oneOf", "not", "patternProperties")
STRIPPED_BY_SDK = (
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minLength",
    "maxLength",
    "pattern",
    "maxItems",
)

REPORT_MODELS: tuple[type[BaseModel], ...] = (
    models.RequirementSet,
    models.ComplianceReport,
    models.BackCheckReport,
    models.EquivalentsReport,
    models.VendorMatrix,
    models.ReviewDraft,
    models.Evidence,
    models.ServerInfo,
    models.ErrorInfo,
    models.ProjectContext,
)
INPUT_MODELS: tuple[type[BaseModel], ...] = (
    mcp_io.ExtractRequirementsInput,
    mcp_io.CheckSubmittalInput,
    mcp_io.BackcheckInput,
    mcp_io.FindEquivalentsInput,
    mcp_io.CompareVendorsInput,
    mcp_io.DraftReviewInput,
    mcp_io.GetEvidenceInput,
    mcp_io.GetReportInput,
    mcp_io.IngestDocumentInput,
)


def _walk(node: Any, path: str = "#") -> Iterator[tuple[str, dict[str, Any]]]:
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            yield from _walk(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}/{i}")


def _refs(node: Any) -> set[str]:
    found: set[str] = set()
    for _, obj in _walk(node):
        ref = obj.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/$defs/"):
            found.add(ref.removeprefix("#/$defs/"))
    return found


def _has_cycle(defs: dict[str, Any]) -> bool:
    graph = {name: _refs(body) for name, body in defs.items()}
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(name: str) -> bool:
        if name in done:
            return False
        if name in visiting:
            return True
        visiting.add(name)
        cyclic = any(visit(n) for n in graph.get(name, ()) if n in graph)
        visiting.discard(name)
        done.add(name)
        return cyclic

    return any(visit(n) for n in graph)


def structured_output_issues(model: type[BaseModel]) -> tuple[list[str], list[str]]:
    """Return (blocking_issues, warnings) for using `model` as a structured output schema."""
    schema = model.model_json_schema()
    issues: list[str] = []
    warnings: list[str] = []
    if _has_cycle(schema.get("$defs", {})):
        issues.append("recursive $defs")
    for path, node in _walk(schema):
        for kw in FORBIDDEN_KEYWORDS:
            if kw in node and not path.endswith("/properties"):
                issues.append(f"{path}: uses '{kw}'")
        is_object = node.get("type") == "object" or "properties" in node
        if is_object and not path.endswith("/properties"):
            if node.get("additionalProperties", None) is not False:
                issues.append(f"{path}: object without additionalProperties=false")
            if "anyOf" in node:
                issues.append(f"{path}: anyOf alongside object keywords")
        for kw in STRIPPED_BY_SDK:
            if kw in node and not path.endswith("/properties"):
                warnings.append(f"{path}: '{kw}' is not enforced by the API (validated locally)")
    for name, body in schema.get("$defs", {}).items():
        props = body.get("properties", {})
        required = set(body.get("required", []))
        missing = sorted(set(props) - required)
        if missing:
            issues.append(
                f"$defs/{name}: optional fields {missing} (make them required + nullable)"
            )
    top_props = schema.get("properties", {})
    top_missing = sorted(set(top_props) - set(schema.get("required", [])))
    if top_missing:
        issues.append(f"#: optional fields {top_missing} (make them required + nullable)")
    return issues, warnings


def export_all(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    groups = {
        "reports": REPORT_MODELS,
        "inputs": INPUT_MODELS,
        "llm_io": llm_io.LLM_IO_MODELS,
    }
    for group, model_list in groups.items():
        for model in model_list:
            path = out_dir / group / f"{model.__name__}.schema.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n"
            path.write_bytes(text.encode("utf-8"))  # LF on every OS, so CI can diff schemas/
            written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    out = Path(args[0]) if args else Path("schemas")
    paths = export_all(out)
    bad = 0
    for model in llm_io.LLM_IO_MODELS:
        issues, _ = structured_output_issues(model)
        for issue in issues:
            bad += 1
            print(f"[structured-output] {model.__name__}: {issue}", file=sys.stderr)
    print(f"wrote {len(paths)} schemas to {out}/ ; structured-output issues: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
