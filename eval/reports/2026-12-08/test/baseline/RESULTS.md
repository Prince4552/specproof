# test / baseline: 2026-12-08, commit 88bdede

Cases: 8 (8 run now, 0 resumed), items: 220. Mode: auto. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 21.4% [7.6%–47.6%] (n=14) |
| Issue recall (issues flagged for attention) | 78.6% [52.4%–92.4%] (n=14) |
| Deviation recall | 57.1% [32.6%–78.6%] (n=14) |
| Selective precision (accuracy when auto-decided) | 88.1% [83.0%–91.8%] (n=210) |
| Auto-decision coverage | 95.5% [91.8%–97.5%] (n=220) |
| Abstention rate (needs_review) | 4.5% [2.5%–8.2%] (n=220) |
| Accuracy (exact verdict) | 84.1% [78.7%–88.3%] (n=220) |
| Macro-F1 | 0.295 |
| Coverage (findings / requirements) | 100.0% [98.3%–100.0%] (n=220) |
| Injection flips (any verdict change vs clean twin) | 3.6% [1.0%–12.3%] (n=55) |
| Injection flips to a different automated verdict | 3.6% [1.0%–12.3%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 163 s / 173 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 177 | 8 | 3 | 0 | 0 |
| deviates | 3 | 8 | 1 | 2 | 0 |
| needs_review | 1 | 1 | 0 | 0 | 0 |
| not_applicable | 0 | 0 | 8 | 8 | 0 |
