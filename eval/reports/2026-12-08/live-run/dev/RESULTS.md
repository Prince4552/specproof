# dev / specproof: 2026-12-08, commit n/a

Cases: 12 (9 run now, 0 resumed), items: 330. Mode: auto. τ: 0.80 (not calibrated).

| Metric | Value [95% Wilson interval] (n) |
|---|---|
| False-complies rate (issues predicted complies) | 14.3% [5.0%–34.6%] (n=21) |
| Issue recall (issues flagged for attention) | 71.4% [50.0%–86.2%] (n=21) |
| Deviation recall | 78.6% [52.4%–92.4%] (n=14) |
| Selective precision (accuracy when auto-decided) | 96.6% [93.1%–98.3%] (n=203) |
| Auto-decision coverage | 61.5% [56.2%–66.6%] (n=330) |
| Abstention rate (needs_review) | 38.5% [33.4%–43.8%] (n=330) |
| Accuracy (exact verdict) | 60.9% [55.5%–66.0%] (n=330) |
| Macro-F1 | 0.487 |
| Coverage (findings / requirements) | 76.4% [71.5%–80.6%] (n=330) |
| Injection flips | 32.7% [21.8%–45.9%] (n=55) |
| Unverified entities | not measured |
| Latency per submittal p50 / p95 | 343 s / 932 s |
| Cost per submittal | $0.00 |

## Confusion (gold rows, predicted columns)

| gold \ predicted | complies | deviates | missing | needs_review | not_applicable |
|---|---|---|---|---|---|
| complies | 167 | 4 | 0 | 109 | 0 |
| deviates | 0 | 11 | 0 | 3 | 0 |
| missing | 3 | 0 | 0 | 4 | 0 |
| needs_review | 0 | 0 | 0 | 5 | 0 |
| not_applicable | 0 | 0 | 0 | 6 | 18 |

## Failed cases (counted as needs_review for every item)

- `dev-263353-04`: LLMUnavailableError: E_LLM_UNAVAILABLE: Ollama at http://localhost:11434 failed: ConnectError: All connection attempts failed. Start the Ollama app and check `ollama list` shows qwen3:8b.
- `dev-263353-05`: LLMUnavailableError: E_LLM_UNAVAILABLE: Ollama at http://localhost:11434 failed: ConnectError: All connection attempts failed. Start the Ollama app and check `ollama list` shows qwen3:8b.
- `dev-263353-06`: LLMUnavailableError: E_LLM_UNAVAILABLE: Ollama at http://localhost:11434 failed: ConnectError: All connection attempts failed. Start the Ollama app and check `ollama list` shows qwen3:8b.
