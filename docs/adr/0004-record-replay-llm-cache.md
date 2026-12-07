# ADR-0004: Record/replay cache for model calls

- Status: Accepted
- Date: 2026-12-07

## Context
Judges must be able to run the product easily, possibly without an API key. CI must be deterministic and free. Parallel lanes should not pay twice for the same call.

## Decision
All model calls go through one gateway with a content-addressed cache. The key covers provider, model, prompt name and version, system prompt, messages, output schema and parameters. Modes: `live`, `record`, `replay` (a miss is an error) and `auto`. Curated runs (the Project Alpha demo and the smoke set) are exported to `fixtures/llm_replay/` and committed, so `specproof demo --replay` and CI run offline.

## Consequences
- Identical inputs give identical reports apart from run ids and timestamps.
- Any prompt edit bumps its version and invalidates the affected entries by design.
- Replay fixtures contain short quotes from documents, never whole documents.

## Alternatives considered
- Mocking at the SDK level: brittle and not representative.
- Shipping only screenshots for judges: not runnable, weaker on build quality.
