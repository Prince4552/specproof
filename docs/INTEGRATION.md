# Integration seams (parallel lanes, 2026-12-08)

Lanes build in parallel against the frozen contracts plus these seams. Don't rename them without telling the integrator.

| Seam | Owner | Signature / location |
|---|---|---|
| Vocabulary + severity | shared (on main) | `specproof.vocab.load_vocab()`, `load_severity()`; `config/vocab/electrical.yaml`, `config/severity.yaml`. M4 may add entries; keep names generic. |
| Case labels | shared (on main) | `specproof.synth.labels.CaseLabels`, `load_case`, `save_case`, `iter_cases` |
| SpecReader | M4 | `specproof.spec_reader.pipeline.extract_requirements(spec_path: Path, *, gateway: LLMGateway, project_id: str = "alpha", section: str \| None = None, apply_overrides: bool = True) -> RequirementSet` (async); persists via `Store` |
| SubmittalCheck | M5 | `specproof.check.pipeline.check_submittal(reqset: RequirementSet, submittal_path: Path, *, gateway: LLMGateway, project: ProjectContext \| None = None, proposed_variant: str \| None = None, options: CheckOptions \| None = None) -> ComplianceReport` (async); `CheckOptions` in `specproof.check.options` with `tau: float \| None`, `no_quote_verification: bool`, `llm_decides_numbers: bool`, `no_abstention: bool` |
| Schedule | M5 | `specproof.schedule.impact.schedule_impact(stamp, project: ProjectContext) -> ScheduleImpact` |
| Reports | M8 | `specproof.report.html.render_html(report: ComplianceReport, store: Store \| None = None) -> str`; `specproof.report.markdown.render_markdown(report) -> str` |
| Review + BackCheck | M9b | `specproof.review.draft.draft_review(report, reviewer_name=None) -> ReviewDraft`; `specproof.backcheck.pipeline.backcheck(prior: ComplianceReport, current: ComplianceReport) -> BackCheckReport` |
| Eval | M7 | `specproof eval run --set <set> [--system ...] [--replay]`; reads `eval/datasets/<set>/cases/*/labels.json` |

## Datasets
- `eval/datasets/smoke/mini_spec.yaml` → `eval/datasets/smoke/mini_spec.pdf` + gold `eval/datasets/smoke/requirements.gold.json` (a `RequirementSet` whose quotes are located in the mini-spec PDF).
- Cases: `eval/datasets/<set>/cases/<case_id>/{case.yaml, submittal.pdf, labels.json}`.
- Dev and test gold sets: `eval/gold/<section-with-dashes>/requirements.gold.json`.

## Local model budget
`qwen3:8b` on an RTX 3050 6 GB: about 800 prompt tok/s, but only about **10 output tok/s**. Output tokens dominate, so keep model outputs short: no free-text rationales, batch requirements per call, and keep quotes short. Only the integrator records live runs; lanes use FakeLLM.
