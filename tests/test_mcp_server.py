"""MCP server: tool list, output schemas, stub path, fake pipelines, errors (in-process)."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from starlette.testclient import TestClient

from specproof.contracts import examples as ex
from specproof.mcp_server.engine import TOOL_NAMES
from specproof.mcp_server.server import build_server, http_app
from specproof.store import Store

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "store")


async def _call(store: Store, name: str, args: dict[str, Any]) -> Any:
    async with Client(build_server(store)) as c:
        return await c.call_tool(name, args)


async def test_every_tool_listed_with_output_schema_and_description(store: Store) -> None:
    async with Client(build_server(store)) as c:
        tools = (await c.list_tools()).tools
    assert sorted(t.name for t in tools) == sorted(TOOL_NAMES)
    for t in tools:
        assert t.output_schema, t.name
        assert t.description and len(t.description) > 80, t.name
        if t.name not in ("find_equivalents", "compare_vendors"):
            assert "never a final approval" in t.description
            assert "needs_review" in t.description


async def test_server_info(store: Store) -> None:
    r = await _call(store, "server_info", {})
    assert not r.is_error
    assert r.structured_content["name"] == "specproof"
    assert "check_submittal" in r.structured_content["tools"]


async def test_stub_path_marks_warning_and_stores_report(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    import specproof.mcp_server.engine as engine

    monkeypatch.setattr(engine, "_lazy", lambda module, attr: None)  # force the stub path
    r = await _call(
        store,
        "check_submittal",
        {"request": {"reqset_id": "rqs_x", "submittal": {"path": "nope.pdf"}}},
    )
    assert not r.is_error
    sc = r.structured_content
    assert any(w.startswith("stub:") for w in sc["run"]["warnings"])
    got = await _call(store, "get_report", {"request": {"report_id": sc["report_id"]}})
    assert got.structured_content["report_id"] == sc["report_id"]
    d = await _call(store, "draft_review", {"request": {"report_id": sc["report_id"]}})
    assert d.structured_content["requires_human_approval"] is True
    assert "DRAFT" in d.structured_content["transmittal_markdown"]
    assert "STUB" in d.structured_content["transmittal_markdown"]


async def test_errors_are_errorinfo_json(store: Store) -> None:
    r = await _call(store, "get_report", {"request": {"report_id": "rpt_missing"}})
    assert r.is_error
    info = json.loads(r.content[0].text)
    assert info["code"] == "E_DOC_NOT_FOUND" and info["retryable"] is False
    r = await _call(store, "find_equivalents", {"request": {"reqset_id": "rqs_x"}})
    assert r.is_error and "not available" in json.loads(r.content[0].text)["message"]


async def test_fake_pipelines_are_used_when_present(
    store: Store, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def fake_check(reqset: Any, path: Path, **kw: Any) -> Any:
        calls.append(path.name)
        return ex.example_compliance_report().model_copy(
            update={"report_id": "rpt_fake000000000000"}
        )

    mod = types.ModuleType("specproof.check.pipeline")
    mod.check_submittal = fake_check  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "specproof.check", types.ModuleType("specproof.check"))
    monkeypatch.setitem(sys.modules, "specproof.check.pipeline", mod)
    rs = ex.example_requirement_set()
    store.save("reqsets", rs.reqset_id, rs)
    pdf = tmp_path / "sub.pdf"
    _write_pdf(pdf, "Short-circuit withstand rating: 65 kA, 480 V")
    r = await _call(
        store,
        "check_submittal",
        {"request": {"reqset_id": rs.reqset_id, "submittal": {"path": str(pdf)}}},
    )
    assert not r.is_error, r.content
    assert r.structured_content["report_id"] == "rpt_fake000000000000"
    assert not any(w.startswith("stub:") for w in r.structured_content["run"]["warnings"])
    assert calls and calls[0].startswith("original")
    assert store.exists("reports", "rpt_fake000000000000")


async def test_ingest_and_get_evidence(store: Store, tmp_path: Path) -> None:
    pdf = tmp_path / "sub.pdf"
    _write_pdf(pdf, "Short-circuit withstand rating: 65 kA, 480 V")
    r = await _call(
        store, "ingest_document", {"request": {"document": {"path": str(pdf)}, "role": "submittal"}}
    )
    assert not r.is_error, r.content
    doc_id = r.structured_content["doc_id"]
    e = await _call(
        store,
        "get_evidence",
        {"request": {"doc_id": doc_id, "page": 1, "quote": "withstand rating: 65 kA"}},
    )
    assert not e.is_error, e.content
    assert e.structured_content["image_png_base64"]


def test_http_bearer_token_required(store: Store) -> None:
    app = http_app(build_server(store), "s3cret")
    with TestClient(app) as client:
        assert client.post("/mcp", json={}).status_code == 401
        ok = client.post("/mcp", json={}, headers={"Authorization": "Bearer s3cret"})
        assert ok.status_code != 401


def _write_pdf(path: Path, text: str) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    c.drawString(72, 700, text)
    c.save()
