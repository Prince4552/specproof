# Video script (≤ 5:00)

Record from `bash scripts/demo_run.sh demo_out` (replay mode: deterministic, keyless, about 10 s), then cut in one short live clip of the local model running (`specproof check` with `SPECPROOF_LLM_MODE=live`) for credibility. Screen 1080p, terminal font ≥ 16 pt, browser zoom 125 %.

Ground rules for every frame: numbers come from `eval/reports/<date>/RESULTS.md` (with n and the 95 % interval); Vendor-X and its documents are always called synthetic; OrEqual and VendorMatrix are named as "next", never shown as working.

| Time | On screen | Say (roughly) |
|---|---|---|
| 0:00–0:20 | Title card: SpecProof · proof-carrying spec compliance | "A 480-volt switchgear lineup or a data-center UPS takes most of a year to build. If a deviation in the vendor's submittal slips through review, you find it at the factory test, and you lose months." |
| 0:20–0:45 | One diagram: Amber → MCP → SpecReader, SubmittalCheck, BackCheck, ReviewDraft (OrEqual, VendorMatrix greyed "next") | "SpecProof is a set of specialists Amber can call over MCP. The model reads; code decides; nothing is said without a quote we have located on the page." |
| 0:45–1:10 | Terminal: `uv run specproof demo --replay`, the step table appears in ~10 s | "One command, no API key, no GPU: every model answer in this demo was recorded from a free local model, and replays exactly." |
| 1:10–2:20 | `demo_out/report.html`: stamp C, coverage 23/23 with 0 unaccounted, schedule-impact box; open the efficiency deviation (spec quote on the left, highlighted submittal crop on the right); open the missing battery-runtime item | "Every line cites the spec paragraph and the submittal page. The spec asks for at least 96 % efficiency at 50 % load; the datasheet states 92 %: code decided that, not the model. A required value the vendor never states is reported as missing, not assumed. And when evidence isn't strong enough, the item goes to a person with the reason, so the PM knows exactly which items need eyes." |
| 2:20–2:50 | `demo_out/transmittal.md` | "ReviewDraft writes the stamp, the reviewer comments and the transmittal. A person approves; nothing is sent automatically." |
| 2:50–3:20 | `demo_out/backcheck.md`: resolved, unresolved, regressed | "When the vendor resubmits, BackCheck compares against the earlier review, including the item that got worse." |
| 3:20–4:10 | README results table: test row (held back) next to the one-shot baseline on the same model, with n and intervals | "Same local model, two architectures, on held-back synthetic test cases: the one-shot model passed 3 of 14 seeded issues as compliant, SpecProof 2, and on the 83 % of items it decides itself it is right 96 % of the time, versus 88 % for the baseline, which decides nearly everything. On test that's a one-item difference, so we don't oversell it, and we show the two it missed." |
| 4:10–4:40 | Claude Code with `.mcp.json`: ask it to check the smoke submittal; show the typed JSON result | "Amber connects over MCP and gets typed JSON back: stamp, findings, evidence, and `needs_review` when a person must look." |
| 4:40–5:00 | Closing card: repo URL, "free and offline: local open-weight model, $0 per submittal" | "SpecProof: proof, not summaries." |

## Live clip (10–15 s)
`SPECPROOF_LLM_MODE=live uv run specproof check --reqs eval/datasets/smoke/requirements.gold.json --submittal eval/datasets/smoke/cases/smoke-03/submittal.pdf --project alpha --package UPS-480 --variant SYN-SU-100` with `ollama ps` visible; speed it up 4× and say "the same pipeline, live on a laptop GPU".
