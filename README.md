# SpecProof

**Proof-carrying spec compliance for long-lead data-center equipment.** Specialist agents that Kaya's Amber calls over MCP to check vendor submittals against the spec, with the quote from both documents behind every answer.

> Kaya AI Grand Challenge 2026 · Track 03: Vertical Agents · Students division
> Runs free and offline: every model call goes to a local open-weight model (Qwen3 8B via Ollama). No API key, no document leaves the machine.

## Why
A 480 V switchgear lineup or a UPS system can take most of a year to build. Reviewing its submittal means checking a long spec section against vendor product data line by line. A missed deviation surfaces at the factory test or on site, and every revise-and-resubmit cycle delays release for fabrication. SpecProof does the line-by-line work, proves every answer, and hands people only the items that need judgment.

## What it does

| Specialist | Question it answers | MCP tool | In this build |
|---|---|---|---|
| SpecReader | What exactly does this spec section require? | `extract_requirements` | yes |
| SubmittalCheck | Does this submittal comply, item by item, and what does that do to the schedule? | `check_submittal` | yes |
| BackCheck | Did the resubmittal fix the comments, and did anything regress? | `backcheck_submittal` | yes |
| ReviewDraft | What's the stamp, and what do we send back? | `draft_review` | yes |
| OrEqual | It fails or it's late: what else meets the spec? | `find_equivalents` | cut for time: the tool answers "not available in this build" |
| VendorMatrix | How do these vendors compare technically, and what did they exclude? | `compare_vendors` | cut for time, same |

Supporting tools: `ingest_document`, `get_evidence` (quote + highlighted page crop), `get_report`, `server_info`.

Every finding cites the spec paragraph and the submittal page (quote + highlighted box), carries a confidence score, and says `needs_review` instead of guessing.

## Quickstart (no API key needed)
```bash
git clone <repo-url> specproof && cd specproof
uv sync
uv run specproof demo --replay      # ~10 s: the Project Alpha story from recorded model answers
# or: bash scripts/demo_run.sh      # demo + MCP smoke + smoke evaluation, all keyless
```
The demo runs on our synthetic smoke set (fictional Vendor-X, labelled synthetic everywhere): SpecReader reads a spec section, SubmittalCheck reviews revision R0 (stamp C, provisional, with two deviations and two items handed to a person), ReviewDraft writes the transmittal, and BackCheck reviews resubmittal R1 against R0 (resolved, unresolved and regressed items). Open `var/demo/report.html` (`demo_out/report.html` with the script): every finding shows the spec quote and the highlighted submittal evidence.

Live, still free: install [Ollama](https://ollama.com), `ollama pull qwen3:8b`, `cp .env.example .env`, then:
```bash
uv run specproof fetch-data
uv run specproof extract-reqs "$SPECPROOF_DATA_DIR/raw/UFGS-26-23-00.pdf" --project alpha --out reqs.json
uv run specproof check --reqs reqs.json --submittal <vendor.pdf> --project alpha --package SWGR-480 --out report.json
```

## Use it from Amber, Claude Code or Claude Desktop (MCP)
```bash
claude mcp add --transport stdio --scope project specproof -- uv --directory /absolute/path/to/specproof run specproof serve-mcp
```
The repo ships `.mcp.json`, so Claude Code in this folder sees the server directly. Claude Desktop: `examples/mcp_configs/claude_desktop.json`. HTTP: `uv run specproof serve-mcp --http --port 8765` (set `SPECPROOF_MCP_TOKEN`). Every tool returns typed JSON (`outputSchema` + `structuredContent`); `needs_review` tells Amber when to bring in a person. A minimal Amber loop: `examples/amber_conductor.py`. Contracts: `docs/CONTRACTS.md`, `docs/MCP.md`.

## Results
<!-- RESULTS:START -->
TODO(M7/M11): generated from eval/reports/<date>/metrics.json. Test split, real documents and held-out class shown separately, with n and 95% intervals, against the one-shot baseline.
<!-- RESULTS:END -->

## Models, cost and latency
<!-- COST:START -->
TODO(M10): models per role, mean cost per submittal, p50/p95 latency, measured on the dev split.
<!-- COST:END -->

## How it works
The model reads; code decides; nothing is said without a located quote. Details: `docs/ARCHITECTURE.md`.
1. SpecReader turns the spec into atomic requirements, each verified against the page.
2. SubmittalCheck retrieves evidence, extracts values with quotes, verifies them on the page, normalizes units within one quantity kind (never kW ↔ kVA), and decides comparisons in code.
3. Confidence comes from explainable factors; below a calibrated threshold the item goes to a person.
4. Stamp, reviewer comments and schedule impact follow from the findings; a person approves.

## Trust and safety
- 100% requirement coverage, enforced by tests.
- An entity guard removes anything not backed by a verified quote.
- Hidden or instruction-like text in vendor PDFs is flagged and can't flip code-decided verdicts.
- Findings about manufacturer documents apply only to the cited revision.
- `SECURITY.md` has the threat model.

## Data
Public US federal guide specs (UFGS) and public manufacturer documents, fetched by URL and hashed, never redistributed; our own synthetic submittals with seeded faults; two-person labels on real documents. See `docs/DATASET.md`.

## Project layout
See `CLAUDE.md` (repo map) and `docs/ARCHITECTURE.md` §2.

## Roadmap
`docs/ROADMAP.md`: private mode measured on open-weight models, BidScope (technical bid leveling), web-verified equivalents, drawings, Procore/ACC integration.

## Team
Priyanshu Singh. Built with Claude Code. (College line: to be confirmed by the team.)

## License
Apache-2.0 (see `LICENSE`).
