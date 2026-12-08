"""Real MCP client over stdio against a spawned server (offline, no model; ~10-20 s)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from specproof.config import REPO_ROOT
from specproof.mcp_server.smoke import run_smoke


def test_stdio_smoke(tmp_path: Path) -> None:
    res = asyncio.run(run_smoke(var_dir=tmp_path, full=False))
    failed = [(n, d) for n, ok, d in res.checks if not ok]
    assert res.ok, failed
    assert len(res.checks) >= 15


def test_mcp_configs_launch_serve_mcp() -> None:
    project = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
    desktop = json.loads(
        (REPO_ROOT / "examples" / "mcp_configs" / "claude_desktop.json").read_text(encoding="utf-8")
    )
    for cfg in (project, desktop):
        server = cfg["mcpServers"]["specproof"]
        assert server["command"] == "uv"
        assert server["args"][-2:] == ["specproof", "serve-mcp"]
