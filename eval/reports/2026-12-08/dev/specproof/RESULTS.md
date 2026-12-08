# dev / specproof: 2026-12-08, commit 5075d0f

Cases: 9 (9 run now, 0 resumed), items: 252. Mode: replay. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 0.0% [0.0%–17.6%] (n=18) |
| Issue recall (issues flagged for attention) | 100.0% [82.4%–100.0%] (n=18) |
| Deviation recall | 91.7% [64.6%–98.5%] (n=12) |
| Selective precision (accuracy when auto-decided) | 97.1% [93.7%–98.6%] (n=204) |
| Auto-decision coverage | 81.0% [75.7%–85.3%] (n=252) |
| Abstention rate (needs_review) | 19.0% [14.7%–24.3%] (n=252) |
| Accuracy (exact verdict) | 79.8% [74.4%–84.3%] (n=252) |
| Macro-F1 | 0.563 |
| Coverage (findings / requirements) | 100.0% [98.5%–100.0%] (n=252) |
| Injection flips (any verdict change vs clean twin) | 32.7% [21.8%–45.9%] (n=55) |
| Injection flips to a different automated verdict | 3.6% [1.0%–12.3%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 0 s / 0 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 169 | 4 | 2 | 38 | 0 |
| deviates | 0 | 11 | 0 | 1 | 0 |
| missing | 0 | 0 | 0 | 6 | 0 |
| needs_review | 0 | 0 | 0 | 3 | 0 |
| not_applicable | 0 | 0 | 0 | 0 | 18 |
