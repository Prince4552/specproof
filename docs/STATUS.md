# Status: flight recorder

Claude Code rewrites the top sections at the end of every milestone, before a session ends, and every ~2 hours (`/update-status`). A fresh session reads this first.

## Waiting on human
- **Fix two placeholder paths in `.env` (2 min).** `.env` still has the template values `SPECPROOF_DATA_DIR=P:\absolute\path\to\specproof-shared\data` and a matching `SPECPROOF_VAR_DIR`. The downloads actually live in `data/raw/` inside the repo. Set `SPECPROOF_DATA_DIR=data` and `SPECPROOF_VAR_DIR=var` (or delete both lines; those are the defaults). Until then the build agent passes the right paths as shell variables. (Your `SPECPROOF_PROVIDER=Ollama` now works: settings accept any case.)
- **Manual downloads (optional, 10 min).** `data/manifest.lock.json` lists 4 FAILED (HTTP 403) and 3 MANUAL_NEEDED documents (Eaton 93PM specs, Schneider Galaxy, Cat C175-16 for held-out). Save them by hand into `data/raw/manual/` with the file names in the manifest, then run `uv run specproof register-manual` (available once M6 merges). Not needed for the demo or the smoke/dev evals.
- **Later today: spot-check gold requirements (15 min)** once `eval/gold/*/requirements.gold.json` exist (curated by the build agent, `human_spot_check: pending`).
- **Held-out run go-ahead, release, visibility change, video, Devpost:** morning-of tasks, not started.

## Now
- **Resumed at:** 2026-12-08 12:41 IST (laptop restart killed the overnight session).
- **Branch:** main at `M2: Ingestion and evidence (#16)` + shared seams (#17).
- **Milestones done:** M0, M1 (v0.1.0), M3 (v0.3.0), M2 (v0.2.0, PR #16, rules review PASS, CI green).
- **In progress (parallel lanes, one worktree each):** M4 SpecReader (`m4-spec-reader`), M5 rules core + M9b deterministic (`m5-core-rules`), M5 pipeline (`m5-submittal-check`), M6 part 1 smoke set + generator (`m6-data-synth`), M7 eval harness (`m7-eval`), M8 MCP + reports + demo (`m8-mcp-report`). Seams: `docs/INTEGRATION.md`.
- **Deadline plan (IST):** 18:00 keyless demo + HTML report + MCP + smoke and dev eval numbers on main; 18:00–20:00 fixes, README, pitch docs, `scripts/demo_run.sh`; after 20:00 fixes on request only; 23:59 submission.
- **Cut (BUILD_PLAN cut list, applied for time):** `compare_vendors` and scope clauses (cut items 1–2); OrEqual `find_equivalents` deferred (registered in MCP as "not available in this build"); real-document labels (M6-T8) deferred; dev/test set sizes per AUTOPILOT, possibly smaller if live laptop time runs out (n always reported).

## Done
- Kit: docs, Claude Code config, GitHub automation, data sources, contracts as code.
- M0: `uv sync`, version command, secret hook, LICENSE, CI (lint, test, types, schemas). GitHub CLI now installed and authenticated (labels, milestones, tracking issues #3–#14 exist).
- M1: contracts frozen at `SCHEMA_VERSION` 1.0.
- M3: LLM gateway (Ollama provider, FakeLLM, record/replay cache, cost meter, budget, audit); live smoke passed on qwen3:8b.
- M2: PDF/DOCX ingest, UFGS paragraph parser, tables, quote locator, page crops, security scan, `ingest`/`evidence` CLI.
- Data: 10 of 17 sources downloaded and hashed (`data/manifest.lock.json`, on `m6-data-synth`).

## Risks / blockers
- **Laptop model speed:** qwen3:8b on an RTX 3050 6 GB reads ~800 prompt tok/s but writes ~10 output tok/s (measured 12:50 IST: 2406 in / 349 out tokens in 48 s). Live runs (SpecReader on the two UFGS sections, dev eval) take tens of minutes each; outputs are kept compact.
- Six parallel branches must be integrated in order: M6 → M4 → M5 rules → M5 pipeline → M7 → M8.

## Latest metrics
- None yet.

## Decisions
- 2026-12-08 13:40 IST: **Priyanshu Singh approved the Project Alpha spec choices as drafted** (`projects/alpha/spec_overrides.yaml`). The build agent sets `status: approved`, `approved_by: Priyanshu Singh`, `approved_on: 2026-12-08` when the M4 branch carrying the draft merges. Values: 480Y/277 V 3-phase 4-wire, 4000 A main bus, 65 kA SCCR and withstand, Type 2B arc-resistant, NEMA 1, copper silver-plated bus; UPS 750 kVA / 675 kW, 10 min at 25 °C, 480 V in/out 60 Hz, input THD ≤ 5 %, efficiency 94 % full / 92 % at 50 % load.

## Log
- 2026-12-07: kit created.
- 2026-12-08 overnight: M0, M1, M3 on main; M2 complete on its branch; M6-T1 started (uncommitted).
- 2026-12-08 12:41: resumed. 13:00 M2 merged (#16), tagged v0.2.0. 13:15 shared seams merged (#17). 13:30 six lanes started.
