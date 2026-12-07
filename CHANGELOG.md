# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic versioning; milestone tags are listed in `docs/GITHUB_WORKFLOW.md`.

## [Unreleased]
### Added
- Free mode: local open-weight model via Ollama by default (ADR-0007); overnight autopilot plan (`docs/AUTOPILOT.md`).
- Project kit: product, architecture, contracts, build plan, evaluation, dataset, workflow, roadmap and pitch docs; ADRs 0001–0006.
- Data contracts as code (`src/specproof/contracts/`) with examples, JSON Schema export and structured-output safety checks (24 tests).
- Claude Code configuration: permission rules, `/milestone`, `/finish-milestone`, `/update-status`, `/demo-check`, `/eval-report`, and the rules-reviewer subagent.
- GitHub bootstrap script, secret-scanning pre-commit hook, PR and issue templates.
- Data source registry with public spec and manufacturer document URLs; fictional Project Alpha.
