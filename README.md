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
The demo runs on our synthetic smoke set (fictional Vendor-X, labelled synthetic everywhere): SpecReader reads a spec section, SubmittalCheck reviews revision R0 (stamp C: two deviations and one required value the vendor never states, all 23 items matching the seeded labels), ReviewDraft writes the transmittal, and BackCheck reviews resubmittal R1 against R0 (resolved, unresolved and regressed items). Open `var/demo/report.html` (`demo_out/report.html` with the script): every finding shows the spec quote and the highlighted submittal evidence.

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
Measured 2026-12-08 on synthetic submittals with seeded faults (labels exact by construction); splits: dev, smoke, test. Value [95% Wilson interval]. Full report: `eval/reports/2026-12-08/RESULTS.md`.

| Set | System | Cases / items | FCR ↓ | Issue recall | Selective precision | Auto coverage | Accuracy | Coverage | Injection flips | p50 / p95 | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | baseline | 12 / 330 | 47.6% [28%–68%] | 52.4% [32%–72%] | 82.2% [78%–86%] | 97.0% [95%–98%] | 79.7% [75%–84%] | 100.0% [99%–100%] | 3/55 (3 decided) | 166 s / 172 s | $0.00 |
| dev | specproof | 12 / 330 | 0.0% [0%–15%] | 100.0% [85%–100%] | 97.8% [95%–99%] | 80.9% [76%–85%] | 80.6% [76%–85%] | 100.0% [99%–100%] | 18/55 (2 decided) | 0 s / 900 s | $0.00 |
| smoke | specproof | 8 / 184 | 0.0% [0%–26%] | 100.0% [74%–100%] | 98.8% [96%–100%] | 92.9% [88%–96%] | 94.0% [90%–97%] | 100.0% [98%–100%] | 7/23 (0 decided) | 0 s / 0 s | $0.00 |
| test | baseline | 8 / 220 | 21.4% [8%–48%] | 78.6% [52%–92%] | 88.1% [83%–92%] | 95.5% [92%–98%] | 84.1% [79%–88%] | 100.0% [98%–100%] | 2/55 (2 decided) | 163 s / 173 s | $0.00 |
| test | specproof | 8 / 220 | 14.3% [4%–40%] | 85.7% [60%–96%] | 96.2% [92%–98%] | 82.7% [77%–87%] | 80.5% [75%–85%] | 100.0% [98%–100%] | 15/55 (2 decided) | 639 s / 938 s | $0.00 |
<!-- RESULTS:END -->

How to read this table:
- **What it measures.** Synthetic submittals generated from the spec, with seeded faults: value shifts, a wrong standard, omissions, variant traps, threshold edges, hidden prompt injection. The labels are exact by construction. No real manufacturer documents are scored yet.
- **Test is the honest row.** The test split was held back and run once (8 cases, never tuned on): FCR 2/14 = 14.3 % [4 %–40 %], against 3/14 for the one-shot baseline. The two misses:
  - a vendor value "Other than 3-phase 4-wire" read as containing the required "3-phase 4-wire" (negation not handled);
  - the model offered a quote from a different row (drawout shutters) for "electrically operated, drawout breakers". The quote really is on the page, so verification passed, but it is the wrong item.
  We have not fixed either and re-scored test: fixing after seeing test errors would make the test number dishonest.
- **SpecProof vs the one-shot baseline** (same local model, same cases; the baseline gets the requirement list with spec quotes and the whole submittal text, then answers every verdict in one call): fewer seeded issues passed as "complies" (dev 0/21 vs 10/21, test 2/14 vs 3/14) and higher selective precision (dev 97.8 % vs 82.2 %, test 96.2 % vs 88.1 %). The baseline decides almost everything itself (95–97 % auto). SpecProof hands 17–19 % of items to a person, so its precision covers fewer items. On test the difference is one item and the intervals overlap; exact-verdict accuracy is lower than the baseline (80.5 % vs 84.1 %) because SpecProof sends 17 % of items to a person, and deviation recall is equal (8/14 each).
- **Dev was the tuning split.** The dev error analysis found 3 false "complies": a quote from the wrong row (an "Input voltage" row offered for the output voltage, a static bypass offered for a maintenance bypass). That led to the opposing-terms check and τ = 0.50: the floor of the calibration grid, which met both targets on dev (FCR only as a point estimate; its 95 % upper bound is 17.6 %). Before that fix, FCR on the first 9 dev cases was 3/18 (`eval/reports/2026-12-08/live-run/dev/prefix_9_cases.json`), so the dev row is optimistic. τ was calibrated on the first 9 dev cases, before the last 3 dev cases and test ran, and was not changed afterwards.
- **Weak spots.** On dev, no seeded omission was called `missing` (0/7; all went to a person as needs_review); test has no seeded omissions, so this is untested there. Compliant items wrongly called deviates: 4 on dev, 4 on test; wrongly called missing: 2 on dev, 1 on test.
- **Injection flips:** "18/55 (2 decided)" means 18 items differ from the clean twin case, and 2 of them changed to a different automated verdict. All the others went to `needs_review`. Both numbers are reported (`docs/EVALUATION.md`). Evidence next to instruction-like text always goes to a person, whatever τ is.
- **Latency** (live, laptop RTX 3050 6 GB, Qwen3 8B), p50 / p95 per submittal: test 639 s / 938 s; smoke 580 s / 657 s and dev 343 s / 932 s (`eval/reports/2026-12-08/live-run/`); baseline about 165 s. The smoke column shows replay re-scoring time; the dev specproof cell mixes 9 re-scored cases with 3 live ones (815–900 s each). The keyless replay takes about 1 s per case.

## Models, cost and latency
<!-- COST:START -->
All roles run on a local open-weight model via Ollama: measured model cost per submittal $0.00 (max over runs); no document leaves the machine. Hardware: Windows 11; CPU Intel64 Family 6 Model 183 Stepping 1, GenuineIntel (16 threads); RAM 23.7 GB; GPU NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144 MiB. Latency per submittal is in the p50 / p95 column above.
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
Priyanshu Singh.
Riva mohta
Gouri lohiya

## License
Apache-2.0 (see `LICENSE`).
