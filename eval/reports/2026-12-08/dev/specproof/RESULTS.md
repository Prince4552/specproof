# dev / specproof: 2026-12-08, commit 88bdede

Cases: 12 (3 run now, 9 resumed), items: 330. Mode: auto+replay. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 0.0% [0.0%–15.5%] (n=21) |
| Issue recall (issues flagged for attention) | 100.0% [84.5%–100.0%] (n=21) |
| Deviation recall | 85.7% [60.1%–96.0%] (n=14) |
| Selective precision (accuracy when auto-decided) | 97.8% [95.2%–99.0%] (n=267) |
| Auto-decision coverage | 80.9% [76.3%–84.8%] (n=330) |
| Abstention rate (needs_review) | 19.1% [15.2%–23.7%] (n=330) |
| Accuracy (exact verdict) | 80.6% [76.0%–84.5%] (n=330) |
| Macro-F1 | 0.568 |
| Coverage (findings / requirements) | 100.0% [98.8%–100.0%] (n=330) |
| Injection flips (any verdict change vs clean twin) | 32.7% [21.8%–45.9%] (n=55) |
| Injection flips to a different automated verdict | 3.6% [1.0%–12.3%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 0 s / 900 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 225 | 4 | 2 | 49 | 0 |
| deviates | 0 | 12 | 0 | 2 | 0 |
| missing | 0 | 0 | 0 | 7 | 0 |
| needs_review | 0 | 0 | 0 | 5 | 0 |
| not_applicable | 0 | 0 | 0 | 0 | 24 |
