# Product requirements: SpecProof v1.0

Status: approved for build · Release: v1.0.0 (hackathon submission, 8 Dec 2026) · Next: v1.1 (finale, 17 Dec 2026)

## 1. Summary
SpecProof is a suite of specialist agents that Kaya's Amber calls to answer, with proof: **"Does this equipment submittal meet our spec, and if not, or if it would arrive too late, what else does?"** v1 covers long-lead data-center electrical equipment: 480 V low-voltage switchgear and static UPS, with diesel generator sets as an unseen test class.

## 2. Problem
- Reviewing a submittal for engineered equipment means comparing a long spec section with vendor product data line by line. It's slow and inconsistent, and often lands on the least experienced person on the team.
- A missed deviation surfaces late (factory test, delivery or installation), which means re-fabrication on items with 40–80-week lead times.
- Every revise-and-resubmit cycle delays release for fabrication, and the lead-time clock only starts at release.
- When a product fails the spec or can't arrive in time, finding a true equivalent takes days of datasheet reading.
- Generic AI reviewers summarize; they don't prove. Teams can't act on an answer they can't check.

## 3. Users and jobs

| User | Job to be done | What SpecProof gives them |
|---|---|---|
| GC procurement manager | Release long-lead packages on time | Stamp recommendation, schedule impact, at-risk flag, equivalents when late |
| GC project engineer | Pre-review vendor submittals before they go to the engineer of record | Cited compliance matrix, draft comments, back-check of resubmittals |
| Owner equipment (OFCI) manager | Buy the same standard gear from several vendors across sites | Technical vendor comparison against the owner's standard spec |
| Engineer of record (secondary) | Review fewer, cleaner submittals | Evidence highlights and a clear deviations list |
| **Amber** (API consumer) | Coordinate procurement end to end | Typed JSON, confidence, hand-off flags, cost and latency, stable ids |

### User stories
- As a **project engineer**, I drop in a vendor's switchgear submittal and get every spec requirement marked complies / deviates / missing / needs review, each with the spec paragraph and the submittal page side by side, so I can send a correct review in minutes.
- As a **procurement manager**, I see that the C stamp pushes approval past our order-by date and delivery 20 days past need-on-site, so I escalate or ask for equivalents today.
- As a **procurement manager**, I ask for equivalents and get ranked, spec-checked alternatives from manufacturers' own documents, with the questions to send each vendor.
- As a **project engineer**, I run the resubmittal and see which comments were resolved and whether anything regressed.
- As an **OFCI manager**, I compare three vendors' proposals against our standard and see the technical gaps and hidden exclusions before commercial leveling.
- As **Amber**, I call one tool, receive structured output with confidence and `needs_review` flags, and know exactly when to bring in a person.

## 4. Scope
**In (v1.0):** CSI/UFGS-style spec sections (PDF or DOCX); vendor submittals and product data (text PDFs; scanned pages best-effort via vision); equipment classes LV switchgear and static UPS (generators held out); agents SpecReader, SubmittalCheck, BackCheck, OrEqual (local catalog), VendorMatrix, ReviewDraft; interfaces MCP (stdio + streamable HTTP), CLI, HTML/Markdown/JSON reports; keyless replay demo.

**Out (v1.0), on the roadmap:** drawings and one-line diagrams; commercial bid leveling (Kaya already ships it); lead-time prediction (we use dates Amber provides); web-wide product search; write-back to Procore or Autodesk Construction Cloud; user accounts and multi-tenancy.

## 5. Functional requirements

### SpecReader
- **FR-SR-1** Accept a spec section as PDF or DOCX; detect section number and title.
- **FR-SR-2** Extract atomic requirements from PART 2 and from product-data-related PART 1 paragraphs, each with a verbatim quote that code locates on the page.
- **FR-SR-3** Classify category, parameter, op, target quantity (unit, kind, qualifier), conditions, mandatory/advisory, severity.
- **FR-SR-4** Flag ambiguity: unresolved brackets, "as indicated/shown/scheduled", references to drawings or other sections, conflicting requirements.
- **FR-SR-5** Apply approved project overrides for bracketed options, with provenance.
- **FR-SR-6** Mark requirements that can't be judged from product data (`checkable_from_product_data = false`).

### SubmittalCheck
- **FR-SC-1** Accept submittal PDFs; identify vendor, manufacturer, revision and proposed variant from quoted text.
- **FR-SC-2** Produce exactly one finding per requirement (coverage 100%).
- **FR-SC-3** Verdicts complies / deviates / missing / needs_review / not_applicable, each with spec and submittal citations (page, quote, box).
- **FR-SC-4** Decide numeric, range, enum and listing comparisons in code with unit normalization; never convert across quantity kinds (kW ↔ kVA).
- **FR-SC-5** Respect qualifiers (typical, nominal, up to) and conditions (load, ambient, altitude, power factor).
- **FR-SC-6** Resolve the variant in multi-rating documents; never mix columns.
- **FR-SC-7** Give each finding a confidence with its factors; hand off below the calibrated threshold.
- **FR-SC-8** Recommend a stamp (A–D) and draft reviewer comments; always require human approval.
- **FR-SC-9** Compute schedule impact from provided dates, stating every assumption.
- **FR-SC-10** Flag hidden or instruction-like text; injected text must not change verdicts.

### BackCheck
- **FR-BC-1** Compare a resubmittal against the prior report by requirement.
- **FR-BC-2** Classify each item resolved / unresolved / regressed / now needs review / still OK / new.
- **FR-BC-3** Recommend an updated stamp.

### OrEqual
- **FR-EQ-1** Search only the registered catalog of manufacturer documents (v1).
- **FR-EQ-2** Check every candidate against the full requirement set and rank by blocking deviations, unknown critical items and weighted fit.
- **FR-EQ-3** Every manufacturer, family, variant and value in the output must come from a verified quote.
- **FR-EQ-4** State the search scope; never imply a market-wide search.
- **FR-EQ-5** List the questions to ask each vendor and draft a substitution request.

### VendorMatrix
- **FR-VM-1** Check 2–8 vendor documents against one requirement set and pivot into a matrix.
- **FR-VM-2** Extract exclusions, clarifications and assumptions with verified quotes, linked to requirements.

### ReviewDraft
- **FR-RD-1** Produce a transmittal draft: action code, summary, numbered comments with paragraph and page references, needs-review list, disclaimers.

### Platform
- **FR-PL-1** MCP server with typed outputs (stdio and streamable HTTP).
- **FR-PL-2** CLI for every capability.
- **FR-PL-3** Record/replay so the demo and CI run without an API key.
- **FR-PL-4** Cost, tokens, models and latency on every output.
- **FR-PL-5** Audit log per run.
- **FR-PL-6** HTML, Markdown and JSON reports.
- **FR-PL-7** Provider abstraction: cloud API or a local OpenAI-compatible server.

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Accuracy | Targets in `docs/EVALUATION.md` §5, reported with confidence intervals and a baseline |
| Trust | 0 unverified entities in outputs; 100% coverage; every finding cites the spec, plus evidence or the reason there is none |
| Latency | p50 ≤ 90 s, p95 ≤ 180 s per submittal with ≤ 60 requirements (live, concurrency 6) |
| Cost | $0: runs on a local open-weight model (no API fees); latency and hardware reported per run |
| Determinism | Replay reproduces reports byte-for-byte apart from run ids and timestamps |
| Security | Untrusted-document handling; secrets never logged; injection flags; localhost HTTP with token |
| Privacy | Data leaves only to the configured LLM endpoint; private mode keeps it on-premises |
| Portability | macOS, Linux, Windows (Git Bash); Python 3.11+ |
| Operability | One-command setup; keyless demo; structured logs; per-run audit |
| Documentation | README, API reference, architecture, runbook, model card, dataset card, ADRs |

## 7. Success metrics
1. **Evaluation** (EVALUATION.md §5): false-complies rate, issue recall, selective precision, auto-decision coverage, unverified entities, injection flips, cost and latency, each against the naive baseline.
2. **Judge experience:** from clone to keyless demo in under 5 minutes.
3. **Integration:** Claude, standing in for Amber, completes the Project Alpha job using only the MCP tools.
4. **Process:** every milestone visible on GitHub as a PR with green CI and a tag.

## 8. Release plan
v0.1 contracts → v0.5 check core → v0.9 full suite → **v1.0.0 submission (8 Dec)** → v1.1 finale (17 Dec): BidScope, measured private mode, a larger evaluation.

## 9. Assumptions and constraints
Public data only; a fictional project; synthetic vendors clearly marked. English-language US specs with mixed SI/US units. API budget $0: a local model via Ollama, no hosted APIs. Thirty hours of build time.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Table extraction errors in PDFs | Vision on table pages; quote verification; abstain rather than guess |
| Model variability | Record/replay; votes; code decides |
| Over-claiming accuracy | Held-out protocol; intervals; published errors |
| Statements about real products in a public repo | Findings scoped to the cited document revision; disclaimers; no web search in v1 |
| Running out of time | Parallel lanes; cut list; keyless demo kept green throughout |

## 11. Glossary
- **Submittal:** documents a vendor submits for approval before fabrication (product data, shop drawings).
- **Spec section:** CSI MasterFormat division and section, e.g. 26 23 00 Low-Voltage Switchgear.
- **UFGS:** Unified Facilities Guide Specifications, US federal guide specs published on WBDG.
- **Basis of design:** the product the spec was written around. **Or-equal / substitution:** a different product proposed as equivalent.
- **Review stamp:** action code on a reviewed submittal (A–D).
- **Engineer of record (EOR):** the design engineer responsible for the spec.
- **OFCI:** owner-furnished, contractor-installed equipment.
- **P&D log:** procurement and delivery log.
- **Release for fabrication:** the point when the vendor may start building; lead time counts from here.
- **SCCR / withstand rating:** short-circuit current the equipment is rated to withstand.
- **UL 1558:** standard for metal-enclosed low-voltage power circuit breaker switchgear. **UL 1778:** standard for UPS equipment. **IEC 62040-3:** UPS performance standard.
