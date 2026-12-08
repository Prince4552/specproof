# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic versioning; milestone tags are listed in `docs/GITHUB_WORKFLOW.md`.

## [Unreleased]
### Added
- M2 (v0.2.0): ingestion and evidence: PyMuPDF pages with word boxes, DOCX, UFGS paragraph parser (NOTE blocks stripped, nested bracket groups, bracket-prefixed headings; 39/132 PART 2 paragraphs on 26 23 00 / 26 33 53), tables with column x-ranges, quote locator (normalization, bounded exact match, fuzzy ≥ 92, number check), highlighted crops, hidden/tiny/instruction-like text scan, `specproof ingest` and `specproof evidence`.
- M3 (v0.3.0): LLM gateway (`llm/`): OllamaProvider (local qwen3:8b via `/api/chat` + JSON-schema `format`, one repair retry), role router, record/replay cache with `replay export`, cost meter (tier support, $0 local), budget guard, hash-only audit log, versioned prompts with an untrusted-content preamble, FakeLLM, `specproof llm-smoke` (live: 255/55 tokens, $0).
- M1 (v0.1.0): contracts frozen at schema 1.0 with a FR→field map; `errors.py` (one class per `ErrorInfo.code`), `config.py` (pydantic-settings), content-addressed `store.py` with atomic writes; stale-schema CI check; mypy strict on platform modules.
- M0: Apache-2.0 license, secret hook enabled and proven, CI (lint, format, tests, types), LF line endings.
- Free mode: local open-weight model via Ollama by default (ADR-0007); overnight autopilot plan (`docs/AUTOPILOT.md`).
- Project kit: product, architecture, contracts, build plan, evaluation, dataset, workflow, roadmap and pitch docs; ADRs 0001–0006.
- Data contracts as code (`src/specproof/contracts/`) with examples, JSON Schema export and structured-output safety checks (24 tests).
- Claude Code configuration: permission rules, `/milestone`, `/finish-milestone`, `/update-status`, `/demo-check`, `/eval-report`, and the rules-reviewer subagent.
- GitHub bootstrap script, secret-scanning pre-commit hook, PR and issue templates.
- Data source registry with public spec and manufacturer document URLs; fictional Project Alpha.
