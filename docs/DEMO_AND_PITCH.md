# Demo and pitch

Rules for every asset: numbers come from the tagged release's `metrics.json`; every on-screen claim can be clicked through to a quote; synthetic vendors are named as synthetic.

## 1. Video (≤ 5:00)
Record in replay mode (`scripts/demo_run.sh`) so the run is deterministic, then cut one live call in for credibility. Screen at 1080p, terminal font ≥ 16 pt, browser zoom 125%.

| Time | On screen | Say (roughly) |
|---|---|---|
| 0:00–0:20 | Title card, then a switchgear lineup photo you have the rights to (or none) | "A 480-volt switchgear lineup for a data center takes most of a year to build. If a deviation in the submittal slips through, you find out at the factory test, and you lose months." |
| 0:20–0:45 | One diagram: Amber → MCP → SpecReader, SubmittalCheck, BackCheck, OrEqual, VendorMatrix, ReviewDraft | "SpecProof is a set of specialists Amber can call. The model reads; code decides; nothing is said without a quote we've located on the page." |
| 0:45–1:15 | Claude Desktop/Code standing in for Amber: "Check Vendor-X's 480 V switchgear submittal for Project Alpha against spec 26 23 00" | "Amber calls one tool and gets typed JSON back." |
| 1:15–2:20 | HTML report: stamp C, coverage 100%, schedule impact, then open two findings and their highlighted page crops side by side; show one needs-review with its reason; show the hidden-text security flag | "Every line cites the spec paragraph and the submittal page. When it isn't sure, it says so and hands the item to a person, so the PM knows exactly which three items need eyes." |
| 2:20–3:10 | "The vendor quotes 46 weeks; delivery misses our need-on-site date. Find equivalents." → ranked candidates from real manufacturer documents, an excluded one with its reason, the vendor questions, the substitution draft | "Only products that exist in documents we read, each checked against the full spec." |
| 3:10–3:35 | BackCheck on R1: resolved, unresolved, one regression | "Resubmittals are checked against the earlier review, regressions included." |
| 3:35–4:20 | Results table: SpecProof vs the one-shot baseline (same model), real-document numbers, held-out numbers, cost and seconds per submittal | "Same model, different architecture: here's what verification and code decisions buy you. And here's the class we never touched until the end." |
| 4:20–4:45 | Terminal: fresh clone → `uv run specproof demo --replay` with no API key; `.mcp.json` | "One command, no key needed to try it. Amber connects over MCP with typed outputs." |
| 4:45–5:00 | Closing card: what it is, the repo URL, team names | "SpecProof: proof, not summaries." |

## 2. Deck (9 slides)
1. **SpecProof**: proof-carrying spec compliance for long-lead data-center equipment. Team, college, Students division.
2. **The problem in numbers:** switchgear and UPS lead times; first-round rejection rates; the release-for-fabrication critical path; cost of a missed deviation. Sources in the speaker notes.
3. **Where it sits:** Amber's project graph ← MCP → six specialists; what Amber sends and gets back (one JSON snippet).
4. **How it works:** read → verify the quote → normalize units → code decides → confidence → hand off; why kW≠kVA and "typical" values matter.
5. **Live example:** the report with two highlighted proofs and the schedule-impact box.
6. **Trust:** coverage 100%, entity guard (0 unverified), injection test (0 flips), calibrated abstention curve.
7. **Results:** the headline table vs the baseline, plus real and held-out rows with n and intervals.
8. **Build quality:** one command, keyless replay, CI, typed MCP outputs, models with cost and latency per run, private-mode readiness.
9. **Next:** BidScope, measured private mode, drawings, Procore/ACC, product graph. One line on why it fits Kaya's roadmap.

## 3. Devpost text (fill numbers at M12)
- **Track / challenge:** Track 03, Vertical Agents: Spec and submittal compliance + Product discovery (suite). Division: Students.
- **Inspiration:** long-lead equipment, rejection cycles, the release-for-fabrication clock.
- **What it does:** six specialists, one MCP server; proof on both sides; schedule impact; equivalents from real documents.
- **How we built it:** contracts first; parallel lanes with Claude Code; the model extracts, code decides; record/replay; eval with a baseline and a held-out class.
- **Challenges:** multi-rating datasheets, units and kinds, typical values, conditions, prompt injection in documents.
- **Accomplishments:** the headline numbers, 0 unverified entities, keyless demo.
- **What we learned:** where models are strong (reading) and where code must decide (comparisons).
- **What's next:** ROADMAP R1–R3.
- **Built with:** Python, a local open-weight model (Qwen3 via Ollama; runs offline, $0 per run), Claude Code for development, MCP Python SDK, PyMuPDF, rapidfuzz, pint, rank-bm25, reportlab, typer.
- **Models, cost, latency:** from the README's cost block.

## 4. Finale (17 Dec, Mumbai)
**3-minute pitch:** problem (30 s) → live run on a document the judges choose, or the replay if the network fails (90 s) → results and trust (40 s) → roadmap and fit with Amber (20 s).

**Live-demo safety:** laptop charged plus spare; replay fixtures for every scripted call; a hotspot; the HTML report pre-opened in a tab; a 60-second screen recording as a last resort.

## 5. Likely judge questions

| Question | Answer in one breath |
|---|---|
| How is this different from Procore's submittal agent? | Equipment depth: units and kinds, conditions, multi-rating variants, both-side citations with boxes, calibrated hand-offs, measured accuracy, and equivalents and schedule impact for procurement, all as typed MCP tools for Amber. |
| What stops hallucinations? | The model only proposes; code locates every quote on the page and decides every numeric comparison; a final guard removes anything unverified. Measured: 0 unverified entities. |
| What if the datasheet gives kW and the spec says kVA? | It refuses to convert across kinds and marks it needs-review, even with a power factor printed. |
| What if the value is "typical"? | Typical never satisfies a guaranteed limit; needs-review. |
| Multi-rating tables? | Variant resolution: the value must come from the proposed rating's column, checked by position. |
| How did you get data? | US federal guide specs, public manufacturer documents (hashed, not redistributed), our own synthetic submittals with seeded faults, two-person labels. |
| Accuracy on real documents? | Give the `real` row with n and its interval, and say it's indicative. |
| Prompt injection in a vendor PDF? | Flagged at ingest; can't flip code-decided verdicts; measured 0 flips. |
| Private data? | Provider abstraction; offline mode with an open-weight model (R1). |
| Cost at scale? | Per-submittal cost and latency from the README; Haiku for cheap passes; caching; Batch API for overnight runs. |
| Ambiguous specs? | Flagged as ambiguity and routed to a person; approved project choices are recorded with provenance. |
| Would a procurement manager use it tomorrow? | It answers their question (does this release on time?) with the stamp, the schedule impact and the equivalents. |
| Why not fine-tune? | Verification gives safety today; corrections become training data (R8, R12). |
| How does Amber call it? | MCP with typed `outputSchema` and `structuredContent`; one call per step; `needs_review` tells Amber when to bring in a person. |
| What's next? | BidScope, measured private mode, drawings. |
