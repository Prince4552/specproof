#!/usr/bin/env bash
# SpecProof judge demo: keyless, offline, about 10 seconds.
# Every model answer comes from the committed replay fixtures (fixtures/llm_replay/):
# no API key, no network, no GPU. Run from the repository root.
set -euo pipefail

OUT="${1:-demo_out}"
export SPECPROOF_LLM_MODE=replay
export SPECPROOF_VAR_DIR="${SPECPROOF_VAR_DIR:-$OUT/var}"
export PYTHONUTF8=1

echo "== 1. install (uv) =="
uv sync --frozen

echo "== 2. Project Alpha story: SpecReader -> SubmittalCheck R0 -> ReviewDraft -> BackCheck R1 =="
uv run specproof demo --replay --out "$OUT"

echo "== 3. MCP server: list tools, check every outputSchema, call every tool =="
uv run specproof mcp-smoke

echo "== 4. smoke evaluation from the recorded run (synthetic cases, seeded faults) =="
uv run specproof eval run --set smoke --replay --date demo

echo
echo "Open $OUT/report.html in a browser: every finding links to the quoted spec line"
echo "and the highlighted submittal evidence. Transmittal draft: $OUT/transmittal.md"
