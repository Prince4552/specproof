# ADR-0007: Free local models by default (Ollama), no paid services

- Status: Accepted
- Date: 2026-12-08
- Supersedes the provider defaults in ADR-0002/0004 and in `docs/ARCHITECTURE.md` §5 where they name paid models.

## Context
The team will not pay for any API or service. Claude Code (the builder) runs on the team's existing Claude Enterprise plan; the product itself still needs a language model at runtime. Kaya's Track 03 brief lists **private deployment** (open-weight models served locally, fully offline) as a specialist in its own right.

## Decision
- The default provider is **Ollama** on the local machine, serving an open-weight model (`qwen3:8b` on 16 GB RAM, `qwen3:4b` on 8 GB). Structured output uses Ollama's JSON-schema `format` field, then pydantic validation with one repair retry.
- All roles map to the local model. Cost per run is **$0**; we report latency and the hardware used instead.
- The Anthropic provider stays in the code as an optional adapter (`SPECPROOF_PROVIDER=anthropic`), never required, never used in CI or the demo.
- Record/replay (ADR-0004) still makes the demo and CI run with no model at all.
- No paid services anywhere: no paid APIs, no paid hosting, no sign-ups that need a card.

## Consequences
- A small local model is weaker and slower than frontier models. The architecture compensates: the model only proposes; code verifies quotes and decides comparisons; low-confidence items go to a person. Expect more `needs_review`, and report it honestly.
- Throughput is low on a CPU-only laptop: keep `SPECPROOF_CONCURRENCY` at 1–2, keep eval sets small, run long evals overnight.
- The pitch gains a real feature: "runs 100% offline on a laptop, zero API cost, no data leaves the machine".
