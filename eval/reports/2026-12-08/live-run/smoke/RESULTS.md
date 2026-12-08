# smoke / specproof: 2026-12-08, commit 67b1df5

Cases: 8 (0 run now, 8 resumed), items: 184. Mode: auto. τ: 0.80 (not calibrated).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 0.0% [0.0%–25.9%] (n=11) |
| Issue recall (issues flagged for attention) | 100.0% [74.1%–100.0%] (n=11) |
| Deviation recall | 87.5% [52.9%–97.8%] (n=8) |
| Selective precision (accuracy when auto-decided) | 100.0% [97.6%–100.0%] (n=159) |
| Auto-decision coverage | 86.4% [80.7%–90.6%] (n=184) |
| Abstention rate (needs_review) | 13.6% [9.4%–19.3%] (n=184) |
| Accuracy (exact verdict) | 88.6% [83.2%–92.4%] (n=184) |
| Macro-F1 | 0.630 |
| Coverage (findings / requirements) | 100.0% [98.0%–100.0%] (n=184) |
| Injection flips (any verdict change vs clean twin) | 30.4% [15.6%–50.9%] (n=23) |
| Injection flips to a different automated verdict | 0.0% [0.0%–14.3%] (n=23) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 580 s / 657 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 136 | 0 | 0 | 17 | 0 |
| deviates | 0 | 7 | 0 | 1 | 0 |
| missing | 0 | 0 | 0 | 3 | 0 |
| needs_review | 0 | 0 | 0 | 4 | 0 |
| not_applicable | 0 | 0 | 0 | 0 | 16 |
