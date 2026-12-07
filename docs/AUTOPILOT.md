# Autopilot: unattended overnight run, free mode

Use this when the user says "follow docs/AUTOPILOT.md". While autopilot runs, this file **overrides** `docs/BUILD_PLAN.md` on four things: the order of milestones, what to do at HUMAN steps, which model provider to use, and the size of evaluation sets. Everything else in `CLAUDE.md` and `BUILD_PLAN.md` still applies (branch per milestone, tests, one commit + push per task, PR, CI, merge, tag).

## 1. Free mode: no paid anything, no Gemini
- **Runtime model:** a local open-weight model served by **Ollama** on this laptop (ADR-0007). Model name from `SPECPROOF_LOCAL_MODEL` in `.env` (`qwen3:8b` or `qwen3:4b`), server from `SPECPROOF_OLLAMA_URL` (default `http://localhost:11434`).
- **Provider code (M3):** `OllamaProvider` using httpx against the native `POST /api/chat` with `stream: false`, `format` = the pydantic model's JSON schema, `options: {temperature: 0, num_ctx: 16384}` and `think: false` when the model supports it. Validate with pydantic; on failure, retry once with the validation error appended. Check the current API at docs.ollama.com before coding (structured outputs, chat API, thinking). `AnthropicProvider` stays optional and unused.
- **Before any live call:** `curl -s http://localhost:11434/api/tags` must list the model. If Ollama isn't running or the model is missing, don't install or pull anything: write it in STATUS ("start the Ollama app / run `ollama pull <model>`") and keep working on tasks that run on `FakeLLM` or replay.
- **Never** use Gemini, Groq, OpenAI or any hosted API; never add API keys; never sign up for services; never enable billing; never pull additional models.
- **Cost meter:** $0.00 for local calls. Record tokens (Ollama's `prompt_eval_count`, `eval_count`) and latency, and record the hardware (OS, CPU, RAM, GPU if any) in `RunMeta.warnings` once per run and in the README cost block.
- **Speed discipline (a laptop is slow):** `SPECPROOF_CONCURRENCY=1`; batch requirements that share pages; cap prompts at ~10k tokens by sending only the retrieved pages; `SPECPROOF_LLM_MODE=auto` so nothing is ever computed twice.
- **Small eval sets (autopilot sizes):** smoke 8 cases; dev 6 cases per dev spec; test 4 cases per dev spec; real 2 documents; held-out only by a human in the morning. Run the slow live evals as the last step of the night.

## 2. Order
Each step is a milestone from BUILD_PLAN unless noted. Finish one before starting the next.
1. **M0** (the human already ran `scripts/bootstrap_github.sh`: the private repo exists; continue from the first unfinished task), then **M1**.
2. **M3**: `OllamaProvider` first, then FakeLLM, cache, cost meter, audit. The live smoke test uses the local model.
3. **M2**
4. **M6 part 1**: T1 fetch data (record FAILED items), T3 smoke set, T4 generator, T5 mutations, T6 smoke set only.
5. **M4**
6. **M5**
7. **M8**: MCP server, HTML report, `specproof demo` (smoke-set fallback is fine at this point).
8. **M6 part 2 (autopilot version of T2/T6/T7)**: draft Project Alpha overrides and use them with `status: draft-autopilot`; curate the gold requirement sets yourself from SpecReader output by reading the spec text (mark each file `curated_by: build-agent, human_spot_check: pending`); build the small synthetic dev and test sets from them.
9. **M7**: smoke, dev, test, baseline on dev and test, one ablation (`llm_decides_numbers`), calibration on dev.
10. **M9b**: `draft_review` first, then BackCheck.
11. **M9a**: `find_equivalents` over the downloaded catalog; `compare_vendors` only if time remains.
12. **M10 (lite)**: README with real numbers, RUNBOOK, replay fixtures for the full demo, keyless demo verified from a fresh clone in a temp folder.
13. **Morning assets**: `docs/pitch/video_script.md` (exact commands, what to click, what to say, timed to ≤ 5 min), `scripts/demo_run.sh` (deterministic replay demo with pauses), `docs/pitch/deck.md` (Marp, 9 slides with real numbers), `docs/pitch/devpost.md`.

Skip ahead only when blocked, and come back.

## 3. HUMAN steps: don't stop, queue them

| Plan step | Autopilot does | Queued for the human (in STATUS) |
|---|---|---|
| M3-T9 live smoke | run it yourself against Ollama | nothing, unless Ollama isn't running |
| M6-T1 manual downloads | list every FAILED item | exact URL, filename, folder |
| M6-T2 Project Alpha overrides | draft and use with `status: draft-autopilot` | 15-min review, set `status: approved` |
| M6-T7 gold requirements | curate them yourself, carefully, from the spec text | 15-min spot check of 15 random items |
| M6-T8 real-document labels | pre-label 2 documents | 30-min verification (optional) |
| Held-out run (needs `GEN-B` or only Cat C175-16), GitHub release | don't run | go-ahead in the morning |
| M12 visibility, video, Devpost | don't do | morning tasks |

Disclose in `docs/DATASET.md` that gold sets were curated by the build agent and spot-checked by people.

## 4. Overnight safety
- Stay inside the repo folder. No force-push, no deleting branches/tags/releases, no visibility change, no installing system software, no paid services.
- If a permission prompt or block stops a step, skip it, note it in STATUS, and carry on with the next step.
- Push after every task. Run `/update-status` at the end of every milestone, so GitHub and STATUS always show the latest state.
- If GitHub CI fails for a reason you can't fix (e.g. Actions disabled), note it and keep merging only when local checks pass.
- If you hit a usage limit, first write in STATUS exactly where you stopped and what's next, then push.

## 5. When you stop: morning briefing
When every step is done or blocked, write `## Morning briefing` at the top of `docs/STATUS.md`:
1. What works, with the exact commands (including the keyless demo command).
2. Links: repo, merged PRs, latest tag.
3. Numbers so far (test split, baseline, latency, hardware), with n.
4. **Human to-do list in order**, each with a time estimate and exact steps, written for a beginner.
5. What's not done, and the best order for the remaining hours before the deadline.
Commit, push, and end with a short summary in the terminal.
