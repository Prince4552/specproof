# ADR-0006: Equivalents come only from the registered catalog in v1

- Status: Accepted
- Date: 2026-12-07

## Context
The brief warns that invented vendors, products or model numbers count heavily against an entry. Web search snippets are frequently stale, wrong or hallucination-prone when summarized.

## Decision
OrEqual v1 searches only documents registered in the local catalog (downloaded, hashed, ingested). Every manufacturer, family, variant and value in its output comes from a verified quote in those documents, and every candidate is checked against the full requirement set. Each report states its search scope ("N documents from M manufacturers; not a market-wide search").

## Consequences
- Zero invented products, by construction.
- Narrower coverage, shown honestly. ROADMAP R3 adds web discovery with fetch-and-verify.

## Alternatives considered
- Model knowledge of products: unverifiable; rejected.
- Live web search with snippets: unverifiable; deferred to R3 with full verification.
