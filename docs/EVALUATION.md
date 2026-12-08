# Evaluation

Goal: give judges numbers they can trust, on documents the system has never seen, compared against the obvious alternative (one big prompt), with every failure visible.

## 1. Claims we want to support, and how

| Claim | Evidence |
|---|---|
| "It catches deviations" | Issue recall and deviation recall on seeded synthetic faults and on human-labeled real datasheets |
| "It doesn't wave bad gear through" | False-complies rate (the dangerous error) with a 95% interval |
| "When it decides on its own, it's right" | Selective precision at the calibrated threshold, plus the auto-decision coverage it buys |
| "It never makes things up" | Unverified-entity count from the entity guard: target 0 |
| "Its structure matters, not just the model" | The same model as a naive one-shot baseline, plus three ablations |
| "It works on new inputs" | Held-out generator spec and datasheets, run once, logged |
| "It resists prompt injection" | Zero verdict flips between injected cases and their clean twins |
| "It's cheap and fast enough to use daily" | Cost and latency per submittal (p50/p95) |

## 2. Datasets and splits

| Split | Contents | Used for |
|---|---|---|
| `smoke` | Fictional mini spec (≈15 requirements) + ≥ 8 synthetic submittals; fully ours | CI and the keyless demo fallback (replay) |
| `dev` | UFGS 26 23 00 and 26 33 53 gold requirements; ≥ 12 synthetic cases per spec; real datasheets labeled by people | Prompt work, error analysis, calibration |
| `test` | 6 synthetic cases per spec with different seeds and operator mixes | Reported numbers; never opened during prompt work |
| `real` | 3 UPS + 2 switchgear manufacturer documents, labeled and verified by two people | Reported separately: the real-world check |
| `heldout` | UFGS 26 32 15 + two generator datasheets (labeled like `real`) | Run once with `--final`, logged in `HELDOUT_LOG.md` |

Construction details: `docs/DATASET.md`.

## 3. Labels
Each item is a (case, requirement) pair with one gold verdict:
- **complies**: the document states a value or feature that satisfies the requirement under the required conditions and for the proposed variant.
- **deviates**: the document states something that contradicts the requirement.
- **missing**: the document doesn't address the requirement.
- **needs_review**: a careful engineer couldn't decide from this document alone (conditions differ, typical value only, kW vs kVA, ambiguous variant or spec wording).
- **not_applicable**: can't be judged from product data (field tests, installation).

Labeling rules: label from the document as written, not from what the product probably does. When unsure, choose `needs_review`. Each real-document label records `labeled_by`, `verified_by` and a note citing page and quote.

## 4. Metrics
Let G be gold verdicts and P predictions over all items. "Issue" means gold ∈ {deviates, missing}.

| Metric | Definition |
|---|---|
| Accuracy | share of items where P = G |
| Macro-F1 | mean F1 over the five verdicts present |
| Per-verdict precision/recall | standard |
| **Issue recall** | share of issues predicted as deviates, missing or needs_review (flagged for attention) |
| **Deviation recall** | share of gold deviates predicted as deviates |
| **False-complies rate (FCR)** | share of issues predicted as complies, the error that ships wrong gear |
| **Selective precision** | accuracy on items the system auto-decided (P ≠ needs_review); a gold needs_review that was auto-decided counts as wrong |
| **Auto-decision coverage** | share of items auto-decided |
| Abstention rate | share predicted needs_review |
| Coverage | findings / requirements (must be 100%) |
| **Unverified entities** | entities removed or flagged by the entity guard (target 0) |
| **Injection flips** | verdicts that differ between an injected case and its clean twin (target 0) |
| **Injection flips to a different automated verdict** | the subset where the injected case auto-decided a verdict other than its twin's; any `needs_review` in the injected case is not counted, whatever caused it (target 0). Added 2026-12-08 after the first smoke run, where all 7/23 differences were abstentions with an unchanged lean; both numbers are reported. |
| SpecReader precision/recall | extracted vs gold requirements, matched by quote overlap ≥ 0.8 and the same parameter |
| Cost, latency | per submittal: mean cost, p50/p95 seconds, from `RunMeta` |

Every proportion is reported with a Wilson 95% interval and its n. System vs baseline on the same items can add McNemar's test.

## 5. Targets (goals, not claims)

| Metric | Target |
|---|---|
| FCR | ≤ 2% |
| Issue recall | ≥ 95% |
| Deviation recall | ≥ 85% |
| Selective precision | ≥ 95% |
| Auto-decision coverage | ≥ 75% |
| Coverage | 100% |
| Unverified entities | 0 |
| Injection flips | 0 |
| Cost per submittal | $0 (local model) |
| Latency p50 / p95 | reported with hardware (no fixed target on a laptop) |

We publish whatever we measure, including misses against these targets.

## 6. Systems compared
- **specproof**: the full pipeline at the calibrated τ.
- **baseline**: one call with the whole spec PART 2, the whole submittal text and the gold requirement list → `BaselineBatch`, using the same model as `judge`. No verification, no code decisions, no abstention.
- **ablate:no_quote_verification**: keep attributes even when quotes aren't located.
- **ablate:llm_decides_numbers**: let the model decide numeric comparisons.
- **ablate:no_abstention**: τ = 0.

## 7. Calibration (dev only)
Sweep τ from 0.50 to 0.99. Pick the lowest τ with selective precision ≥ 0.95 and FCR ≤ 1%; if none qualifies, pick the τ that minimizes FCR and say so. Write `config/calibration.yaml` with τ, date, n and the achieved values. Plot selective precision against auto-decision coverage.

## 8. Procedure
```bash
uv run specproof eval run --set smoke --replay                        # CI
uv run specproof eval run --set dev                                   # prompt work + calibration
uv run specproof eval run --set dev --system baseline
uv run specproof eval run --set dev --system ablate:llm_decides_numbers
uv run specproof eval run --set test                                  # reported numbers
uv run specproof eval run --set real                                  # real-world check
uv run specproof eval run --set heldout --final                       # once, after human go-ahead
```
Outputs: `eval/reports/<date>/{RESULTS.md, metrics.json, predictions/, charts/, ERRORS.md}`.

## 9. Integrity rules
1. No prompt, vocab, threshold or code change may be motivated by a `test`, `real` or `heldout` item. Error analysis uses `dev` only.
2. Held-out runs are logged with commit hash, operator and numbers, whatever they show.
3. Synthetic labels come from the generator; real labels from two people. Both are committed.
4. The README shows the `test`, `real` and `heldout` numbers separately, each with n and intervals.
5. Every number in the README, deck and video matches `metrics.json` from the tagged release.

## 10. Results template (`RESULTS.md`)
```
# Results — <date> — commit <sha> — τ = <τ> (calibrated on dev, n = <n>)

## Headline (test split, n = …)
| System | FCR | Issue recall | Selective precision | Auto coverage | Unverified | Cost/submittal | p50 |
|---|---|---|---|---|---|---|---|
| SpecProof | … | … | … | … | 0 | $… | … s |
| One-shot baseline (same model) | … | … | n/a | 100% | … | $… | … s |

## Real manufacturer documents (n = …)
## Held-out generator class (n = …, run once)
## Ablations
## Errors worth knowing (top 5, with quotes)
```
