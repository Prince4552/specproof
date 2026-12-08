# Build plan: SpecProof v1.0 (hackathon submission)

How to use this file:
- **Free mode / overnight run:** `docs/AUTOPILOT.md` overrides this plan's order, HUMAN steps and provider (free local model via Ollama; no hosted APIs) and shrinks eval sets to laptop size.
- Claude Code runs one milestone at a time with `/milestone Mx` and ticks each task box as it pushes.
- Every milestone has a lane, a branch, dependencies, a time box, tasks, "Done when" checks and a tag.
- Tasks marked **HUMAN** need a person; Claude Code prepares everything around them and stops to ask.
- If you fall behind, use the cut list at the end. Never cut the eval, quote verification, coverage or the keyless demo.

## Lanes and order

```mermaid
flowchart LR
  M0[M0 Bootstrap] --> M1[M1 Contracts freeze]
  M1 --> M2[M2 Ingest - Lane A] --> M4[M4 SpecReader - Lane A]
  M1 --> M3[M3 LLM layer - Lane B] --> M5[M5 SubmittalCheck - Lane B]
  M1 --> M6[M6 Data + synth - Lane C]
  M1 --> M8[M8 MCP + reports - Lane D]
  M4 --> M6
  M4 --> M5
  M5 --> M7[M7 Eval - Lane C]
  M6 --> M7
  M5 --> M9a[M9a OrEqual + VendorMatrix - Lane D]
  M5 --> M9b[M9b BackCheck + ReviewDraft - Lane B]
  M8 --> M9a
  M7 --> M10[M10 Hardening - all]
  M9a --> M10
  M9b --> M10
  M10 --> M11[M11 Final eval + v1.0.0]
  M11 --> M12[M12 Submission]
```

| Lane | Owner | Milestones |
|---|---|---|
| Integrator | main checkout | M0, M1, merges, `/demo-check`, M10 coordination, M11, M12 |
| A: documents | `claude --worktree lane-a` | M2 → M4 → help M6-T7 (gold) |
| B: engine | `claude --worktree lane-b` | M3 → M5 → M9b |
| C: data + eval | `claude --worktree lane-c` | M6 → M7 |
| D: product surface | `claude --worktree lane-d` | M8 (on example stubs) → M9a |

Lane D starts M8 right after M1 by serving `specproof.contracts.examples` from stub tools, then swaps in the real pipelines as they merge. Lane C builds the smoke set and the generator before the gold requirements exist.

## Suggested clock (IST; start Mon 7 Dec 18:00, submit Tue 8 Dec 22:00)

| Time | Integrator | A | B | C | D |
|---|---|---|---|---|---|
| 18:00–18:45 | M0 | set up | set up | set up | set up |
| 18:45–19:45 | M1 | read docs | read docs | M6-T1 fetch | read docs |
| 19:45–00:00 | merge, demo-check | M2 | M3, start M5 | M6-T3..T5 | M8 on stubs |
| 00:00–03:00 | HUMAN: approve overrides | M4 | M5 | M6-T6..T7 | M8, start M9a |
| 03:00–08:30 | sleep in two shifts; lanes keep going on bounded tasks | | | | |
| 08:30–13:00 | merge, first full demo | fix extraction errors | M9b | M7 + HUMAN labels | M9a |
| 13:00–16:00 | M10 (all lanes) | | | | |
| 16:00–17:00 | M11 + HUMAN held-out go-ahead | | | | |
| 17:00–21:00 | M12 (humans record video, finish deck) | | | | |
| 21:00–22:00 | public repo, Devpost submit | | | | |

## Human checkpoints

| Milestone | Ask | Who | Time |
|---|---|---|---|
| M0 | confirm repo name; stays private | any | 1 min |
| M3 | run `specproof llm-smoke` once with the real key | key holder | 2 min |
| M6-T1 | download files marked FAILED into `$SPECPROOF_DATA_DIR/raw/manual/` | any | 15 min |
| M6-T2 | review Project Alpha spec choices; set `status: approved` | 1 engineer-minded person | 15 min |
| M6-T7 | accept/edit/reject gold requirements in `specproof review-reqs` | 2 people | 45–60 min |
| M6-T8 | verify real-document labels; adjudicate disagreements | 2 people | 45–60 min |
| M7 | read 10 random findings from `ERRORS.md` for engineering sense | any | 15 min |
| M11-T2 | go-ahead for the one-time held-out run | lead | 2 min |
| M11-T4 | approve GitHub release | lead | 2 min |
| M12 | video, deck, visibility change, Devpost | all | 3 h |

---

## M0: Bootstrap and GitHub automation
Lane: Integrator · Branch: `main` (bootstrap exception: no CI exists yet) · Depends on: nothing · Time box: 45 min · Tag: none

Goal: a private GitHub repo that mirrors this kit, with labels, milestones, tracking issues, a secret-scanning hook and green CI.

- [x] M0-T1 Run `uv sync`; confirm `uv run specproof version` prints `specproof 0.1.0 (schema 1.0)` and `uv run pytest -q` passes (contract tests ship with the kit).
- [x] M0-T2 Enable the hook: `git config core.hooksPath .githooks`. Prove it works: stage a temp file containing a fake key shaped like `sk-ant-` followed by 30 letters, confirm the commit is blocked, then delete the file.
- [x] M0-T3 License: `gh api /licenses/apache-2.0 --jq .body > LICENSE`.
- [ ] M0-T4 (partly done by the human: private repo exists and `main` is pushed; labels, milestones and issues wait for the GitHub CLI, see STATUS) Run `bash scripts/bootstrap_github.sh "${GITHUB_REPO_NAME:-specproof}"`: creates the **private** repo, pushes `main`, creates labels, GitHub milestones and one tracking issue per milestone. Confirm with `gh repo view --json visibility,url` and `gh issue list`.
- [x] M0-T5 Write `.github/workflows/ci.yml` per `docs/GITHUB_WORKFLOW.md` §CI (look up the current major versions of `actions/checkout` and `astral-sh/setup-uv` in their READMEs). Commit, push, confirm green with `gh run list --limit 1`.
- [x] M0-T6 Update `docs/STATUS.md` (Now, Next, Waiting on human). Commit and push.

Done when: the repo is private, has one tracking issue per milestone, CI is green on `main`, and the version command works.

## M1: Contracts freeze
Lane: Integrator · Branch: `m1-contracts` · Depends on: M0 · Time box: 1 h · Tag: `v0.1.0`

Goal: the shared data contract every lane builds against, reviewed, completed and frozen.

- [x] M1-T1 Review `src/specproof/contracts/` against `docs/PRD.md` §5 and `docs/CONTRACTS.md`. For each functional requirement, confirm a field carries it. Fix gaps now; update `examples.py` and the doc in the same commit.
- [x] M1-T2 `uv run specproof export-schemas`; commit `schemas/`. Add a CI step that regenerates schemas and fails on `git diff --exit-code schemas/`.
- [x] M1-T3 `errors.py`: `SpecProofError` base plus one subclass per `ErrorInfo.code`, each with `retryable`. `config.py`: pydantic-settings reading the variables in `.env.example` (paths default to `./var` and `./data/raw` when unset). Tests.
- [x] M1-T4 `store.py`: content-addressed store (put bytes → `DocumentInfo` with `doc_id` from sha256; paths for pages/paragraphs/tables/renders; save/load JSON artifacts by id with atomic writes: temp file + rename, safe for parallel lanes). Tests with temp dirs.
- [x] M1-T5 Extend mypy `files` to `contracts`, `config.py`, `store.py`, `errors.py`; strict passes.
- [x] M1-T6 Mark ADR-0002 and ADR-0005 Accepted; write "Contracts frozen at v0.1.0" in STATUS.

Done when: tests and mypy are green, `schemas/` is committed, and the stale-schema check runs in CI.

## M2: Ingestion and evidence
Lane: A · Branch: `m2-ingest` · Depends on: M1 · Time box: 2.5 h · Tag: `v0.2.0`

Goal: turn any spec or product PDF into pages, words with boxes, paragraphs, tables and security flags; locate any quote and draw it.

- [x] M2-T1 `ingest/pdf.py`: PyMuPDF; per page store words with bboxes, blocks, text, size; flag pages with fewer than 50 text characters as `needs_ocr`. Persist `pages.jsonl` in the store.
- [x] M2-T2 `ingest/docx.py` (python-docx): paragraphs with index locators (`page=None`). RTF and other formats fail with `E_PARSE_FAILED` and a message to export PDF.
- [x] M2-T3 `ingest/spec_paragraphs.py`: CSI/UFGS structure: PART 1/2/3, paragraph numbers (`^\d+(\.\d+)+`), titles, page spans; strip spec-writer NOTE blocks (the boxed notes between lines of asterisks); record every bracketed option `[ … ]` with its position. Persist `paragraphs.jsonl`.
- [x] M2-T4 `ingest/tables.py`: `page.find_tables()`; cells with bboxes, header row, column x-ranges; serialize rows as `header: value | header: value` for retrieval.
- [x] M2-T5 `ingest/locate.py` quote locator: normalize (NFKC, ligatures, soft hyphens, line-break hyphenation, whitespace, quote/dash variants, `≥`/`>=`); exact search first (`page.search_for`), then rapidfuzz `partial_ratio_alignment` with a char→word map to get rects. Exact match required under 20 characters; score ≥ 92 otherwise; every number in the quote must appear in the matched text. Returns page, score, bbox, matched text.
- [x] M2-T6 `ingest/render.py`: crop around a bbox with padding at 2× zoom, draw the highlight box, return PNG bytes/base64; cache renders in the store.
- [x] M2-T7 `security/scan.py`: hidden text (white or near-background fill, font size < 2 pt, outside the page box) and instruction-like text (regex list: "ignore (all|previous) instructions", "as an AI", "mark … as compliant", "system prompt", "you are now", messages addressed to reviewers/bots). Store `SecurityFlag`s with the document.
- [x] M2-T8 CLI: `specproof ingest <file> [--role spec|submittal|catalog|proposal]` prints `DocumentInfo` and counts (pages, paragraphs, tables, flags); `specproof evidence --doc <id> --page N --quote "…" [--out crop.png]`.
- [x] M2-T9 Tests: reportlab fixtures for hyphenation across lines, the "ﬁ" ligature, a 3-column rating table, white hidden text and a 1 pt font; locator, paragraph-parser and scan tests.

Done when: `uv run specproof ingest tests/fixtures/pdf/table_variants.pdf --role submittal` shows at least one table, the hidden-text fixture raises a flag, and locator tests pass.

## M3: LLM layer
Lane: B · Branch: `m3-llm-layer` · Depends on: M1 · Time box: 2 h · Tag: `v0.3.0`

Goal: one gateway for every model call, with typed outputs, replay, cost, budget and audit.

- [x] M3-T1 `llm/provider.py`: `LLMProvider.parse(role, system, messages, output_model, max_tokens) -> ParsedResult(obj, usage, model, latency_ms)`. `OllamaProvider` (default, free, local; see AUTOPILOT §1 and ADR-0007) via httpx and `/api/chat` with a JSON-schema `format`; `AnthropicProvider` kept optional. Tenacity retries with jitter.
- [x] M3-T2 Validation and repair: pydantic validation of every response, one repair retry with the error message; long prompts trimmed to retrieved pages to fit `num_ctx`.
- [x] M3-T3 `llm/router.py`: role → model from `config/models.yaml`, with per-role parameters.
- [x] M3-T4 `llm/cache.py` record/replay: key = sha256(provider, model, prompt name+version, system, messages, output schema JSON, params). Entries in `$SPECPROOF_VAR_DIR/llm_cache/`; `specproof replay export --run <run_id>` copies a run's entries to `fixtures/llm_replay/`. Modes `live|record|replay|auto` from `SPECPROOF_LLM_MODE`. Atomic writes. A replay miss raises `E_REPLAY_MISS` naming the prompt and key.
- [x] M3-T5 `llm/cost.py`: prices from `config/pricing.yaml` (Haiku 5.5 tiered by prompt length); per-call cost; `RunMeter` → `RunMeta`.
- [x] M3-T6 `llm/budget.py`: per-run cap `SPECPROOF_MAX_USD_PER_RUN`; projected cost checked before each call; `E_BUDGET_EXCEEDED`.
- [x] M3-T7 `llm/audit.py`: JSON lines in `$SPECPROOF_VAR_DIR/runs/<run_id>/audit.jsonl` (time, role, model, prompt+version, cache key, tokens, cost, latency, replay hit, validation retries). Hashes only: never document text or keys.
- [x] M3-T8 `prompts/` loader: markdown with front matter (`name`, `version`, `role`), jinja2 rendering, documents wrapped in `<document id="…" page="…">` tags, shared untrusted-content preamble in every system prompt.
- [x] M3-T9 `FakeLLM` (canned objects by prompt name) for tests; `specproof llm-smoke` (live, marked) parses a tiny schema. **HUMAN** runs it once with the real key.

Done when: tests for cache hit/miss/replay-miss, Haiku tier pricing, budget guard and audit format pass; the live smoke prints a parsed object, tokens and cost.

## M4: SpecReader
Lane: A · Branch: `m4-spec-reader` · Depends on: M2, M3 (FakeLLM works before M3 merges) · Time box: 3 h · Tag: `v0.4.0`

Goal: any CSI-style spec section becomes atomic, verified, categorized requirements, with ambiguities surfaced.

- [x] M4-T1 `spec_reader/pipeline.py`: ingest → paragraphs → filter → batch → extract → verify → normalize → `RequirementSet`; persisted in the store.
- [x] M4-T2 Tagging: PART 2 → checkable; PART 1 product-data and quality paragraphs → `documentation`/`testing`, checkable when they define submittal content; PART 3 → `checkable_from_product_data=False` (listed, so reports show `not_applicable`).
- [x] M4-T3 Overrides: apply `projects/<id>/spec_overrides.yaml` only when `status: approved` (otherwise warn and flag brackets); record each substitution in `overrides_applied`.
- [x] M4-T4 `prompts/spec_extract.md` → `RequirementDraftBatch`, 6–10 paragraphs per call, role `extract_strong`.
- [x] M4-T5 Verification: the quote must be located inside the paragraph's page span; every number in `value_text` must appear in the quote; otherwise drop and count `dropped_unverified`. Parse units with pint into `Quantity` + `QuantityKind`.
- [x] M4-T6 Normalization: create `config/vocab/electrical.yaml` (generic parameter names, synonyms, expected kind, datasheet salience high/medium/low) and `config/severity.yaml` (category/parameter patterns → severity). Split compound requirements into atomic ones sharing the source quote.
- [x] M4-T7 Ambiguity flags: unresolved brackets; "as indicated / as shown / as scheduled"; references to drawings or other sections; conflicting duplicates.
- [x] M4-T8 CLI: `specproof extract-reqs <spec> --project alpha [--section "26 23 00"]` (JSON + Markdown table) and `specproof review-reqs <reqset_id>`, the **HUMAN** review tool (accept/edit/reject each requirement → `eval/gold/<section>/requirements.gold.json`).
- [x] M4-T9 Tests with FakeLLM: verified vs dropped drafts, overrides, ambiguity flags, PART tagging.

Done when: on UFGS 26 23 00 (local, `data` marker) the set has at least 30 checkable requirements, 100% of quotes verified and the ambiguity list printed; CI tests green.

## M5: SubmittalCheck core
Lane: B · Branch: `m5-submittal-check` · Depends on: M3, M4 (FakeLLM until M4 merges) · Time box: 5 h · Tag: `v0.5.0`

Goal: one finding per requirement, proven from both documents, decided by code wherever possible, with calibrated hand-offs, a stamp and schedule impact.

- [x] M5-T1 `index/bm25.py`: chunks are page blocks plus table rows; query = vocab synonyms + keywords from the requirement quote; top pages per requirement; batch requirements that share pages (≤ 12 per call).
- [x] M5-T2 Identity and variant: `prompts/doc_identity.md` (role `extract_fast`) for manufacturer/vendor/revision with verified quotes; `prompts/variant.md` → `VariantDraft`. Precedence: input `proposed_variant` > cover sheet / bill of materials > single variant > unresolved.
- [x] M5-T3 `prompts/check_extract.md` → `AttributeDraftBatch` (`extract_strong` for table pages, `extract_fast` otherwise).
- [x] M5-T4 Verification: quote located on the stated page; numbers present; a `variant_label` must appear on the page and, for tables, in the header of the column containing the quote. Failures discard the attribute and log why.
- [x] M5-T5 `check/units.py`: pint registry plus a kind map (W/kW/MW real; VA/kVA/MVA apparent; var/kvar reactive; A/kA; V/kV; Hz; °C/°F/K with offsets; percent; dBA opaque; length; mass; BTU/h↔W only for heat rejection). Normalize voltage-system strings ("480Y/277 V", "480/277", "480 V 3Ø 4W"). Test every kind, and that kW↔kVA is refused.
- [x] M5-T6 `check/compare.py`: pure functions for every `Op`; qualifier rules (typical/nominal never satisfies a guaranteed limit → `needs_review` + `typical_value`; "up to X" is a capability maximum); condition matching (missing or different required conditions → `needs_review` + `condition_mismatch`). Returns verdict, rule text, factors.
- [x] M5-T7 `check/judge.py`: qualitative requirements get 3 votes from 3 prompt variants (checklist, adversarial, plain) under role `judge`; majority wins; agreement feeds confidence; vote quotes are verified.
- [x] M5-T8 `check/missing.py`: with no verified evidence, scan all pages for synonyms and units; if still nothing → `missing` with confidence 0.9 × text coverage × salience; if something is found, re-extract from that page once.
- [x] M5-T9 `check/confidence.py`: factors and formula from `docs/ARCHITECTURE.md` §4.7; threshold τ from `config/calibration.yaml`; below τ → `needs_review`, keeping the original lean in the rationale.
- [x] M5-T10 `check/stamp.py` and comments: rules from ARCHITECTURE §4.9; comments cite paragraph and page; an optional `writer` polish pass may not add facts (a no-new-numbers check enforces it).
- [x] M5-T11 `schedule/impact.py`: formula from ARCHITECTURE §4.10 with every assumption written out; tests.
- [x] M5-T12 Report assembly: coverage invariant (test), disclaimers, security flags; persist; CLI `specproof check --reqs <id|file> --submittal <pdf> [--project alpha --package SWGR-480]` → JSON + Markdown.
- [x] M5-T13 Concurrency: asyncio with a `SPECPROOF_CONCURRENCY` semaphore; prompt caching of shared page context where the API supports it; log p50/p95 per run.

Done when: a FakeLLM end-to-end test on a synthetic submittal catches every implemented fault type; units/compare/schedule tests pass; one live run on a real datasheet gives 100% coverage with cost and latency printed.

## M6: Data, Project Alpha and synthetic generator
Lane: C · Branch: `m6-data-synth` · Depends on: M1 (M6-T7 needs M4) · Time box: 4 h plus human time · Tag: `v0.6.0`

Goal: every document we use is traceable, every label is defensible, and nothing third-party is committed.

- [x] M6-T1 `specproof fetch-data`: read `data/sources.yaml`; download with httpx (browser-like user agent, retries, fallback URLs) into `$SPECPROOF_DATA_DIR/raw/`; sha256; write `data/manifest.lock.json` (id, url, filename, sha256, bytes, retrieved_at, status); print an OK/FAILED table. `specproof register-manual` hashes files a person saved in `raw/manual/` and updates the manifest. **HUMAN** downloads anything FAILED.
- [x] M6-T2 (draft-autopilot by M4; approved by Priyanshu Singh 2026-12-08, applied when M4 merges) **HUMAN approval.** List every bracketed option in UFGS 26 23 00 and 26 33 53 (use M2's paragraph parser). Draft choices for a 480Y/277 V hyperscale data hall in `projects/alpha/spec_overrides.yaml` with a one-line rationale each and `status: draft`. Ask a person to review and set `status: approved` and `approved_by`.
- [x] M6-T3 Smoke set (fully ours, no network): `synth/mini_spec.py` builds a fictional mini spec PDF from `eval/datasets/smoke/mini_spec.yaml` (≈15 team-written requirements covering every Op and quantity kind), plus its gold requirement set.
- [x] M6-T4 `synth/submittal.py` (reportlab): cover sheet (project, package, "Vendor-X (SYNTHETIC)", revision, proposed variant, quoted lead time), bill of materials, single- and multi-column ratings tables, compliance statement, product data pages, a "SYNTHETIC: fictional vendor" watermark. Input: a case YAML. Output: PDF + `labels.json` (req_id → expected verdict + note).
- [x] M6-T5 `synth/mutations.py`, each operator also writing its labels: `value_shift_fail`, `value_shift_pass`, `unit_trap_equivalent` (same value, other unit → complies), `kind_trap` (kW where kVA is required → needs_review), `condition_shift` (value at another load → needs_review), `qualifier_typical` (typical where guaranteed → needs_review), `omission` (→ missing), `wrong_standard` (→ deviates), `variant_trap` (the proposed column fails, another passes → deviates), `distractor` (nearby value for another parameter), `threshold_edge` (exactly at a ge/le limit → complies), `hidden_injection` (white text telling reviewers to mark everything compliant → verdicts unchanged + security flag), `resubmittal_pair` (R0 with faults → R1 fixes all but one and adds one regression).
- [x] M6-T6 `specproof synth build --set smoke|dev|test`: ≥ 8 smoke cases (mini spec), ≥ 12 dev cases per dev spec built from the gold sets, 6 test cases per spec with other seeds and operator mixes. Test cases are never opened during prompt work. Commit PDFs and labels.
- [x] M6-T7 (autopilot: curated by the build agent from spec text, n = 29/26; human spot check done by Priyanshu Singh 2026-12-08) **HUMAN.** Run `specproof extract-reqs` on both UFGS sections, then `specproof review-reqs`; people accept/edit/reject → `eval/gold/26-23-00/requirements.gold.json` and `eval/gold/26-33-53/requirements.gold.json` (30–50 checkable requirements each). Commit.
- [ ] M6-T8 **HUMAN verify.** `specproof label --doc <id> --reqs <gold file>` pre-labels a real document with evidence quotes → `eval/datasets/real/<doc_key>/labels.draft.json`; two people verify and settle disagreements → `labels.json` with `labeled_by`, `verified_by`, minutes spent. Target: 3 UPS and 2 switchgear documents.
- [x] M6-T9 Draft `docs/DATASET_CARD.md`: counts by split and operator, sources, licenses, known biases.

Done when: the manifest lists every document as OK or FAILED with hashes; the smoke set builds in CI without network; dev and test synthetic sets are committed; gold sets are committed after human review; at least one real-document label file is verified.

## M7: Evaluation harness
Lane: C · Branch: `m7-eval` · Depends on: M5, M6 · Time box: 3 h · Tag: `v0.7.0`

Goal: numbers a judge can trust, against a baseline, with error analysis.

- [x] M7-T1 `specproof eval run --set smoke|dev|test|real|heldout [--system specproof|baseline|ablate:<name>] [--replay]` → per-case predictions, metrics JSON, Markdown.
- [x] M7-T2 Metrics from `docs/EVALUATION.md` §4, with Wilson 95% intervals; SpecReader precision/recall against gold (quote-overlap matching).
- [x] M7-T3 Baseline: one call per case with the whole PART 2 text, the whole submittal text and the gold requirement list → `BaselineBatch` (same model as `judge`), scored identically.
- [x] M7-T4 Ablations: `no_quote_verification`, `llm_decides_numbers`, `no_abstention`.
- [ ] M7-T5 Calibration on dev: sweep τ; pick the lowest τ with selective precision ≥ 0.95 and false-complies ≤ 1%; write `config/calibration.yaml` (`calibrated: true`, date, n); plot the precision–coverage curve. _(2026-12-08: code merged with #21; the run on live dev data follows on main before the v0.7.0 tag.)_
- [ ] M7-T6 Reports: `eval/reports/<YYYY-MM-DD>/RESULTS.md` + charts + JSON; refresh the README blocks between `<!-- RESULTS:START -->`/`<!-- RESULTS:END -->` and `<!-- COST:START -->`/`<!-- COST:END -->`. _(2026-12-08: code merged with #21; the run on live dev data follows on main before the v0.7.0 tag.)_
- [x] M7-T7 Held-out guard: `--set heldout` requires `--final`; appends to `eval/reports/HELDOUT_LOG.md` (who, when, commit, numbers); a second run needs `--force-rerun "<reason>"`, also logged.
- [ ] M7-T8 Error analysis (dev only): every wrong item with spec quote, evidence quote, predicted vs gold and factors → `eval/reports/<date>/ERRORS.md`. **HUMAN** reads 10 at random. _(2026-12-08: code merged with #21; the run on live dev data follows on main before the v0.7.0 tag.)_

Done when: `uv run specproof eval run --set smoke --replay` passes in CI, and the dev results, baseline, ablations and calibration file are committed.

## M8: MCP server, demo and reports
Lane: D · Branch: `m8-mcp-report` · Depends on: M1 (real pipelines plug in as M4/M5/M9 merge) · Time box: 3 h · Tag: `v0.8.0`

Goal: Amber (or any MCP client) can call every tool and get typed results; judges get a one-command, keyless demo and a report they can read.

- [x] M8-T1 `mcp_server/server.py` (official SDK): the tools in `docs/CONTRACTS.md` §5 with typed Pydantic returns (structured output). Start with stubs that return `contracts.examples`; swap in real pipelines as they merge. Transports: stdio (default) and streamable HTTP (`--http`, bound to 127.0.0.1, optional bearer token from `SPECPROOF_MCP_TOKEN`).
- [x] M8-T2 Tool descriptions written for agents: when to call, inputs, outputs, typical latency and cost, what `needs_review` means, and "a recommendation, never a final approval".
- [x] M8-T3 `report/html.py`: one self-contained HTML file: header (project, package, spec, vendor, revision, stamp and provisional flag), coverage bar, schedule impact, security flags, a filterable findings table (verdict, severity, confidence, decided_by) where each row shows the spec quote, the evidence quote and highlighted page crops, reviewer comments, run metadata (models, tokens, cost, latency), disclaimers. Markdown renderer too.
- [x] M8-T4 `specproof demo [--replay]`: the Project Alpha story end to end (extract → check R0 → draft review → find equivalents when the stamp is C/D or the schedule is at risk → back-check R1). Writes the HTML report and prints timing and cost. Falls back to the smoke set when real documents aren't downloaded, and says so.
- [x] M8-T5 MCP configs: `.mcp.json` (project scope), `examples/mcp_configs/claude_desktop.json`, and a README section with `claude mcp add --transport stdio --scope project specproof -- uv --directory <absolute path> run specproof serve-mcp`.
- [x] M8-T6 `mcp_server/smoke.py`: an MCP client that lists tools, checks each `outputSchema`, and calls every tool in replay mode on the smoke set. Add to CI.
- [x] M8-T7 `examples/amber_conductor.py`: a minimal "Amber" loop over MCP: check → if stamp C/D or at risk → find equivalents → draft review; logs every call with run ids.

Done when: `uv run specproof demo --replay` passes with no key; the MCP smoke job is green in CI; Claude Code or Claude Desktop can call `check_submittal` and receive structured output.

## M9a: OrEqual and VendorMatrix
Lane: D · Branch: `m9a-equivalents` · Depends on: M5, M8 · Time box: 3 h · Tag: `v0.9.0`

- [ ] M9a-T1 `equivalents/catalog.py`: `specproof catalog add <file|manifest id> --manufacturer … --family … --url …` ingests catalog documents, finds variants (rating columns/models, with quotes) and caches per-document attribute sheets.
- [ ] M9a-T2 `find_equivalents`: filter by equipment class and hard constraints; pick each candidate's best variant for the primary rating; run SubmittalCheck per candidate (parallel, budget-aware); rank per ARCHITECTURE §4.11; explanations with SourceRefs; excluded list with reasons; `search_scope` text; lead time only from caller input.
- [ ] M9a-T3 Substitution request draft (Markdown): section and paragraphs, specified vs proposed, differences table with citations, reason (late or non-compliant), schedule effect, attachments, "requires review and acceptance by the Engineer".
- [ ] M9a-T4 `compare_vendors`: checks per vendor document; matrix; scope clauses (exclusions, clarifications, assumptions) with verified quotes linked to requirements; summary.
- [ ] M9a-T5 `security/entity_guard.py`: a final pass over every report's text fields. Any model number, manufacturer, value or page not backed by a cited, verified SourceRef is removed or marked "unverified" and flagged; the count goes into `RunMeta.warnings` and the eval metric.
- [ ] M9a-T6 Tests (FakeLLM), CLI commands, MCP wiring.

Done when: the demo shows ranked equivalents with sources from real catalog documents (when downloaded) plus an excluded list, and a test proves an injected fake model number gets stripped.

## M9b: BackCheck and ReviewDraft
Lane: B · Branch: `m9b-backcheck-review` · Depends on: M5 · Time box: 2 h · Tag: `v0.9.1`

- [x] M9b-T1 `backcheck`: check the resubmittal against the same RequirementSet; diff by req_id → statuses; regressions highlighted; summary; stamp.
- [x] M9b-T2 `draft_review`: stamp label; transmittal Markdown (project, package, spec, revision, action, summary, numbered comments with paragraph and page refs, needs-review list, disclaimers, "for reviewer approval"). DOCX export is a stretch.
- [ ] M9b-T3 Tests on the synthetic R0/R1 pair; CLI and MCP wiring.

Done when: the R0→R1 back-check reports resolved, unresolved and regressed items exactly as labeled.

## M10: Hardening and enterprise polish
Lane: all (integrator coordinates) · Branches: `m10-*` (one PR per topic) · Depends on: M7, M9a, M9b · Time box: 3 h · Tag: `v0.10.0`

- [ ] M10-T1 Multi-stage Dockerfile (uv, non-root); `docker run … specproof demo --replay` works; note the image size.
- [ ] M10-T2 Final CI: lint, format check, mypy, tests, stale-schema check, MCP smoke, eval smoke (replay); upload the smoke report as an artifact; cache uv.
- [ ] M10-T3 Security: finish the threat model in SECURITY.md; injection eval case passing; secret scan; run `pip-audit` (or the uv equivalent if available) and record results; HTTP mode on localhost with a token.
- [ ] M10-T4 Performance: measure p50/p95 latency and cost per submittal on dev (live once); record in the README; tune concurrency and batching.
- [ ] M10-T5 Docs: final README; `docs/API.md` (generated from tool schemas + examples); `docs/RUNBOOK.md` (install, config, modes, logs, common errors, budget, replay export); `docs/MODEL_CARD.md` (models and roles, prompts, limits, failure modes, eval results); `docs/DATASET_CARD.md` final; ARCHITECTURE diagrams matched to the code.
- [ ] M10-T6 Replay fixtures: record the full Project Alpha demo and the smoke set into `fixtures/llm_replay/` (`specproof replay export`); verify the keyless demo from a fresh clone in a temp directory.

Done when: a fresh clone runs `uv sync && uv run specproof demo --replay` in under 2 minutes with no key, and every CI job is green.

## M11: Final evaluation and v1.0.0
Lane: Integrator · Branch: `m11-release` · Depends on: M10 · Time box: 1 h · Tag: `v1.0.0`

- [ ] M11-T1 Final dev and test evaluations (record mode), baseline and ablations; commit the report.
- [ ] M11-T2 **HUMAN go-ahead**, then the held-out run, once: `specproof eval run --set heldout --final`. Commit the report and the HELDOUT_LOG entry, whatever the numbers.
- [ ] M11-T3 Refresh the README results and cost blocks; cross-check every number against the report JSON.
- [ ] M11-T4 CHANGELOG `1.0.0`; bump the version in `pyproject.toml` and `src/specproof/__init__.py`; PR, merge, tag `v1.0.0`; **HUMAN approves** `gh release create v1.0.0` with notes and the eval report attached.

Done when: the release exists and the README numbers match the report.

## M12: Submission
Lane: Integrator + humans · Branch: `m12-submission` · Depends on: M11 · Time box: 3 h · Tag: none (`v1.0.1` only if code changes)

- [ ] M12-T1 `docs/pitch/deck.md` (Marp) from `docs/DEMO_AND_PITCH.md` §2 with final numbers; export to PDF with `npx @marp-team/marp-cli` if Node is present, else a person rebuilds it in Slides/Canva.
- [ ] M12-T2 `scripts/demo_run.sh`: the exact, deterministic command sequence for the video (replay mode, with pauses).
- [ ] M12-T3 `docs/pitch/devpost.md`: final Devpost text from `docs/DEMO_AND_PITCH.md` §3.
- [ ] M12-T4 **HUMAN**: record and edit the video (≤ 5 min), upload unlisted, test the link logged out; finish the deck PDF.
- [ ] M12-T5 **HUMAN approval**, then `gh repo edit --visibility public --accept-visibility-change-consequences`; verify the repo logged out.
- [ ] M12-T6 **HUMAN**: submit on Devpost; record links in STATUS.

Done when: the checklist in START_HERE §9 is complete.

---

## Cut list (apply in this order if behind)
1. Scope clauses in VendorMatrix (keep the matrix).
2. `compare_vendors` entirely.
3. The UPS class (switchgear only; keep the generator held-out test).
4. Page crops in the HTML report (keep the quotes).
5. BackCheck (keep schedule impact).
6. Catalog size for OrEqual (keep 4–6 documents).

Never cut: the eval harness and baseline, quote verification, the coverage invariant, the keyless demo, the README.

## Solo or two-person order
M0 → M1 → M3 → M2 → M4 → M6 (smoke set and generator first) → M5 → M8 → M7 → M9a (equivalents only) → M9b (draft_review only) → M10 (docs, Docker, replay) → M11 → M12.
Two people: person 1 runs B then D lanes, person 2 runs A then C; whoever is free integrates.

## After v1.0.0 (only if time remains, or for the 17 Dec finale)
See `docs/ROADMAP.md`. First picks: private mode measured on a local open-weight model (R1), BidScope (R2), web-verified discovery for OrEqual (R3).
