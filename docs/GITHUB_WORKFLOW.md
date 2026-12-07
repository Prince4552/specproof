# GitHub workflow

The repo is the project's flight recorder: every task is a pushed commit, every milestone a reviewed PR with green CI and a tag, every decision in an ADR or STATUS entry. Judges can follow how the product was built.

## 1. Repository
- Created by `scripts/bootstrap_github.sh` in M0 as **private**. It turns public only at submission, after a person approves (M12-T5).
- Default branch `main`. Description and topics are set by the bootstrap script.
- Labels: `milestone`, `lane:A`–`lane:D`, `lane:all`, `type:feature|bug|docs|eval|chore`, `priority:P0|P1`, `human-needed`.
- GitHub milestones `M0` … `M12` (with `M9a`, `M9b`), one tracking issue each, closed by its PR.
- Branch protection is optional. Private repos on the free plan may not offer it; CI plus the review step is the gate.

## 2. Branches
| Branch | Use |
|---|---|
| `main` | Always green and demo-able. Only M0 commits go straight to it. |
| `m<N>-<slug>` | One per milestone, e.g. `m5-submittal-check`; `m10-*` may be several |
| `fix/<slug>` | Fixes found by `/demo-check` or CI on `main` |
| `worktree-lane-*` | Created by `claude --worktree`; the milestone branch is created from `origin/main` inside the worktree |

Before opening a PR: `git fetch origin && git rebase origin/main` (or merge `origin/main` if the rebase is messy), then rerun the tests.

## 3. Commits
Conventional Commits, always ending with the task id:
```
feat(check): normalize units with pint and refuse kW<->kVA (M5-T5)
test(ingest): hyphenation and ligature fixtures for the quote locator (M2-T9)
docs(status): M4 merged, gold review waiting on humans (M4)
fix(mcp): return ErrorInfo for replay misses (M8-T1)
```
Types: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `chore`, `ci`, `eval`. Use `wip:` only on a branch when a session must stop mid-task.

**Push after every task.** A pre-commit hook (`.githooks/pre-commit` → `scripts/check_secrets.py`) blocks API keys, `.env` files, private keys, files over 10 MB and third-party PDFs under `data/raw/`.

## 4. Pull requests (one per milestone)
1. Title: `M5: SubmittalCheck core`.
2. Body from `.github/pull_request_template.md`: summary, tasks, acceptance evidence (commands + key output lines), metrics delta, rules-review verdict, risks, `Closes #<tracking issue>`.
3. The **rules-reviewer** subagent reviews `git diff origin/main...HEAD` before the PR opens. Every BLOCKER must be fixed.
4. `gh pr checks --watch` until green.
5. `gh pr merge --squash --delete-branch`.
6. Tag on `main` (below), push the tag, `/update-status`.

## 5. Tags and releases
| Milestone | Tag |
|---|---|
| M1 … M8 | `v0.1.0` … `v0.8.0` |
| M9a / M9b | `v0.9.0` / `v0.9.1` |
| M10 | `v0.10.0` |
| M11 | `v1.0.0` + GitHub release (a person approves) with notes and the eval report |
| M12 | none, or `v1.0.1` if code changed |

Annotated tags: `git tag -a v0.5.0 -m "M5: SubmittalCheck core"` then `git push origin v0.5.0`.

## 6. CI (`.github/workflows/ci.yml`, written in M0, extended later)
Triggers: push to any branch, PRs to `main`. `permissions: contents: read`. A concurrency group cancels superseded runs on the same ref. No secrets needed: everything runs offline or in replay mode.

| Job | Added in | Steps |
|---|---|---|
| `lint` | M0 | checkout → setup-uv (cache on) → `uv sync --frozen` → `uv run ruff check .` → `uv run ruff format --check .` |
| `test` | M0 | `uv run pytest -q -m "not live and not data"` |
| `types` | M0 | `uv run mypy` |
| `schemas` | M1 | `uv run specproof export-schemas` → `git diff --exit-code schemas/` |
| `mcp-smoke` | M8 | `uv run python -m specproof.mcp_server.smoke --replay` |
| `eval-smoke` | M7 | `uv run specproof eval run --set smoke --replay` → upload `eval/reports/**` as an artifact |
| `docker` | M10 | build the image; run `specproof demo --replay` inside it |

Use the current major versions of `actions/checkout` and `astral-sh/setup-uv` (check their READMEs when writing the file). Python 3.12 in CI; 3.11 must also work locally.

## 7. Automation scripts
- `scripts/bootstrap_github.sh [repo-name]`: idempotent. Creates the private repo from the current folder (`gh repo create --private --source=. --remote=origin --push`), topics, labels (`gh label create --force`), milestones (`gh api repos/{owner}/{repo}/milestones`) and one tracking issue per milestone (skipped if one exists).
- `.claude/skills/`: `/milestone`, `/finish-milestone`, `/update-status`, `/demo-check`, `/eval-report` encode the loop so every session runs the same way.
- `.claude/agents/rules-reviewer.md`: the independent reviewer used by `/finish-milestone`.

## 8. Parallel lanes
Each lane runs Claude Code in its own worktree (`claude --worktree lane-b`) on its own milestone branch. Lanes touch disjoint folders (A: `ingest/`, `spec_reader/`; B: `llm/`, `check/`, `schedule/`, `backcheck/`, `review/`; C: `synth/`, `eval/`, `data/`; D: `mcp_server/`, `report/`, `equivalents/`, `vendors/`), so conflicts are rare. Shared files (`config/`, `docs/STATUS.md`, `CHANGELOG.md`, `pyproject.toml`) are edited in small commits and rebased before the PR. The integrator merges in dependency order; on a conflict, the later PR rebases.

## 9. Things only a person does on GitHub
Changing visibility, deleting repos/branches/tags, creating the v1.0.0 release, force-pushing (never) and history rewrites (never). `.claude/settings.json` puts these behind an "ask" or "deny" rule as well.
