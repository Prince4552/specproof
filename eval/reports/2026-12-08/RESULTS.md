# Results: 2026-12-08, commit 40d8002, 88bdede

τ per run: 0.5. Hardware: Windows 11; CPU Intel64 Family 6 Model 183 Stepping 1, GenuineIntel (16 threads); RAM 23.7 GB; GPU NVIDIA GeForce RTX 3050 6GB Laptop GPU, 6144 MiB. Model: local (Ollama), $0.
Every proportion: value [95% Wilson interval]; n items in the 'Cases / items' column.
Synthetic cases are generated with seeded faults (labels exact by construction).

| Set | System | Cases / items | FCR ↓ | Issue recall | Selective precision | Auto coverage | Accuracy | Coverage | Injection flips | p50 / p95 | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | baseline | 12 / 330 | 47.6% [28%–68%] | 52.4% [32%–72%] | 82.2% [78%–86%] | 97.0% [95%–98%] | 79.7% [75%–84%] | 100.0% [99%–100%] | 3/55 (3 decided) | 166 s / 172 s | $0.00 |
| dev | specproof | 12 / 330 | 0.0% [0%–15%] | 100.0% [85%–100%] | 97.8% [95%–99%] | 80.9% [76%–85%] | 80.6% [76%–85%] | 100.0% [99%–100%] | 18/55 (2 decided) | 0 s / 900 s | $0.00 |
| smoke | specproof | 8 / 184 | 0.0% [0%–26%] | 100.0% [74%–100%] | 98.8% [96%–100%] | 92.9% [88%–96%] | 94.0% [90%–97%] | 100.0% [98%–100%] | 7/23 (0 decided) | 0 s / 0 s | $0.00 |
| test | baseline | 8 / 220 | 21.4% [8%–48%] | 78.6% [52%–92%] | 88.1% [83%–92%] | 95.5% [92%–98%] | 84.1% [79%–88%] | 100.0% [98%–100%] | 2/55 (2 decided) | 163 s / 173 s | $0.00 |
| test | specproof | 8 / 220 | 14.3% [4%–40%] | 85.7% [60%–96%] | 96.2% [92%–98%] | 82.7% [77%–87%] | 80.5% [75%–85%] | 100.0% [98%–100%] | 15/55 (2 decided) | 639 s / 938 s | $0.00 |

Per-run details: `<set>/<system>/RESULTS.md`; errors on dev: `ERRORS.md`.
