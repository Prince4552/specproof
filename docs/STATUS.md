# Status: flight recorder

Claude Code rewrites the top sections at the end of every milestone, before a session ends, and every ~2 hours (`/update-status`). A fresh session reads this first.

## Now
- **Time (IST):** 2026-12-07, kit delivered
- **Branch:** none yet (repo not created)
- **Milestone:** M0 not started
- **In progress:** nothing

## Done
- Kit: docs, Claude Code config, GitHub automation, data sources, contracts as code (24 tests passing).

## Next
1. `/milestone M0`: uv sync, git hook, license, private GitHub repo + labels + milestones + issues, CI.
2. `/milestone M1`: review and freeze contracts, export schemas, config/store/errors.
3. Start lanes A–D (START_HERE §4).

## Waiting on human
- Done by the human before autopilot (see START_HERE): tools installed, `gh auth login`, `ollama pull <model>`, `.env` created, `uv sync`, `scripts/bootstrap_github.sh` run.
- Free mode: local model via Ollama, no API keys (ADR-0007). Overnight: follow docs/AUTOPILOT.md.

## Risks / blockers
- None yet.

## Latest metrics
- None yet.

## Log
- 2026-12-07: kit created.
