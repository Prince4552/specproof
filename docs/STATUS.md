# Status: flight recorder

Claude Code rewrites the top sections at the end of every milestone, before a session ends, and every ~2 hours (`/update-status`). A fresh session reads this first.

## Now
- **Time (IST):** 2026-12-08, overnight autopilot (docs/AUTOPILOT.md)
- **Branch:** main (M1 merged)
- **Milestone:** M1 done: package v0.1.0, `SCHEMA_VERSION` 1.0 frozen. Next: M3.
- **In progress:** M3 LLM layer

## Done
- Kit: docs, Claude Code config, GitHub automation, data sources, contracts as code.
- M0: `uv sync`, version command, secret hook proven (fake `sk-ant-` key blocked), Apache-2.0 LICENSE, CI workflow (lint, test, types), LF line endings.

## Next
1. M1 contracts freeze.
2. M3 LLM layer (OllamaProvider first).
3. M2 ingest.

## Waiting on human
- **Fix `.env` (2 min).** Settings read from `.env` show `SPECPROOF_PROVIDER=anthropic` and an empty `SPECPROOF_LOCAL_MODEL` (it looks copied from the older template). Open `.env` in a text editor and set `SPECPROOF_PROVIDER=ollama` and `SPECPROOF_LOCAL_MODEL=qwen3:8b`. Overnight, the autopilot passed these two values as shell variables, so only the free local model was used; the Anthropic adapter is disabled in code anyway.
- **Install the GitHub CLI (`gh`).** The `gh` on PATH is an unrelated Python package (`pip`'s "gh" 0.0.4), so the autopilot could not create PRs, issues, labels or milestones, or watch CI. Fix (5 min): `winget install --id GitHub.cli`, open a new terminal, `gh auth login`, then `bash scripts/bootstrap_github.sh specproof` (adds labels, milestones and tracking issues; the repo already exists and stays private). Until then, each milestone branch is pushed and squash-merged into `main` locally after local checks pass, then tagged. The milestone branches stay on GitHub so you can open PRs for the record afterwards.
- **Check CI on GitHub.** Open https://github.com/Prince4552/specproof/actions and confirm the CI runs are green (the autopilot can't read Actions for a private repo without `gh`).

## Risks / blockers
- No `gh`: no PRs or CI status for the overnight run (local checks used as the gate, per AUTOPILOT §4).

## Latest metrics
- None yet.

## Log
- 2026-12-07: kit created.
- 2026-12-08: M0 on main (autopilot).
