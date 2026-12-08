# smoke / specproof: 2026-12-08, commit 5075d0f

Cases: 8 (8 run now, 0 resumed), items: 184. Mode: replay. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 0.0% [0.0%–25.9%] (n=11) |
| Issue recall (issues flagged for attention) | 100.0% [74.1%–100.0%] (n=11) |
| Deviation recall | 87.5% [52.9%–97.8%] (n=8) |
| Selective precision (accuracy when auto-decided) | 98.8% [95.8%–99.7%] (n=171) |
| Auto-decision coverage | 92.9% [88.3%–95.8%] (n=184) |
| Abstention rate (needs_review) | 7.1% [4.2%–11.7%] (n=184) |
| Accuracy (exact verdict) | 94.0% [89.6%–96.6%] (n=184) |
| Macro-F1 | 0.789 |
| Coverage (findings / requirements) | 100.0% [98.0%–100.0%] (n=184) |
| Injection flips (any verdict change vs clean twin) | 30.4% [15.6%–50.9%] (n=23) |
| Injection flips to a different automated verdict | 0.0% [0.0%–14.3%] (n=23) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 0 s / 0 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 144 | 0 | 2 | 7 | 0 |
| deviates | 0 | 7 | 0 | 1 | 0 |
| missing | 0 | 0 | 2 | 1 | 0 |
| needs_review | 0 | 0 | 0 | 4 | 0 |
| not_applicable | 0 | 0 | 0 | 0 | 16 |
