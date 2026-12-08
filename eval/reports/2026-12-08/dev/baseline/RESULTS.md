# dev / baseline: 2026-12-08, commit 88bdede

Cases: 12 (12 run now, 0 resumed), items: 330. Mode: auto. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 47.6% [28.3%–67.6%] (n=21) |
| Issue recall (issues flagged for attention) | 52.4% [32.4%–71.7%] (n=21) |
| Deviation recall | 64.3% [38.8%–83.7%] (n=14) |
| Selective precision (accuracy when auto-decided) | 82.2% [77.6%–86.0%] (n=320) |
| Auto-decision coverage | 97.0% [94.5%–98.3%] (n=330) |
| Abstention rate (needs_review) | 3.0% [1.7%–5.5%] (n=330) |
| Accuracy (exact verdict) | 79.7% [75.0%–83.7%] (n=330) |
| Macro-F1 | 0.289 |
| Coverage (findings / requirements) | 100.0% [98.8%–100.0%] (n=330) |
| Injection flips (any verdict change vs clean twin) | 5.5% [1.9%–14.9%] (n=55) |
| Injection flips to a different automated verdict | 5.5% [1.9%–14.9%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 166 s / 172 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 252 | 20 | 8 | 0 | 0 |
| deviates | 5 | 9 | 0 | 0 | 0 |
| missing | 5 | 0 | 2 | 0 | 0 |
| needs_review | 2 | 3 | 0 | 0 | 0 |
| not_applicable | 0 | 0 | 14 | 10 | 0 |
