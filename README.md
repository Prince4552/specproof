# SpecProof

**Proof-carrying spec compliance for long-lead data-center equipment.** Specialist agents that Kaya's Amber calls over MCP to check vendor submittals against the spec, with the quote from both documents behind every answer.

> Kaya AI Grand Challenge 2026 · Track 03: Vertical Agents · Students division
> Status: under construction. This README is finished in milestone M10; sections marked TODO are filled by the build.

## Why
A 480 V switchgear lineup or a UPS system can take most of a year to build. Reviewing its submittal means checking a long spec section against vendor product data line by line. A missed deviation surfaces at the factory test or on site, and every revise-and-resubmit cycle delays release for fabrication. SpecProof does the line-by-line work, proves every answer, and hands people only the items that need judgment.

## What it does

| Specialist | Question it answers | MCP tool |
|---|---|---|
| SpecReader | What exactly does this spec section require? | `extract_requirements` |
| SubmittalCheck | Does this submittal comply, item by item, and what does that do to the schedule? | `check_submittal` |
| BackCheck | Did the resubmittal fix the comments, and did anything regress? | `backcheck_submittal` |
| OrEqual | It fails or it's late: what else meets the spec? | `find_equivalents` |
| VendorMatrix | How do these vendors compare technically, and what did they exclude? | `compare_vendors` |
| ReviewDraft | What's the stamp, and what do we send back? | `draft_review` |

Every finding cites the spec paragraph and the submittal page (quote + highlighted box), carries a confidence score, and says `needs_review` instead of guessing.

## Quickstart (no API key needed)
```bash
git clone <repo-url> specproof && cd specproof
uv sync
uv run specproof demo --replay      # TODO(M8): Project Alpha demo from recorded model responses
```
Live, still free: install Ollama, run `ollama pull qwen3:8b`, then `cp .env.example .env`:
```bash
uv run specproof fetch-data
uv run specproof extract-reqs "$SPECPROOF_DATA_DIR/raw/UFGS-26-23-00.pdf" --project alpha
uv run specproof check --reqs <reqset_id> --submittal <vendor.pdf> --project alpha --package SWGR-480
```

## Use it from Amber, Claude Code or Claude Desktop (MCP)
```bash
claude mcp add --transport stdio --scope project specproof -- uv --directory /absolute/path/to/specproof run specproof serve-mcp
```
Claude Desktop: see `examples/mcp_configs/claude_desktop.json`. Tool reference: `docs/API.md` (TODO M10) and `docs/CONTRACTS.md`.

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
TODO(M12): names, colleges.

## License
Apache-2.0 (see `LICENSE`).
