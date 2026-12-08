# Status: flight recorder

Claude Code rewrites the top sections at the end of every milestone, before a session ends, and every ~2 hours (`/update-status`). A fresh session reads this first.

## Waiting on human
- **Go-ahead to restart the live model runs (your call; ~1 h of laptop GPU).** Before 18:40 IST the system stopped the background eval because the laptop ran critically low on memory, and Ollama (started by a finished agent) is down. Saved: smoke 8/8, dev 9/12. Not run: dev cases 263353-04..06, the one-shot baseline on dev, the test split. To resume, start Ollama (`ollama serve`) and say "resume evals"; consider closing other apps first.
- **Read 10 random items in `eval/reports/2026-12-08/ERRORS.md` (15 min, BUILD_PLAN M7-T8 HUMAN).**
- **Team line in the README:** add your college if you want it shown (the agent left it out).
- **Fix two placeholder paths in `.env` (2 min).** `.env` still has the template values `SPECPROOF_DATA_DIR=P:\absolute\path\to\specproof-shared\data` and a matching `SPECPROOF_VAR_DIR`. The downloads actually live in `data/raw/` inside the repo. Set `SPECPROOF_DATA_DIR=data` and `SPECPROOF_VAR_DIR=var` (or delete both lines; those are the defaults). Until then the build agent passes the right paths as shell variables. (Your `SPECPROOF_PROVIDER=Ollama` now works: settings accept any case.)
- **Manual downloads (optional, 10 min).** `data/manifest.lock.json` lists 4 FAILED (HTTP 403) and 3 MANUAL_NEEDED documents (Eaton 93PM specs, Schneider Galaxy, Cat C175-16 for held-out). Save them by hand into `data/raw/manual/` with the file names in the manifest, then run `uv run specproof register-manual` (available once M6 merges). Not needed for the demo or the smoke/dev evals.
- **Held-out run go-ahead, release, visibility change, video, Devpost:** morning-of tasks, not started.

## Now
- **Updated:** 2026-12-08 19:05 IST.
- **main:** M8 merged (#22, v0.8.0); keyless `demo --replay`, MCP smoke and smoke eval replay green in CI.
- **M7 done:** results PR #23 merged, tagged v0.7.0; CI on main green (lint, test, types, schemas, keyless demo + MCP smoke + smoke eval replay). README results, pitch docs (`docs/pitch/`), `scripts/demo_run.sh` on main.
- **Results (synthetic, seeded faults):** smoke 8 cases / 184 items: FCR 0/11, selective precision 98.8 %, auto 92.9 %. Dev 9/12 cases / 252 items (tuning split): FCR 0/18 after the fix (3/18 before), selective precision 97.1 %, auto 81 %, injection decided flips 2/55.
- **Deadline plan:** 18:00–20:00 fixes and docs (now); after 20:00 fixes on request only; 23:59 submission.

## Done
- Kit: docs, Claude Code config, GitHub automation, data sources, contracts as code.
- M0: `uv sync`, version command, secret hook, LICENSE, CI (lint, test, types, schemas). GitHub CLI now installed and authenticated (labels, milestones, tracking issues #3–#14 exist).
- M1: contracts frozen at `SCHEMA_VERSION` 1.0.
- M3: LLM gateway (Ollama provider, FakeLLM, record/replay cache, cost meter, budget, audit); live smoke passed on qwen3:8b.
- M2: PDF/DOCX ingest, UFGS paragraph parser, tables, quote locator, page crops, security scan, `ingest`/`evidence` CLI.
- M6: data manifest (10/17 sources hashed), Project Alpha, synthetic generator, smoke/dev/test sets.
- M4: SpecReader; gold sets for 26 23 00 and 26 33 53, human spot check done 14:20 IST (fixes applied).
- M5: SubmittalCheck; first live smoke case 21/23 correct, 2 honest abstentions.

## Risks / blockers
- **Laptop model speed:** qwen3:8b on an RTX 3050 6 GB reads ~800 prompt tok/s but writes ~10 output tok/s (measured 12:50 IST: 2406 in / 349 out tokens in 48 s). Live runs (SpecReader on the two UFGS sections, dev eval) take tens of minutes each; outputs are kept compact.
- Six parallel branches must be integrated in order: M6 → M4 → M5 rules → M5 pipeline → M7 → M8.

## Latest metrics
- 2026-12-08: see `eval/reports/2026-12-08/RESULTS.md` and the README results block.

## Decisions
- 2026-12-08 14:58 IST: Priyanshu Singh approved re-pointing `v0.5.0`. It now tags the M5 merge `08730f4`; `v0.5.1` (same commit) is kept.
- 2026-12-08 13:40 IST: **Priyanshu Singh approved the Project Alpha spec choices as drafted** (`projects/alpha/spec_overrides.yaml`). The build agent sets `status: approved`, `approved_by: Priyanshu Singh`, `approved_on: 2026-12-08` when the M4 branch carrying the draft merges. Values: 480Y/277 V 3-phase 4-wire, 4000 A main bus, 65 kA SCCR and withstand, Type 2B arc-resistant, NEMA 1, copper silver-plated bus; UPS 750 kVA / 675 kW, 10 min at 25 °C, 480 V in/out 60 Hz, input THD ≤ 5 %, efficiency 94 % full / 92 % at 50 % load.

## Log
- 2026-12-07: kit created.
- 2026-12-08 overnight: M0, M1, M3 on main; M2 complete on its branch; M6-T1 started (uncommitted).
- 2026-12-08 12:41: resumed. 13:00 M2 merged (#16), tagged v0.2.0. 13:15 shared seams merged (#17). 13:30 six lanes started.
- 2026-12-08 14:00 M6 merged (#18, v0.6.0); 14:15 M4 merged (#19, v0.4.0); 14:20 gold spot check applied; 14:50 M5 (#20) ready to merge.
- 2026-12-08 14:55 M5 merged (#20, v0.5.0); 15:30 M7 code merged (#21); 15:55 keyless demo replay passes; 16:40 M8 PR #22.
- 2026-12-08 16:45 M8 merged (#22, v0.8.0); 17:07 smoke eval done; before 18:40 eval chain stopped by low memory (dev 9/12); 18:45 dev error analysis → opposing-terms fix; τ 0.50 calibrated on dev; README and pitch docs.
- 2026-12-08 19:00 results PR #23 merged after rules review (1 blocker fixed: devpost baseline claim); v0.7.0 tagged; main green.
