"""MCP smoke client: spawn `specproof serve-mcp` over stdio and exercise it like a real client.

Lists the tools, checks every tool publishes an `outputSchema`, then calls tools that need no
model (server_info, ingest_document, get_evidence, get_report, draft_review, error paths).
With `full=True` (default when the smoke set exists) it also runs extract_requirements,
check_submittal and backcheck_submittal on the smoke set in replay mode.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters

from specproof.config import REPO_ROOT

SMOKE_DIR = REPO_ROOT / "eval" / "datasets" / "smoke"


@dataclass
class SmokeResult:
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(passed for _, passed, _ in self.checks)

    def add(self, name: str, passed: bool, detail: str = "") -> None:
        self.checks.append((name, passed, detail))


def _pdf(path: Path) -> None:
    from reportlab.pdfgen import canvas  # type: ignore[import-untyped]

    c = canvas.Canvas(str(path))
    c.drawString(72, 700, "SMOKE TEST DOCUMENT (synthetic). Rated voltage: 480 V.")
    c.save()


def _err(result: Any) -> dict[str, Any]:
    try:
        return dict(json.loads(result.content[0].text))
    except (ValueError, IndexError, AttributeError):
        return {}


def _code(result: Any) -> str:
    return str(_err(result).get("code", "")) if result.is_error else ""


async def run_smoke(var_dir: Path | None = None, full: bool | None = None) -> SmokeResult:
    """Run the smoke checks against a freshly spawned stdio server; never calls a live model."""
    from specproof.contracts import examples as ex
    from specproof.mcp_server.engine import TOOL_NAMES, Engine
    from specproof.store import Store

    var_dir = var_dir or Path(tempfile.mkdtemp(prefix="specproof-smoke-"))
    store = Store(var_dir / "store")
    report_id = Engine(store).seed_examples()[0]
    full = SMOKE_DIR.joinpath("mini_spec.pdf").exists() if full is None else full
    env = {
        **os.environ,
        "SPECPROOF_LLM_MODE": "replay",
        "SPECPROOF_VAR_DIR": str(var_dir),
        "PYTHONUTF8": "1",
    }
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "specproof.cli", "serve-mcp"],
        env=env,
        cwd=str(REPO_ROOT),
    )
    res = SmokeResult()
    async with Client(params, read_timeout_seconds=120) as c:
        tools = (await c.list_tools()).tools
        names = sorted(t.name for t in tools)
        res.add("tools listed", names == sorted(TOOL_NAMES), ", ".join(names))
        for t in tools:
            res.add(f"outputSchema {t.name}", bool(t.output_schema))

        r = await c.call_tool("server_info", {})
        sc = r.structured_content or {}
        res.add("server_info", not r.is_error and sc.get("mode") == "replay", str(sc.get("mode")))

        pdf = var_dir / "smoke-doc.pdf"
        _pdf(pdf)
        r = await c.call_tool(
            "ingest_document",
            {"request": {"document": {"path": str(pdf)}, "role": "other"}},
        )
        doc_id = (r.structured_content or {}).get("doc_id", "")
        res.add("ingest_document", not r.is_error and bool(doc_id), doc_id)
        r = await c.call_tool(
            "get_evidence",
            {"request": {"doc_id": doc_id, "page": 1, "quote": "Rated voltage: 480 V"}},
        )
        res.add(
            "get_evidence",
            not r.is_error and bool((r.structured_content or {}).get("image_png_base64")),
        )

        r = await c.call_tool("get_report", {"request": {"report_id": report_id}})
        res.add("get_report", not r.is_error, report_id)
        r = await c.call_tool("draft_review", {"request": {"report_id": report_id}})
        sc = r.structured_content or {}
        res.add("draft_review", not r.is_error and sc.get("requires_human_approval") is True)

        r = await c.call_tool("get_report", {"request": {"report_id": "rpt_does_not_exist"}})
        res.add("error is ErrorInfo", r.is_error and _err(r).get("code") == "E_DOC_NOT_FOUND")
        for cut in ("find_equivalents", "compare_vendors"):
            args: dict[str, Any] = {"reqset_id": ex.example_requirement_set().reqset_id}
            if cut == "compare_vendors":
                args["documents"] = [
                    {"vendor_label": v, "document": {"doc_id": doc_id}} for v in ("A", "B")
                ]
            r = await c.call_tool(cut, {"request": args})
            res.add(f"{cut} says not available", r.is_error and "not available" in str(_err(r)))

        if full:
            await _full(c, res)
    return res


async def _full(c: Client, res: SmokeResult) -> None:
    """Model-backed tools on the smoke set (replay mode: answers must be recorded)."""
    from specproof.synth.labels import iter_cases, load_case

    r = await c.call_tool(
        "extract_requirements",
        {"request": {"spec": {"path": str(SMOKE_DIR / "mini_spec.pdf")}}},
    )
    res.add("extract_requirements", not r.is_error, _code(r))
    if r.is_error:
        return
    reqset_id = (r.structured_content or {})["reqset_id"]
    cases = [(p, load_case(p)) for p in iter_cases(SMOKE_DIR)]
    r0 = next(((p, lab) for p, lab in cases if not lab.prior_case), None)
    if r0 is None:
        res.add("smoke cases", False, "no R0 case")
        return
    r = await c.call_tool(
        "check_submittal",
        {"request": {"reqset_id": reqset_id, "submittal": {"path": str(r0[0] / r0[1].submittal)}}},
    )
    res.add("check_submittal", not r.is_error, _code(r))
    if r.is_error:
        return
    report_id = (r.structured_content or {})["report_id"]
    r1 = next(((p, lab) for p, lab in cases if lab.prior_case == r0[1].case_id), None)
    if r1 is not None:
        r = await c.call_tool(
            "backcheck_submittal",
            {
                "request": {
                    "prior_report_id": report_id,
                    "resubmittal": {"path": str(r1[0] / r1[1].submittal)},
                }
            },
        )
        res.add("backcheck_submittal", not r.is_error, _code(r))
