# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic versioning; milestone tags are listed in `docs/GITHUB_WORKFLOW.md`.

## [Unreleased]
### Added
- M1 (v0.1.0): contracts frozen at schema 1.0 with a FR→field map; `errors.py` (one class per `ErrorInfo.code`), `config.py` (pydantic-settings), content-addressed `store.py` with atomic writes; stale-schema CI check; mypy strict on platform modules.
- M0: Apache-2.0 license, secret hook enabled and proven, CI (lint, format, tests, types), LF line endings.
- Free mode: local open-weight model via Ollama by default (ADR-0007); overnight autopilot plan (`docs/AUTOPILOT.md`).
- Project kit: product, architecture, contracts, build plan, evaluation, dataset, workflow, roadmap and pitch docs; ADRs 0001–0006.
- Data contracts as code (`src/specproof/contracts/`) with examples, JSON Schema export and structured-output safety checks (24 tests).
- Claude Code configuration: permission rules, `/milestone`, `/finish-milestone`, `/update-status`, `/demo-check`, `/eval-report`, and the rules-reviewer subagent.
- GitHub bootstrap script, secret-scanning pre-commit hook, PR and issue templates.
- Data source registry with public spec and manufacturer document URLs; fictional Project Alpha.
