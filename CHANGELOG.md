# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic versioning; milestone tags are listed in `docs/GITHUB_WORKFLOW.md`.

## [Unreleased]
### Added
- M7 (harness): `specproof eval run|calibrate|report|errors|reqs`: per-case predictions with resume, metrics with Wilson 95% intervals (FCR, issue recall, selective precision, auto coverage, injection flips, per-verdict P/R, SpecReader quote-overlap P/R), one-call baseline, three ablations, dev-only τ calibration, dated RESULTS + README blocks, held-out guard with log.
- M5 (v0.5.0): SubmittalCheck (`check/`): BM25 page retrieval, batched extraction, code-side verification (every number must be printed in the located quote or its own table cell; headings and row labels give only unit, variant and conditions; qualifiers and load conditions read from the page; unprinted range ends dropped), pint-based units with no cross-kind conversion, deterministic comparators (ge/le/between/one_of/contains_all/exists), 3-vote judge for qualitative items, confidence factors with abstention at τ, missing-item scan, injection guard, stamp A/B/C/D (provisional while items are open), schedule impact, `specproof check`. First live smoke case: 21/23 correct from the recorded run, the other 2 abstain as needs_review.
- M4 (v0.4.0): SpecReader (`spec_reader/`): UFGS paragraph batches → atomic requirements, every quote located on its page, bracket choices resolved from Project Alpha overrides (approved by Priyanshu Singh, 2026-12-08), `specproof spec-read`; curated gold sets for 26 23 00 (29 requirements) and 26 33 53 (26), human spot check done.
- M6 (v0.6.0): data registry and manifest (10/17 sources hashed), fictional Project Alpha, synthetic submittal generator with 13 mutation operators, smoke (8), dev (12) and test (8) case sets with labels; dataset card.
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
