# ADR-0005: Python + uv, and a content-addressed file store for v1

- Status: Proposed (accepted at M1)
- Date: 2026-12-07

## Context
A 30-hour build with parallel lanes on Windows, macOS and Linux laptops. PDF tooling, pydantic and the official MCP SDK are strongest in Python. Judges should be able to inspect outputs directly.

## Decision
Python 3.11+ managed by uv (lockfile, one-command setup). Storage is files: documents keyed by sha256 (`doc_<16 hex>`), JSON artifacts keyed by deterministic ids, all written atomically (temp file + rename) so parallel processes can share `$SPECPROOF_VAR_DIR`.

## Consequences
- No database to install; outputs are inspectable JSON/Markdown/HTML.
- Concurrency limited to atomic file writes; fine for v1.
- A SQL store, tenancy and retention policies come later (ROADMAP R15).

## Alternatives considered
- SQLite from day one: little benefit in v1, more coordination between lanes.
- TypeScript MCP server: fine for MCP, weaker PDF and units tooling.
