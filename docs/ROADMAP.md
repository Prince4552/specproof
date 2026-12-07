# Roadmap and future scope

Ranked by value to Kaya's customers divided by effort. Effort: S ≤ ½ day, M 1–3 days, L ≥ 1 week (for one engineer with Claude Code). "Finale" marks items worth building between 9 and 16 Dec for the Mumbai final.

## Now: after v1.0.0, for the finale

### R1. Private mode, measured (S–M) · finale
Data-center owners and government projects often can't send documents to a public cloud; the Track 03 brief lists private deployment explicitly. v1 already has `OpenAICompatProvider`.
- Run the dev and test evals with an open-weight model on a local OpenAI-compatible server (Ollama, vLLM or LM Studio), fully offline.
- Publish the accuracy gap versus cloud, plus latency and hardware used. Code-decided comparisons should keep the gap small.
- `docker compose --profile private up`: one command with the network disabled.
- Done when: README has a cloud-vs-local table; the demo runs with the network off.

### R2. BidScope: technical bid leveling and hidden exclusions (M) · finale
Kaya levels bids commercially. BidScope adds the technical half: run each bid's technical proposal through SubmittalCheck against the same spec, extract exclusions, clarifications and assumptions with quotes ("startup by others", "factory witness test not included", "freight FOB factory"), map them to spec requirements, and output a "scope gap" table that feeds Kaya's leveling sheet.
- Done when: 3 synthetic bids with seeded exclusions → ≥ 90% exclusion recall, every item quoted.

### R3. Web-verified equivalents discovery (M) · finale
Extend OrEqual beyond the local catalog without ever inventing a product: search manufacturer sites, **fetch** the datasheet, ingest it, verify that every model number and value appears in the fetched document, run the full check, and label the result "web-sourced, verified against <URL> on <date>". Snippets are never trusted.
- Done when: a held-out query returns at least 2 verified new candidates and 0 unverified entities.

## Next: the first month

### R4. Lead-time ranges, honestly (M)
Not a single guess: quantile or conformal intervals per equipment category from public lead-time surveys plus the vendor's quote, with the drivers explained. Feeds schedule impact with a P50/P90 delivery date instead of one number.

### R5. Drawings and one-lines (L)
Read the vendor's one-line and elevation drawings with vision: breaker frames and trip ratings, bus ratings, section counts and dimensions against the design one-line and room size (including working clearances). Most rework on switchgear comes from shop drawings, not datasheets.

### R6. Review UI with markups (M)
Side-by-side PDF viewer with highlights; accept/reject each finding; reviewer edits flow back as labels (R8); export comments as PDF annotations or Bluebeam-compatible markups on the vendor's PDF.

### R7. Integrations (M each)
Procore and Autodesk Construction Cloud submittal APIs (pull new submittals, post the draft review for approval); SharePoint/Drive folders; email ingest; webhooks to Amber (`submittal.checked`, `schedule.at_risk`).

### R8. Learning from reviewers (M)
Every human override becomes a labeled example. Per-customer calibration of τ; regression tests built from real corrections; drift alerts when override rates rise.

### R9. Spec quality assistant: shift left (M)
Run SpecReader at design stage to flag unresolved brackets, conflicts between sections, unverifiable requirements and requirements no listed product can meet, before bids go out. Cheapest place to prevent rejections.

### R10. RFP builder (S–M)
Generate the technical section of an RFP from a RequirementSet (what vendors must state, in a table they fill), which feeds Kaya's RFP editing and makes submittals easier to check.

## Later: platform

### R11. Equipment product graph (L)
Canonical attributes across manufacturers and models (rating families, options, listings), deduplicated and versioned, so equivalents become a graph query plus a verification pass. It lines up with how Amber unifies project data into a graph.

### R12. Domain small model (L)
Fine-tune an open small model on verified extraction pairs (quote → structured attribute) gathered from R8. Cheaper, faster and private; the verification layer stays the safety net.

### R13. More equipment classes (M each)
Generators (already the held-out class), transformers, medium-voltage switchgear, busway, chillers, CRAH/CRAC, PDUs/RPPs, ATS/STS, batteries. Each needs vocab entries, severity patterns and an eval set, but no new code.

### R14. IEC and other regions (M)
IEC-style specs (IEC 61439, IEC 62040), metric-first units, Indian and EU data-center specs.

### R15. Enterprise hardening (L)
OAuth for remote MCP, role-based access, tenant isolation, encrypted store, retention policies, SSO, audit export, SOC 2 control mapping, a SQL store replacing files, horizontal workers, Batch API for overnight re-checks (half price).

### R16. Vendor prequalification agent (M)
Evidence scorecard from public records (licensing, safety inspection history, federal exclusion lists, financial filings) with pass/flag/fail and every source cited.

### R17. Cross-track bridges
- **Track 1 (Amber Computer):** a long-running "Submittal Shepherd" job that chases vendors for resubmittals with human approvals, keeps state across days and back-checks each new revision.
- **Track 2 (site awareness):** photograph the installed equipment's nameplate and verify it against the **approved** submittal (right gear, right rating, right room).

## Ideas parking lot
- Addendum impact: when a spec section changes, re-run only the affected requirements on open submittals.
- Multilingual product data (German, Japanese, Spanish datasheets).
- "Explain like a reviewer" mode: a short spoken summary for site walks.
- Confidence-aware routing to senior vs junior reviewers.
- Portfolio analytics for owners: which vendors deviate most, on what.
