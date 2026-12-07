---
name: eval-report
description: Run the SpecProof evaluation on a split, with the baseline and ablations, then refresh eval/reports and the README results and cost blocks. Use after engine changes and before releases. Never runs the held-out split.
argument-hint: "<split: smoke | dev | test | real>"
---

# Evaluation report for split $ARGUMENTS

1. Refuse `heldout`: that run needs `--final` and a person's go-ahead (BUILD_PLAN M11-T2).
2. Estimate the API cost from the split size and the last run's cost per case. If it's over $5, print the estimate and ask before running.
3. Run `uv run specproof eval run --set $ARGUMENTS`, then the same with `--system baseline` and each ablation (`ablate:no_quote_verification`, `ablate:llm_decides_numbers`, `ablate:no_abstention`). Use `--replay` for `smoke`.
4. Check that `eval/reports/<date>/RESULTS.md`, `metrics.json` and charts were written; refresh the README blocks between `<!-- RESULTS:START -->`/`<!-- RESULTS:END -->` and `<!-- COST:START -->`/`<!-- COST:END -->`.
5. For `dev` only: regenerate `ERRORS.md` and summarize the top three error types with one fix idea each.
6. Commit `eval: <split> results <date>` and push. Report the headline numbers with n and intervals, next to the baseline.
