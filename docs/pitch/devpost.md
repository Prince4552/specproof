# Devpost text

**Track / challenge:** Track 03, Vertical Agents: spec and submittal compliance for long-lead data-center electrical equipment. Division: Students.

## Inspiration
A 480 V switchgear lineup or a static UPS for a data center takes months to build after its submittal is approved. Reviewing that submittal means checking a long spec section against vendor product data line by line. A deviation that slips through surfaces at the factory test or on site; every revise-and-resubmit cycle pushes release for fabrication. We wanted an agent that does the line-by-line work and proves every answer.

## What it does
SpecProof is a set of specialists that Kaya's procurement agent Amber calls over MCP:
- **SpecReader** turns a spec section (UFGS format) into atomic requirements, each with a quote located on its page.
- **SubmittalCheck** checks a vendor submittal against them: one finding per requirement, each citing the spec paragraph and the submittal page (quote + highlighted box), a confidence score, and `needs_review` instead of a guess. It recommends a review stamp and projects the schedule impact.
- **BackCheck** reviews a resubmittal against the earlier review: resolved, unresolved, regressed.
- **ReviewDraft** writes the reviewer comments and the transmittal. A person approves.

OrEqual (verified equivalents) and VendorMatrix (bid leveling) are designed and stubbed in the MCP server ("not available in this build"): we cut them to ship the core with honest evaluation.

## How we built it
- **The model extracts; code decides.** A local open-weight model (Qwen3 8B via Ollama) reads pages and proposes values with quotes. Code locates every quote on the page, rejects numbers that are not printed in the quote or its own table cell, reads qualifiers ("typical", "up to") and load conditions from the page, normalizes units within one quantity kind (never kW ↔ kVA), and makes every numeric, range, enum and listing comparison. Only qualitative items go to the model, by a 3-prompt vote.
- **Calibrated hand-off.** Confidence comes from explainable factors (quote match, unit certainty, conditions, variant); below τ the item goes to a person, with the reason.
- **Contracts first.** Pydantic contracts frozen at schema 1.0; typed MCP tools with `outputSchema` and `structuredContent`.
- **One LLM gateway** with record/replay cache, audit log and cost meter: the judge demo replays recorded answers with no key, no GPU, in about 10 seconds.
- **Evaluation**: synthetic submittals generated from the spec with 13 seeded-fault operators (value shifts, wrong standard, omissions, variant traps, threshold edges, hidden prompt injection, …), dev-only calibration, Wilson 95 % intervals, and a one-shot baseline on the same model. Three ablations are implemented but not yet run.
- Built in parallel lanes with Claude Code, each milestone reviewed by an independent rules-reviewer agent before merge.

## Results (synthetic cases with seeded faults; labels exact by construction; same local model for both systems)
- **Test split (held back, run once, 8 cases / 220 items):** SpecProof passed 2 of 14 seeded issues as "complies" (14.3 % [4–40 %]), the one-shot baseline 3 of 14. Selective precision was 96.2 % vs 88.1 % (on the 83 % vs 96 % of items each decides itself). On test the difference is one item and the intervals overlap; exact-verdict accuracy is lower than the baseline (80.5 % vs 84.1 %) because SpecProof sends 17 % of items to a person, and deviation recall is equal (8/14 each). The two misses were a negated value ("Other than 3-phase 4-wire") and a quote from the wrong row. We report them and did not fix them on test.
- **Dev (our tuning split, 12 cases / 330 items):** 0/21 vs 10/21 for the baseline; selective precision 97.8 % vs 82.2 %. This is after a fix found by dev error analysis: 3/18 slipped through on the first 9 dev cases before, from a quote taken from the wrong row, e.g. "Input voltage" offered for the output voltage.
- **Smoke (8 cases / 184 items):** 0/11; selective precision 98.8 %.
- **Injection:** on test, 2/55 items changed to a different automated verdict. Every other difference went to a person.
- **Weak spots:** on dev, 0/7 seeded omissions were called "missing" (they go to a person as needs_review; test has none); compliant items marked deviates: 4 on dev and 4 on test, marked missing: 2 and 1.
- **Speed and cost:** about 10 minutes per submittal live on a laptop GPU, $0. All numbers, intervals and the error analysis are in `eval/reports/2026-12-08/`.

## Challenges
Multi-rating datasheets (the value must come from the proposed rating's column), headings and model numbers that look like values, "typical" and "nominal" values, load conditions, unit kinds, model output truncation on a 6 GB laptop GPU, and prompt injection hidden in vendor PDFs.

## Accomplishments
A keyless, reproducible demo; every claim backed by a located quote; numbers with intervals and a published error analysis; $0 per submittal.

## What we learned
Models are good readers and poor deciders: the errors we found came from trusting what the model said about a value (its qualifier, its row, its range), so each fix moved that decision into code that reads the page.

## What's next
OrEqual and VendorMatrix; labels on real manufacturer documents; the held-out generator class (UFGS 26 32 15); Procore/ACC connectors.

## Built with
Python, Qwen3 8B via Ollama (local, offline, $0), MCP Python SDK, pydantic, PyMuPDF, rapidfuzz, pint, rank-bm25, reportlab, typer, Claude Code (development).
