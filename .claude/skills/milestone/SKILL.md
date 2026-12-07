---
name: milestone
description: Execute one SpecProof build milestone end to end (branch, tasks, tests, one commit and push per task, then /finish-milestone). Use when asked to run, start or continue a milestone, e.g. "/milestone M5".
argument-hint: "<milestone id, e.g. M5 or M9a>"
---

# Run milestone $ARGUMENTS

Follow `CLAUDE.md` throughout.

1. **Orient.** Read `docs/STATUS.md`, then the `## $ARGUMENTS:` section of `docs/BUILD_PLAN.md` (goal, branch, dependencies, tasks, "Done when"). If a dependency is not merged on `main` and the plan gives no stub or FakeLLM workaround, stop and say which one is missing.
2. **Branch.** `git fetch origin`, then create or switch to the branch named in the plan from `origin/main` (`git switch -c <branch> origin/main`, or `git switch <branch>` if it exists). In a `claude --worktree` session, do the same inside the worktree. M0 is the only milestone committed directly to `main`.
3. **Task loop.** For each unticked task `$ARGUMENTS-Tn`, in order:
   1. Implement the smallest complete version that satisfies the task text and the relevant section of `docs/ARCHITECTURE.md` / `docs/CONTRACTS.md`.
   2. Add or update tests. No network and no API key in tests: use `FakeLLM`, replay fixtures, or PDFs generated with reportlab. Mark exceptions `live` or `data`.
   3. Run `uv run ruff check . --fix`, `uv run ruff format .`, `uv run pytest -q -m "not live and not data"`, and `uv run mypy` if you touched typed modules. Fix failures before committing.
   4. Tick the task's checkbox in `docs/BUILD_PLAN.md`.
   5. Commit with a Conventional Commit message ending in `($ARGUMENTS-Tn)`, then `git push -u origin HEAD`.
   6. If the task needs a **HUMAN**: finish everything around it and write the exact request under "Waiting on human" in `docs/STATUS.md` (commit and push). In autopilot (`docs/AUTOPILOT.md`) don't wait: continue with the next step that doesn't depend on it. Otherwise ask the user plainly (what, where, how long) and wait.
4. **Prove it.** Run every command under "Done when" and keep the key output lines for the PR body. If a check fails, fix it first.
5. **Ship.** Run `/finish-milestone $ARGUMENTS`.

Never: start the next milestone unless asked, change frozen contracts without an ADR, commit secrets or third-party PDFs, force-push, or tune anything on `test`/`real`/`heldout` data.
