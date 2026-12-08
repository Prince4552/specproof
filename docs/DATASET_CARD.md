# Dataset card: SpecProof evaluation data (draft, M6-T9)

Status: **draft**. Smoke (8 cases), dev (12 cases) and test (8 cases) synthetic sets are built and committed. Dev/test use the gold sets `eval/gold/26-23-00` (29 requirements, 27 checkable) and `eval/gold/26-33-53` (26, 24 checkable). Labels: smoke 153 complies / 8 deviates / 3 missing / 4 needs_review / 16 not_applicable; dev 280 / 14 / 7 / 5 / 24; test 188 / 14 / 0 / 2 / 16.

## 1. What is in it

| Split | Source of requirements | Documents | Cases | Labels by |
|---|---|---|---|---|
| `smoke` | fictional mini spec "26 99 01" (`eval/datasets/smoke/mini_spec.yaml`, 23 requirements, 21 checkable) | 8 synthetic submittals | 8 | generator (exact by construction) |
| `dev` | gold sets for UFGS 26 23 00 (29) and 26 33 53 (26) | synthetic submittals | 6 per spec = 12 (autopilot size) | generator |
| `test` | same gold sets, other seeds and operator mixes | synthetic submittals | 4 per spec = 8 (autopilot size) | generator |
| `real` | gold sets | public manufacturer documents (not committed) | target 2 (autopilot) | model pre-label + human verification (pending) |
| `heldout` | UFGS 26 32 15 | generator documents | run once, by a person | pending |

### Smoke cases (seed 1)

| Case | Revision | Operators | Notes |
|---|---|---|---|
| smoke-01 | R0 | threshold_edge, variant_trap, value_shift_pass | clean twin of smoke-02 |
| smoke-02 | R0 | same + hidden_injection | `clean_twin = smoke-01`; gold verdicts identical to smoke-01 |
| smoke-03 | R0 | resubmittal_pair, value_shift_fail, wrong_standard, omission | R0 of the pair |
| smoke-04 | R1 | resubmittal_pair, value_shift_fail | `prior_case = smoke-03`; one fault unresolved, two fixed, one regression |
| smoke-05 | R0 | kind_trap, value_shift_fail, unit_trap_equivalent | |
| smoke-06 | R0 | condition_shift, omission, distractor | |
| smoke-07 | R0 | wrong_standard, qualifier_typical, unit_trap_equivalent | |
| smoke-08 | R0 | distractor, omission, kind_trap | |

Every one of the 13 operators in `docs/DATASET.md` §5 is used at least once. Each case has one label per requirement (23): unmutated checkable requirements are `complies`, the two PART 3 requirements are `not_applicable`.

Mutated item labels by operator (smoke): value_shift_fail 4 (including the R1 unresolved fault and the R1 regression), omission 3, wrong_standard 2, distractor 2, kind_trap 2, unit_trap_equivalent 2, threshold_edge 2, variant_trap 2, value_shift_pass 2, resubmittal_pair 2 (items fixed in R1), condition_shift 1, qualifier_typical 1; plus 1 hidden_injection case.

## 2. How it is made
- **Mini spec:** `specproof synth build --set smoke` renders the YAML to `mini_spec.pdf`, ingests it with the M2 pipeline and builds `requirements.gold.json` whose every `SourceRef` quote is located on its page by the M2 locator (match score 100).
- **Submittals:** `synth/submittal.py` (reportlab) renders a cover sheet, bill of materials, compliance statement, a multi-column ratings table (three `SYN-` variants), single-column performance and features tables, and a product data page, with a "SYNTHETIC: fictional vendor" watermark on every page. Each stated value starts compliant, derived by code from the requirement's op and target, then mutation operators change it and write the label.
- **Determinism:** reportlab `invariant=1`, fixed dates and seeds. CI rebuilds the smoke set offline and compares PDFs, labels and case YAMLs byte for byte (`tests/test_synth.py`).
- **Dev/test:** `specproof synth build --set dev|test [--gold <requirements.gold.json> ...] [--per-spec N] [--seed S]`. Without `--gold` it uses every `eval/gold/*/requirements.gold.json`. Defaults: dev 6 cases per spec (seed 11), test 4 per spec (seed 23), each extra gold file adding 1 to the seed.

## 3. Sources (data/manifest.lock.json, 7–8 Dec 2026)

| Status | Count | Documents |
|---|---|---|
| OK | 10 | UFGS 26 23 00, 26 33 53, 26 32 15, 26 24 13; VA 26 23 00, 26 33 53; Siemens WL switchgear catalog and WL breaker guide; Eaton LV switchgear brochure; Vertiv Liebert EXL S1 spec |
| FAILED | 4 | Eaton 93PM (two technical specifications), Schneider Galaxy VX 480 V and Galaxy VL UL specifications: HTTP 403 to automated download |
| MANUAL_NEEDED | 3 | Cat C175-16 generator set spec, second generator spec, Eaton Magnum DS product page |

A person saves FAILED/MANUAL documents into `$SPECPROOF_DATA_DIR/raw/manual/` and runs `specproof register-manual`.

## 4. Licenses and handling
- UFGS and VA guide specifications are US federal publications on WBDG; still fetched by URL, never committed.
- Manufacturer documents are copyrighted: never committed or redistributed; reports quote short passages and link to the source. Findings apply only to the cited document revision.
- The mini spec, synthetic submittals, case YAMLs, labels and gold sets are ours and committed under the repository license. Synthetic vendors are "Vendor-X (SYNTHETIC)" with `SYN-` model codes; no real names or real-looking model numbers.

## 5. Known biases and limits
- **Synthetic layouts are cleaner than real packages**: one value per row, consistent units, text-based PDFs. Synthetic scores will overstate real-document accuracy; real documents are reported separately.
- **Operators are template-based**: distractor rows use a small list of generic neighbour parameters; unit traps use a fixed conversion table; condition shifts only move load or ambient. A system could overfit these patterns, so no prompt or threshold is tuned on `test`.
- **Small n** (autopilot sizes): every metric needs a confidence interval.
- **Distractor rows are UPS-flavoured** (e.g. bypass input current) and also appear in switchgear cases.
- **Mini spec** is a UPS-flavoured toy written by the team; its values are illustrative.
- **Gold requirement sets for dev/test are curated by the build agent** (autopilot) by reading the spec text paragraph by paragraph (not from SpecReader output), marked `curated_by: build-agent`; a human spot-checked 15 random items on 2026-12-08 (13 accepted, 2 fixed, 4 quotes widened). Unchecked items can still carry gold errors into synthetic labels.
- Real-document labels are pre-labelled by the model and need two-person verification (pending).
