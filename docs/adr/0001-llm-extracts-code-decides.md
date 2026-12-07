# ADR-0001: The model extracts, code decides

- Status: Accepted
- Date: 2026-12-07

## Context
Compliance verdicts on equipment are mostly comparisons: ≥ 100 kA, ≤ 5% THD, one of {copper, silver-plated copper}, includes UL 1558. Language models read tables and prose well but make silent arithmetic, unit and comparison errors, and those errors are the expensive ones (a "complies" on gear that doesn't).

## Decision
The model only proposes structured drafts: requirements from specs, attribute values from submittals, each with a verbatim quote and page. Code verifies the quote on the page, normalizes units within a quantity kind and decides every numeric, range, enum, listing and existence comparison. The model decides only requirements marked `qualitative`, by a 3-vote majority, and those findings carry `decided_by = "llm"`.

## Consequences
- Verdicts are reproducible and testable with plain unit tests.
- Unit and kind traps (kW vs kVA, °F vs °C, "typical" values, conditions) are handled by explicit rules.
- More engineering up front (units, comparators, variant logic), offset by measurable accuracy gains; the `llm_decides_numbers` ablation quantifies them.

## Alternatives considered
- One-shot "review this submittal" prompt: simplest, but unverifiable; kept as the evaluation baseline.
- Model decides with chain-of-thought: better, but still unverifiable arithmetic and no stable confidence.
