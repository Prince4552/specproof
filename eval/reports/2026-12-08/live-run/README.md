# Live run records, 2026-12-08

These are the summaries written by the **live** evaluation runs: local Qwen3 8B through Ollama on the laptop GPU, run before the dev error-analysis fix, with τ = 0.80. The rescored results one level up (`../smoke`, `../dev`) reuse the same recorded model answers. They re-run only the code-side verification, at the later commit and with the calibrated τ.

- `smoke/`: 8 of 8 cases ran live. Its latency (p50 580 s, p95 657 s per submittal) is the live figure the README quotes.
- `dev/`: 9 of 12 cases ran live (all 6 switchgear cases and UPS cases 01–03; latency p50 343 s, p95 932 s). Ollama then went down after a low-memory stop, so cases 263353-04..06 failed. `RESULTS.md` and `metrics.json` here score all 12 cases, counting the 3 failed ones as having no findings. `prefix_9_cases.json` scores only the 9 cases that ran, before the fix: false "complies" 3/18 (the figure the README cites).
- The dev summary's commit field reads `n/a`: git returned no commit when that process finished. The commit a summary names is HEAD when the run *finished*. Code is loaded when a run *starts*: smoke started at 16:06 IST on `m8-mcp-report` (commit `70ab33c`) and dev at 17:06 on `67b1df5`. Both were before the opposing-terms fix.
