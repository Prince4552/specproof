# Architecture

SpecProof answers one question with proof: *does this equipment submittal meet our spec, and if not, or if it arrives too late, what else does?* The core idea: **the model reads, code decides, and nothing is said without a located quote.**

## 1. Context

```mermaid
flowchart LR
  Amber["Kaya Amber<br/>(or any MCP client)"] -- "MCP tools, typed JSON" --> SP["SpecProof MCP server"]
  Eng["Engineer / PM<br/>CLI + HTML report"] --> SP
  SP --> Store[("Content-addressed store<br/>$SPECPROOF_VAR_DIR/store")]
  SP --> GW["LLM gateway<br/>routing · replay · cost · budget · audit"]
  GW --> Cloud["Local model via Ollama (default, free)<br/>Anthropic API (optional, unused)"]
  GW -. "private mode" .-> Local["Local OpenAI-compatible server<br/>(open-weight model)"]
  Catalog[("Manufacturer catalog<br/>public datasheets")] --> SP
```

## 2. Components

| Module | Responsibility |
|---|---|
| `contracts/` | Pydantic models, LLM output shapes, MCP inputs, ids, examples (frozen) |
| `store.py` | Content-addressed documents and JSON artifacts; atomic writes |
| `ingest/` | PDF/DOCX parsing; words with boxes; spec paragraphs; tables; quote locator; page renders |
| `security/` | Hidden/instruction-like text scan at ingest; entity guard on outputs |
| `index/` | BM25 over page blocks and serialized table rows |
| `llm/` | Provider adapters, role router, record/replay cache, cost meter, budget guard, audit log, prompt loader |
| `spec_reader/` | Spec → `RequirementSet` |
| `check/` | Retrieval → extraction → verification → units → comparison / judging → missing logic → confidence → stamp → comments |
| `schedule/` | Schedule-impact arithmetic |
| `backcheck/`, `equivalents/`, `vendors/`, `review/` | The other specialists, all built on `check/` |
| `report/` | JSON, Markdown and self-contained HTML |
| `synth/`, `eval/` | Synthetic data with seeded faults; evaluation, baseline, ablations, calibration |
| `mcp_server/` | Tools over stdio and streamable HTTP; smoke client |

## 3. Pipelines

### 3.1 SpecReader
```mermaid
flowchart TD
  A[Spec PDF/DOCX] --> B[Ingest: words + boxes, pages]
  B --> C[Paragraphs: PART 1/2/3, numbers, strip spec-writer notes, find brackets]
  C --> D[Apply approved project overrides, with provenance]
  D --> E["Model drafts atomic requirements<br/>(structured output, verbatim quote)"]
  E --> F[Code verifies: quote inside the paragraph, numbers in the quote, units parse]
  F --> G[Normalize: parameter vocab, op, quantity kind, severity]
  G --> H[Flag ambiguity; mark checkable_from_product_data]
  H --> I[RequirementSet]
```

### 3.2 SubmittalCheck
1. **Ingest** the submittal; scan for hidden or instruction-like text.
2. **Identify** vendor, manufacturer and revision from quoted text; **resolve the variant** (rating column or model) from the caller's input, the cover sheet, the bill of materials, or a single-variant document. Otherwise it stays unresolved.
3. **Retrieve** candidate pages per requirement (BM25 over blocks and table rows, with vocab synonyms and quote keywords) and batch requirements that share pages.
4. **Extract** attribute drafts per batch (structured output; verbatim quote, page, value, unit, qualifier, conditions, variant label).
5. **Verify** each draft: quote located on that page; numbers present in the quote; the variant label on the page and in the right table column. Failures are discarded and logged.
6. **Normalize** units into canonical units within one quantity kind.
7. **Decide**: deterministic comparison for every op except `qualitative`; a 3-vote model judgment for qualitative requirements.
8. **Missing logic**: with no verified evidence, a full-document keyword scan, then `missing` or one re-extraction.
9. **Confidence** per finding; below τ → `needs_review`.
10. **Coverage**: exactly one finding per requirement (`unaccounted == 0`).
11. **Stamp, comments, schedule impact, disclaimers** → `ComplianceReport` → entity guard → store → renderers.

### 3.3 BackCheck
Run SubmittalCheck on the resubmittal with the same `RequirementSet`, then diff by `req_id`: deviates/missing → complies = **resolved**; still deviates/missing = **unresolved**; complies → deviates/missing = **regressed** (highlighted); anything → needs_review = **now_needs_review**; new requirement = **new**.

### 3.4 OrEqual
Filter catalog documents by equipment class and hard constraints → pick each candidate's best variant for the primary rating → run SubmittalCheck per candidate → rank (§4.11) → explain with citations → list exclusions with reasons → draft a substitution request. Lead times only come from the caller. The search scope is always stated.

### 3.5 VendorMatrix
SubmittalCheck per vendor document → pivot into requirement × vendor cells → extract scope clauses (exclusions, clarifications, assumptions) with verified quotes and link them to requirements.

## 4. Core algorithms

### 4.1 Quote verification and boxes
Normalize both quote and page text: NFKC, ligatures (ﬁ→fi), soft hyphens, line-break hyphenation, whitespace, quote and dash variants, `≥`/`>=`. Try `page.search_for(quote)` first (exact, gives rects). Otherwise use rapidfuzz `partial_ratio_alignment` on normalized text, map character offsets back to words and union their boxes per line. Quotes under 20 characters must match exactly; longer ones need a score ≥ 92. Every number in the quote must appear in the matched text. The result goes into `SourceRef.match_score` and `bbox`.

### 4.2 Units and quantity kinds
pint does the conversion; a kind map decides what may be converted. Real power (W, kW, MW), apparent power (VA, kVA, MVA) and reactive power (var, kvar) are **never** converted into each other. A kVA requirement met only by a kW figure is `needs_review` with flag `kind_mismatch`, even when a power factor is printed. Temperatures convert with offsets (°F ↔ °C). dBA is compared only with dBA. BTU/h ↔ W is allowed only for heat rejection. Voltage-system strings ("480Y/277 V", "480/277", "480 V 3Ø 4W") normalize to a canonical form for `one_of`.

### 4.3 Comparator semantics

| Op | Complies when | Notes |
|---|---|---|
| ge / gt / le / lt / eq | the normalized provided value meets the bound | `eq` exact unless the requirement states a tolerance |
| between | provided value ∈ [target, target_max] | inclusive |
| supports | the provided capability range contains the required point or range | e.g. "380–480 V" supports 480 V |
| one_of | the normalized provided text equals an allowed value | voltage systems, bus material, enclosure type |
| contains_all | every allowed value appears | e.g. required listings |
| exists / is_true | verified affirmative evidence exists | absence leads to the missing logic, never to `deviates` |
| qualitative | 3-vote majority | `decided_by = llm` |

### 4.4 Qualifiers and conditions
- `typical` or `nominal` values never satisfy a guaranteed minimum or maximum alone → `needs_review`, flag `typical_value`.
- "up to X" is a capability maximum: it can satisfy a ≥ requirement only as `supports`.
- Every condition on a requirement (load %, ambient, altitude, power factor, voltage) must appear on the attribute with an equal or compatible value. If it's missing or different → `needs_review`, flag `condition_mismatch`. Example: the spec wants efficiency ≥ 96% *at 50% load* and the datasheet gives 96.5% at 100% load → needs_review, never complies.

### 4.5 Variant resolution
Datasheets often cover a family (columns for 250/300/400/500 kVA, or several models). The checked variant comes from, in order: the caller's `proposed_variant`; a quoted cover sheet or bill of materials; a single-variant document. For table values, the attribute's `variant_label` must match the header of the column whose x-range contains the quote's box. If the variant can't be resolved, decide only where every variant agrees; otherwise `needs_review`, flag `variant_ambiguous`.

### 4.6 Missing vs needs_review
- **missing**: verified retrieval and a full-document keyword scan found nothing for the parameter. Typical cause: the vendor didn't state it.
- **needs_review**: something relevant exists but can't be decided safely (condition mismatch, typical value, kind mismatch, variant ambiguity, spec ambiguity, low confidence, or a security flag on the evidence page).

### 4.7 Confidence
Each finding gets factors in [0, 1], stored in `confidence_factors`, and a product:
- **Rule-decided:** `c = 0.99 × q × u × k × v`
  - `q` quote: 1.00 exact · 0.95 fuzzy ≥ 97 · 0.85 fuzzy ≥ 92
  - `u` unit: 1.00 explicit, same kind · 0.85 taken from a table header or context · 0.60 no unit printed
  - `k` conditions: 1.00 all required conditions matched, or none required · 0.80 none required, but the vocab marks the parameter as condition-sensitive (e.g. efficiency) and the attribute states no condition · (a mismatch forces needs_review)
  - `v` variant: 1.00 single or resolved from input or quote · 0.60 resolved heuristically · (ambiguous forces needs_review)
- **Model-decided (qualitative):** `c = 0.90 × agreement × q` where agreement = votes for the majority / 3.
- **Missing:** `c = 0.90 × text_coverage × salience` (text_coverage = pages with extractable text / pages; salience 1.0 / 0.8 / 0.6 for parameters that datasheets usually / sometimes / rarely state).
- A security flag on the evidence page multiplies `c` by 0.5 and adds flag `injection_nearby`.

### 4.8 Abstention and calibration
If `c < τ` → `needs_review`, keeping the original lean in the rationale. τ defaults to 0.80 and is calibrated in M7 on the dev split: the lowest τ such that **selective precision** (accuracy on auto-decided items) ≥ 0.95 **and** the false-complies rate ≤ 1%. This is split-conformal-style selective prediction; with small n we also report the Wilson interval of the achieved precision. Calibration never touches test or held-out data.

### 4.9 Severity and stamp
Severity comes from `config/severity.yaml` (generic category and parameter patterns). Critical: system voltage, current and short-circuit ratings, listings, arc resistance, rated kVA/kW, battery runtime. Major: efficiency, THD, temperature rise, sound, dimensions with stated limits. Minor: documentation, finish, nameplates.

| Stamp | Rule |
|---|---|
| D Rejected | a fundamental requirement deviates (equipment type, system voltage, phase/wire configuration, frequency) |
| C Revise and resubmit | any critical or major deviation, or any critical missing |
| B Make corrections noted | only minor deviations or missing items |
| A No exceptions taken | everything complies or is not applicable |

`stamp_provisional = true` when any critical finding is `needs_review`. `stamp_confidence` = the lowest confidence among the findings that drive the stamp. `requires_human_approval` is always true.

### 4.10 Schedule impact
Inputs come from `ProjectContext` (from Amber or `projects/<id>/project.yaml`):
```
cycles      = 0 for stamp A/B; 1 for C; 1 for D (with a note that more are likely)
approval    = submittal_date + review_cycle_days + cycles × (resubmittal_prep_days + review_cycle_days)
delivery    = approval + quoted_lead_time_weeks × 7 + shipping_days      (release for fabrication = approval)
float_days  = need_on_site_date − delivery
at_risk     = float_days < 0  or  approval > order_by_date
```
Every input and default used is written into `assumptions`. Missing inputs leave the dependent fields null; nothing is predicted.

### 4.11 Equivalents ranking
For each candidate: `blocking` = critical deviations; `unknown_critical` = critical missing or needs_review; `fit_score` = severity-weighted share of checkable requirements that comply (critical 3, major 2, minor 1). Sort by `(blocking ↑, unknown_critical ↑, fit_score ↓, mean confidence ↓)`. Candidates with blocking > 0 move to `excluded` with the reasons. Every `why_matches`/`why_falls_short` line cites a SourceRef. Lead time is shown only when the caller supplied it, with its source.

### 4.12 Prompt-injection defense
1. System prompts state that document text is untrusted data; documents are wrapped in `<document>` tags.
2. Numeric and listing verdicts are decided by code from verified quotes, so injected text can't flip them.
3. At ingest, hidden text (white or near-background fill, size < 2 pt, outside the page) and instruction-like phrases become `SecurityFlag`s shown in the report.
4. Qualitative judgments next to a flag lose confidence (§4.7) and are labeled.
5. The eval has an injection operator; the target is zero verdict flips.

### 4.13 Entity guard
A final pass over every outgoing report: any model number, manufacturer, standard, value or page in free text that isn't backed by a verified SourceRef in that report is removed or marked "unverified". The count is reported (target 0) and checked in the eval.

## 5. LLM gateway (`llm/`)
- **Providers:** `OllamaProvider` is the default: a local open-weight model (e.g. `qwen3:8b`) through Ollama's `/api/chat` with a JSON-schema `format`, then pydantic validation + one repair retry. Free, offline, no data leaves the machine (ADR-0007). `AnthropicProvider` is optional and unused.
- **Roles** (`config/models.yaml`): all roles map to the local model by default; a bigger local model can be assigned to `extract_strong`/`judge` if RAM allows.
- **Record/replay cache:** the key covers provider, model, prompt name and version, system, messages, output schema and params. Modes `live | record | replay | auto`. Curated runs export to `fixtures/llm_replay/` for CI and the keyless demo.
- **Cost meter:** `config/pricing.yaml` (Haiku 5.5 priced by prompt length). **Budget guard:** per-run cap. **Audit log:** JSON lines per call, with hashes rather than document text.
- **Prompts:** versioned markdown templates; the version is part of the cache key.
- **Throughput:** asyncio with a semaphore (`SPECPROOF_CONCURRENCY`, default 6); requirements sharing pages are batched; shared page context uses prompt caching where the API supports it.

## 6. Storage
```
$SPECPROOF_VAR_DIR/
  store/documents/<doc_id>/{meta.json, pages.jsonl, paragraphs.jsonl, tables.jsonl, flags.json, render/}
  store/reqsets/<reqset_id>.json
  store/reports/<report_id>.json      (+ .md, .html)
  store/equivalents/, backchecks/, matrices/, drafts/
  llm_cache/<key>.json
  runs/<run_id>/{run.json, audit.jsonl}
$SPECPROOF_DATA_DIR/raw/              third-party downloads (never in git)
fixtures/llm_replay/                  curated replay entries (in git)
```
Files plus content addressing keep v1 inspectable and easy to back up (ADR-0005). A database is roadmap work.

## 7. Interfaces
- **MCP:** stdio (default) or streamable HTTP on 127.0.0.1 with an optional bearer token. Typed outputs (ADR-0002).
- **CLI:** `ingest`, `evidence`, `extract-reqs`, `review-reqs`, `check`, `backcheck`, `equivalents`, `compare`, `draft-review`, `catalog add`, `fetch-data`, `register-manual`, `synth build`, `label`, `eval run`, `replay export`, `demo`, `serve-mcp`, `export-schemas`, `version`.
- **Python:** each specialist exposes one async function taking and returning contract models.

## 8. Security and privacy
Threat model and controls: `SECURITY.md`. In short: documents are untrusted input; secrets come only from the environment and are never logged; third-party documents stay outside git; the HTTP transport binds to localhost; private mode keeps every byte on the customer's hardware.

## 9. Observability
Structured logs (JSON lines with `SPECPROOF_LOG_JSON=1`); `RunMeta` on every output (models, tokens, cost, latency, replay hits, warnings); a per-run audit log; p50/p95 latency printed by `check` and `eval`.

## 10. Deployment
- **Local:** `uv sync && uv run specproof …`
- **Container:** multi-stage Docker image, non-root; replay demo runs offline.
- **Private mode:** `SPECPROOF_PROVIDER=openai_compat` pointing at a local OpenAI-compatible server running an open-weight model; eval reports the accuracy gap against cloud.

## 11. Performance budget (targets, measured in M10)
Per submittal with ≤ 60 requirements: about 6–12 extraction calls, ≤ 15 qualitative votes, 1 identity call and 1 variant call. $0 per run (local model). Latency depends on the laptop: report p50/p95 with the hardware.
