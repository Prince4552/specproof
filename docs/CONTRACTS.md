# Contracts and MCP tool API

**Source of truth:** `src/specproof/contracts/` (pydantic v2). This page explains it. If they ever disagree, the code wins and this page gets fixed in the same PR.
**Schema version:** `1.0`. **Frozen** after M1 (tag `v0.1.0`). Changes need an ADR, a `SCHEMA_VERSION` bump, regenerated `schemas/` and updated examples.

## 1. Design rules
1. Every model forbids unknown fields (`extra="forbid"`), so typos fail loudly.
2. Every claim about a document carries a `SourceRef` whose `quote` code has located on that page (`match_score`, `bbox`).
3. Reports always set `requires_human_approval: true`. SpecProof recommends; people approve.
4. Ids derived from inputs are deterministic (`ids.stable_id`), so replay runs produce identical reports apart from `run_id` and timestamps.
5. Model-facing shapes (`llm_io.py`) obey Claude structured-output limits: every field required (nullable instead of optional), no dicts, no recursion, no `oneOf`, no numeric/length constraints. A test enforces this (`schema_tools.structured_output_issues`).

## 2. Ids

| Id | Format | Built from |
|---|---|---|
| `doc_id` | `doc_<16 hex>` | sha256 of the file bytes |
| `req_id` | `262300/2.2.1#3` | section, paragraph, ordinal within the paragraph |
| `reqset_id` | `rqs_<16 hex>` | spec doc id + project + overrides hash + prompt versions |
| `report_id` | `rpt_<16 hex>` | reqset id + submittal doc id + prompt versions |
| `finding_id` | `fnd_<16 hex>` | report id + req id |
| `run_id` | `run_<UTC time>_<6 hex>` | random; excluded from determinism checks |

## 3. Enumerations (`enums.py`)

| Enum | Values | Notes |
|---|---|---|
| `Verdict` | complies, deviates, missing, needs_review, not_applicable | `not_applicable` = can't be judged from product data (e.g. field tests) |
| `Severity` | critical, major, minor | from `config/severity.yaml` (generic patterns) |
| `DecidedBy` | rule, llm, human, none | `rule` = deterministic code |
| `Op` | ge, le, gt, lt, eq, between, one_of, contains_all, exists, is_true, supports, qualitative | `supports`: a capability range must include the required point |
| `QuantityKind` | voltage, current, real_power, apparent_power, reactive_power, frequency, temperature, ratio, sound_level, length, mass, time, energy, count, text, other | code never converts across kinds |
| `Qualifier` | exact, min, max, up_to, typical, nominal, range, unspecified | `typical` never satisfies a guaranteed limit alone |
| `Stamp` | A, B, C, D | A No exceptions taken · B Make corrections noted · C Revise and resubmit · D Rejected |
| `DocRole` | spec, submittal, catalog, proposal, other | |
| `BackCheckStatus` | resolved, unresolved, regressed, now_needs_review, still_ok, new | |
| `SecurityFlagKind` | instruction_like_text, hidden_text, tiny_font, other | |
| `LLMMode` | live, record, replay, auto | |
| `ScopeClauseKind` | exclusion, clarification, assumption, deviation_statement | |

## 4. Models (`models.py`)

### Provenance and values
- **SourceRef**: `doc_id`, `file_name`, `page` (1-based; null for DOCX), `paragraph_id`, `quote` (verbatim, ≤ 600 chars), `bbox` [x0, y0, x1, y1] in PDF points, `match_score` (0–100), `url`, `doc_revision`.
- **DocumentInfo**: `doc_id`, `sha256`, `file_name`, `role`, `pages`, `title`, `manufacturer`, `product_family`, `revision`, `url`, `retrieved_at`, `synthetic`.
- **Quantity**: `text` (as written), `value`, `value_max`, `unit`, `norm_value`, `norm_value_max`, `norm_unit`, `kind`, `qualifier`.
- **Condition**: `key` (e.g. `load_pct`, `ambient_c`, `altitude_m`, `power_factor`), `op` (eq/ge/le/between), `value`, `value_max`, `unit`, `text`.

### SpecReader
- **Override**: a resolved bracket option: `paragraph_id`, `original_text`, `chosen_text`, `rationale`, `approved_by`.
- **Requirement**: `req_id`, `spec_section`, `paragraph_id`, `text`, `category`, `parameter`, `op`, `target`, `allowed_values`, `conditions`, `mandatory`, `checkable_from_product_data`, `severity`, `ambiguity`, `source`.
- **RequirementSet**: `reqset_id`, `project_id`, `spec_section`, `spec_title`, `equipment_class`, `spec_doc`, `overrides_applied`, `requirements`, `paragraphs_scanned`, `dropped_unverified`, `run`.

### SubmittalCheck
- **ProductAttribute**: a verified value: `parameter`, `value`, `conditions`, `variant_label`, `source`, `extraction_confidence`.
- **Finding**: `finding_id`, `req_id`, `parameter`, `verdict`, `severity`, `decided_by`, `confidence`, `confidence_factors`, `required_text`, `required`, `provided`, `spec_ref`, `evidence_refs`, `rule`, `rationale`, `flags`, `reviewer_comment`.
- **Coverage**: `requirements_total`, `findings_total`, `by_verdict`, `auto_decided`, `needs_review`, `unaccounted` (must be 0).
- **ProjectContext**: dates Amber already knows: `submittal_date`, `review_cycle_days` (14), `resubmittal_prep_days` (7), `shipping_days` (7), `quoted_lead_time_weeks`, `order_by_date`, `need_on_site_date`.
- **ScheduleImpact**: `expected_resubmittal_cycles`, `projected_approval_date`, `projected_delivery_date`, `float_days`, `misses_order_by`, `at_risk`, `assumptions`.
- **VariantContext**: `resolved_variant`, `method` (input / cover_sheet / bill_of_materials / single_variant / unresolved), `candidates_seen`, `source`.
- **ComplianceReport**: `report_id`, `project_id`, `reqset_id`, `spec_section`, `submittal`, `vendor_as_stated`, `variant`, `stamp_recommendation`, `stamp_provisional`, `stamp_confidence`, `requires_human_approval`, `summary`, `coverage`, `findings`, `reviewer_comments`, `schedule_impact`, `security_flags`, `disclaimers`, `run`.

### Other agents
- **BackCheckReport**: `items` of `BackCheckItem` (`req_id`, `prior_verdict`, `new_verdict`, `status`, `note`, `evidence_ref`), `counts`, `stamp_recommendation`, `summary`.
- **EquivalentsReport**: ranked `Candidate`s (`manufacturer` and `product_family` verbatim from documents, `variant`, `source_docs`, `report_id`, `counts`, `blocking`, `unknowns` with questions for the vendor, `fit_score`, `confidence`, `why_matches`, `why_falls_short`, caller-supplied `lead_time_weeks`), `excluded`, `search_scope` (never implies a market-wide search), `substitution_request_markdown`.
- **VendorMatrix**: `vendors` (`VendorColumn`), `rows` (`MatrixRow` → `MatrixCell`), `scope_clauses` (`ScopeClause` with verified quotes), `summary`.
- **ReviewDraft**: `stamp`, `stamp_label`, `transmittal_markdown`, `comments`.
- **Evidence**: `source`, `page_text_excerpt`, `image_png_base64` (page crop with the quote boxed).
- **ServerInfo**, **ErrorInfo** (`code`, `message`, `retryable`).
- **RunMeta**: `run_id`, `started_at`, `duration_ms`, `mode`, `models`, `llm_calls`, token counts, `replay_hits`, `cost_usd`, `prompt_versions`, `warnings`.

Full JSON examples of every report: `src/specproof/contracts/examples.py` (all fictional and marked synthetic). JSON Schemas: `schemas/`.

## 5. MCP tools
Every tool returns a typed model, so MCP clients receive `structuredContent` validated against the published `outputSchema` (plus the same JSON as text for older clients). Inputs are in `mcp_io.py`.

| Tool | Input | Output | Typical latency (live) | Notes |
|---|---|---|---|---|
| `extract_requirements` | `ExtractRequirementsInput` (spec `DocumentRef`, project, section, equipment class, apply overrides) | `RequirementSet` | 30–120 s per section | Run once per spec; reuse the `reqset_id` |
| `check_submittal` | `CheckSubmittalInput` (reqset id, submittal, `ProjectContext`, proposed variant) | `ComplianceReport` | 30–90 s | The main tool. `needs_review` means a person must decide |
| `backcheck_submittal` | `BackcheckInput` (prior report id, resubmittal) | `BackCheckReport` | 30–90 s | Flags regressions |
| `find_equivalents` | `FindEquivalentsInput` (reqset id, basis of design, max candidates, need-on-site date, caller-supplied lead times, exclusions) | `EquivalentsReport` | 1–4 min | Local catalog only; every candidate checked against the spec |
| `compare_vendors` | `CompareVendorsInput` (reqset id, 2–8 vendor documents) | `VendorMatrix` | 1–5 min | Technical comparison; commercial leveling stays in Kaya |
| `draft_review` | `DraftReviewInput` (report id, reviewer name) | `ReviewDraft` | < 10 s | Draft only; a person stamps |
| `get_evidence` | `GetEvidenceInput` (doc id, page, quote or bbox) | `Evidence` | < 2 s | Shows the proof |
| `get_report` | `GetReportInput` (report id) | `ComplianceReport` | < 1 s | Any stored report |
| `ingest_document` | `IngestDocumentInput` (document, role, manufacturer, family, url) | `DocumentInfo` | 1–10 s | Adds to projects or the catalog |
| `server_info` | none | `ServerInfo` | < 1 s | Version, mode, models, catalog size |

Errors come back as MCP tool errors whose text is an `ErrorInfo` JSON: `E_INVALID_INPUT`, `E_DOC_NOT_FOUND`, `E_PARSE_FAILED`, `E_BUDGET_EXCEEDED`, `E_LLM_UNAVAILABLE`, `E_REPLAY_MISS`, `E_CONTRACT_VIOLATION`, `E_INTERNAL`, each with `retryable`.

### How Amber would use it

| Amber event | SpecProof call | Amber's next step |
|---|---|---|
| Spec section issued or revised | `extract_requirements` | store `reqset_id` on the package |
| Vendor submittal received | `check_submittal` with the package's `ProjectContext` | stamp C/D or `at_risk` → notify the PM; attach the HTML report |
| Stamp C/D, or delivery after the need-on-site date | `find_equivalents` with known lead times | PM decides whether to request a substitution |
| Resubmittal received | `backcheck_submittal` | regressions → escalate |
| Bids from several vendors | `compare_vendors` | feed Kaya's commercial bid leveling |
| PM asks "show me" | `get_evidence` | display the page crop |
| Review ready | `draft_review` | PM edits and stamps; Amber sends the transmittal after approval |

## 6. M1 review: functional requirements → fields
Reviewed at the M1 freeze against `docs/PRD.md` §5. No gaps were found, so the schema stays at `1.0`.

| FR | Carried by |
|---|---|
| SR-1 section/title | `RequirementSet.spec_section`, `spec_title`, `spec_doc` |
| SR-2 atomic, quoted | `Requirement.text`, `source: SourceRef` (located quote, `match_score`, `bbox`) |
| SR-3 classify | `Requirement.category`, `parameter`, `op`, `target: Quantity` (`unit`, `kind`, `qualifier`), `conditions`, `mandatory`, `severity` |
| SR-4 ambiguity | `Requirement.ambiguity` |
| SR-5 overrides | `RequirementSet.overrides_applied: Override[]` (`approved_by`) |
| SR-6 not checkable | `Requirement.checkable_from_product_data` → `Verdict.not_applicable` |
| SC-1 identity, variant | `ComplianceReport.vendor_as_stated`, `submittal.manufacturer/revision`, `variant: VariantContext` |
| SC-2 coverage | `Coverage.unaccounted == 0`, `findings_total` |
| SC-3 verdicts, citations | `Finding.verdict`, `spec_ref`, `evidence_refs`, `provided[].source` |
| SC-4 code decides, kinds | `Finding.decided_by`, `rule`, `Quantity.kind`, flag `kind_mismatch` |
| SC-5 qualifiers, conditions | `Quantity.qualifier`, `Condition`, flags `typical_value`, `condition_mismatch` |
| SC-6 variants | `ProductAttribute.variant_label`, flag `variant_ambiguous` |
| SC-7 confidence | `Finding.confidence`, `confidence_factors` |
| SC-8 stamp, comments, approval | `stamp_recommendation`, `stamp_provisional`, `stamp_confidence`, `reviewer_comments`, `requires_human_approval: true` |
| SC-9 schedule | `ScheduleImpact` (+ `assumptions`), `ProjectContext` |
| SC-10 security | `ComplianceReport.security_flags`, flag `injection_nearby` |
| BC-1..3 | `BackCheckReport.items[].status`, `counts`, `stamp_recommendation` |
| EQ-1..5 | `EquivalentsReport.search_scope`, `candidates[]` (`blocking`, `unknowns[].ask_vendor`, `fit_score`, `source_docs`), `excluded`, `substitution_request_markdown` |
| VM-1..2 | `VendorMatrix.rows[].cells[]`, `scope_clauses[].source` |
| RD-1 | `ReviewDraft.transmittal_markdown`, `comments`, `stamp_label` |
| PL-4 cost, tokens, latency | `RunMeta` on every output (`models`, tokens, `cost_usd`, `duration_ms`, `warnings`) |
