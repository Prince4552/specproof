# Deck (9 slides)

Numbers come from `eval/reports/2026-12-08/RESULTS.md` (commit in its header); live-run records and the pre-fix dev numbers are in `eval/reports/2026-12-08/live-run/`. Every proportion is shown with n and its 95 % Wilson interval. All evaluation cases are synthetic submittals with seeded faults (labels exact by construction); say so on the slide.

## 1. SpecProof
Proof-carrying spec compliance for long-lead data-center equipment.
Kaya AI Grand Challenge 2026 · Track 03 Vertical Agents · Students division · Priyanshu Singh.

## 2. The problem
- 480 V switchgear and static UPS are long-lead: months of fabrication after the submittal is approved.
- Review = a long spec section vs vendor product data, line by line; a missed deviation shows up at the factory test or on site.
- Every revise-and-resubmit cycle pushes release for fabrication.
- Speaker note: cite lead-time and resubmittal sources in the notes, or present these as the procurement team's experience; no invented statistics on the slide.

## 3. Where it sits
Amber (Kaya's procurement agent) → MCP → SpecReader · SubmittalCheck · BackCheck · ReviewDraft.
One JSON snippet: `check_submittal` in → `stamp_recommendation`, findings with `spec_ref` + `evidence_refs` (page, quote, bbox), `needs_review` items, `schedule_impact` out.
OrEqual (equivalents) and VendorMatrix (bid leveling): next, not in this build.

## 4. How it works
read (local model) → locate the quote on the page (code) → normalize units within one kind, never kW↔kVA (code) → compare (code) → confidence from explainable factors → below τ, hand to a person.
"Typical" never satisfies a guaranteed limit; a value from the wrong rating column is rejected; headings and model numbers can't pass as values.

## 5. Live example (from `demo_out/report.html`)
Stamp C · 23/23 requirements accounted for, every verdict matching the seeded labels · the efficiency deviation (spec: ≥ 96 % at 50 % load; datasheet: 92 %) with both quotes highlighted · battery runtime reported missing, not assumed · schedule impact box (approval date, float).

## 6. Trust
- Coverage: one finding per requirement, 0 unaccounted (enforced by a test).
- Smoke (8 cases, 184 items): false "complies" on seeded issues **0/11** [0–26 %]; selective precision 98.8 % [96–100 %]; 92.9 % auto-decided.
- Dev (9 cases, 252 items; the tuning split): false "complies" **0/18** [0–18 %] after the fix that dev error analysis led to (3/18 before); selective precision 97.1 % [94–99 %].
- Weak spots on dev: seeded omissions went to a person instead of being called missing (0/6 `missing`), and 4 compliant items were marked deviates.
- Prompt injection: on smoke 0/23 items changed to a different automated verdict (7 pushed to a person); on dev 2/55 changed (both toward the correct answer), and 16 went to needs_review (11 flagged by the injection guard). Both "any change" and "decided" numbers are published.
- Calibrated abstention: τ = 0.50 chosen on dev only by the pre-set rule (curve on slide).

## 7. Results
Headline table from the README (smoke and dev rows, n and intervals) plus the honest caveats: dev was tuned on, test and the one-shot baseline are not yet run, everything is synthetic.

## 8. Build quality
`uv run specproof demo --replay`: keyless, ~10 s, green in CI · typed MCP tools (`outputSchema` + `structuredContent`) · every model call through one gateway with record/replay, audit log and cost meter · $0 per submittal on a local open-weight model; no document leaves the machine.

## 9. Next
OrEqual (verified equivalents from manufacturer documents), VendorMatrix (bid leveling), real-document labels, held-out generator class (UFGS 26 32 15), Procore/ACC connectors.
