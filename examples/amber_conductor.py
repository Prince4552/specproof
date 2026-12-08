"""A minimal "Amber" loop over MCP stdio: how Kaya's procurement agent would drive SpecProof.

    check_submittal -> if stamp C/D or schedule at risk -> find_equivalents -> draft_review

Every call is logged with its tool name, latency, run id and result id. find_equivalents is
not available in this build: the loop logs that and carries on, as Amber should.

Usage:
    uv run python examples/amber_conductor.py --reqset-id rqs_... --submittal path/to/R0.pdf
    uv run python examples/amber_conductor.py --example   # offline: uses the stored example
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters

log = logging.getLogger("amber")
REPO = Path(__file__).resolve().parents[1]


async def call(client: Client, tool: str, args: dict[str, Any]) -> dict[str, Any] | None:
    """Call one tool and log it; returns structuredContent, or None on a tool error."""
    t0 = time.perf_counter()
    res = await client.call_tool(tool, {"request": args} if args else {})
    ms = (time.perf_counter() - t0) * 1000
    if res.is_error:
        err = json.loads(res.content[0].text) if res.content else {}
        log.warning(
            "call %-20s %7.0f ms  ERROR %s: %s (retryable=%s)",
            tool,
            ms,
            err.get("code"),
            err.get("message"),
            err.get("retryable"),
        )
        return None
    sc = dict(res.structured_content or {})
    run_id = (sc.get("run") or {}).get("run_id", "-")
    id_keys = ("draft_id", "equiv_id", "backcheck_id", "report_id", "reqset_id")
    result_id = next((sc[k] for k in id_keys if k in sc), "-")
    log.info("call %-20s %7.0f ms  run=%s result=%s", tool, ms, run_id, result_id)
    for w in (sc.get("run") or {}).get("warnings", []):
        log.info("     warning: %s", w)
    return sc


async def amber(reqset_id: str | None, submittal: str | None, var_dir: str | None) -> int:
    env = {**os.environ, "PYTHONUTF8": "1"}
    if var_dir:
        env["SPECPROOF_VAR_DIR"] = var_dir
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "specproof.cli", "serve-mcp"], env=env, cwd=str(REPO)
    )
    async with Client(params, read_timeout_seconds=3600) as client:
        info = await call(client, "server_info", {})
        if info is None:
            return 1
        log.info("SpecProof %s, mode %s", info["version"], info["mode"])

        # 1. A submittal arrived: check it (or, offline, re-read the stored example report).
        if submittal and reqset_id:
            report = await call(
                client,
                "check_submittal",
                {"reqset_id": reqset_id, "submittal": {"path": submittal}},
            )
        else:
            from specproof.contracts.examples import example_compliance_report

            report = await call(
                client, "get_report", {"report_id": example_compliance_report().report_id}
            )
        if report is None:
            return 1
        stamp = report["stamp_recommendation"]
        at_risk = bool((report.get("schedule_impact") or {}).get("at_risk"))
        log.info(
            "stamp %s%s, at risk %s, coverage %s",
            stamp,
            " (provisional)" if report["stamp_provisional"] else "",
            at_risk,
            report["coverage"]["by_verdict"],
        )

        # 2. Failing or late: look for or-equal products (cut from this build; Amber logs it).
        if stamp in ("C", "D") or at_risk:
            eq = await call(client, "find_equivalents", {"reqset_id": report["reqset_id"]})
            if eq is None:
                log.info("find_equivalents unavailable: PM to source alternates manually")

        # 3. Draft the review for the PM; a person stamps and Amber sends after approval.
        draft = await call(client, "draft_review", {"report_id": report["report_id"]})
        if draft is None:
            return 1
        log.info(
            "draft ready: stamp %s (%s); awaiting human approval",
            draft["stamp"],
            draft["stamp_label"],
        )
        print(draft["transmittal_markdown"])
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--reqset-id")
    p.add_argument("--submittal")
    p.add_argument("--example", action="store_true", help="offline run on the stored example")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    var_dir = None
    if a.example or not (a.reqset_id and a.submittal):
        from specproof.mcp_server.engine import Engine
        from specproof.store import Store

        var_dir = tempfile.mkdtemp(prefix="amber-")
        Engine(Store(Path(var_dir) / "store")).seed_examples()
        log.info("example mode: stored the synthetic example report in %s", var_dir)
    return asyncio.run(amber(a.reqset_id, a.submittal, var_dir))


if __name__ == "__main__":
    raise SystemExit(main())
