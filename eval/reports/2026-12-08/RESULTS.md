# Results: 2026-12-08, commit 40d8002

τ per run: 0.5. Hardware: Windows 11; CPU Intel64 Family 6 Model 183 Stepping 1, GenuineIntel (16 threads); RAM 23.7 GB; GPU NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144 MiB. Model: local (Ollama), $0.
Every proportion: value [95% Wilson interval]; n items in the 'Cases / items' column.
Synthetic cases are generated with seeded faults (labels exact by construction).

| Set | System | Cases / items | FCR ↓ | Issue recall | Selective precision | Auto coverage | Accuracy | Coverage | Injection flips | p50 / p95 | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | specproof | 9 / 252 | 0.0% [0%–18%] | 100.0% [82%–100%] | 97.1% [94%–99%] | 81.0% [76%–85%] | 79.8% [74%–84%] | 100.0% [98%–100%] | 18/55 (2 decided) | 0 s / 1 s | $0.00 |
| smoke | specproof | 8 / 184 | 0.0% [0%–26%] | 100.0% [74%–100%] | 98.8% [96%–100%] | 92.9% [88%–96%] | 94.0% [90%–97%] | 100.0% [98%–100%] | 7/23 (0 decided) | 0 s / 0 s | $0.00 |

Per-run details: `<set>/<system>/RESULTS.md`; errors on dev: `ERRORS.md`.
