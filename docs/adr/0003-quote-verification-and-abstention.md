# ADR-0003: Quote verification and calibrated abstention

- Status: Accepted
- Date: 2026-12-07

## Context
Judges heavily penalize invented values, products or sources, and reward sensible confidence with hand-offs to people. A wrong "complies" ships wrong equipment; a "needs review" costs minutes.

## Decision
1. Every extracted fact must include a verbatim quote and page; code locates it (exact, then fuzzy ≥ 92 with every number matching) and records the score and box. Unlocated facts are discarded.
2. Each finding gets an explainable confidence from factors (quote quality, unit certainty, condition match, variant resolution, vote agreement, text coverage).
3. Findings below a threshold τ become `needs_review`. τ is calibrated on the dev split so auto-decided items reach ≥ 95% precision with false-complies ≤ 1% (split-conformal-style selective prediction).
4. An entity guard strips anything in outgoing text not backed by a verified SourceRef.

## Consequences
- Some true answers are handed off; we report how much automation (coverage) the guarantee costs.
- Calibration needs a labeled dev set, which the synthetic generator and gold sets provide.

## Alternatives considered
- The model's self-reported confidence: poorly calibrated and not explainable.
- No abstention: higher coverage, unsafe errors; kept as the `no_abstention` ablation.
