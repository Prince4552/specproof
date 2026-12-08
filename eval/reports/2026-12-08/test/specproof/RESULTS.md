# test / specproof: 2026-12-08, commit 88bdede

Cases: 8 (8 run now, 0 resumed), items: 220. Mode: auto. τ: 0.50 (calibrated on dev).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 14.3% [4.0%–39.9%] (n=14) |
| Issue recall (issues flagged for attention) | 85.7% [60.1%–96.0%] (n=14) |
| Deviation recall | 57.1% [32.6%–78.6%] (n=14) |
| Selective precision (accuracy when auto-decided) | 96.2% [92.3%–98.1%] (n=182) |
| Auto-decision coverage | 82.7% [77.2%–87.1%] (n=220) |
| Abstention rate (needs_review) | 17.3% [12.9%–22.8%] (n=220) |
| Accuracy (exact verdict) | 80.5% [74.7%–85.2%] (n=220) |
| Macro-F1 | 0.520 |
| Coverage (findings / requirements) | 100.0% [98.3%–100.0%] (n=220) |
| Injection flips (any verdict change vs clean twin) | 27.3% [17.3%–40.2%] (n=55) |
| Injection flips to a different automated verdict | 3.6% [1.0%–12.3%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 639 s / 938 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 151 | 4 | 1 | 32 | 0 |
| deviates | 2 | 8 | 0 | 4 | 0 |
| needs_review | 0 | 0 | 0 | 2 | 0 |
| not_applicable | 0 | 0 | 0 | 0 | 16 |
