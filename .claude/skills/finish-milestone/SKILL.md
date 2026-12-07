---
name: finish-milestone
description: Finish a SpecProof milestone - status and changelog, independent rules review, pull request, CI, squash-merge, tag, sync main. Use at the end of every milestone or when asked to ship one.
argument-hint: "<milestone id, e.g. M5>"
---

# Ship milestone $ARGUMENTS

1. **Clean tree.** `git status` must be clean and every task commit pushed.
2. **Records.** Run `/update-status`. Add a line under `## [Unreleased]` in `CHANGELOG.md`. Confirm every `$ARGUMENTS` box in `docs/BUILD_PLAN.md` is ticked. Commit `docs: status and changelog ($ARGUMENTS)` and push.
3. **Independent review.** Ask the `rules-reviewer` subagent to review `git diff origin/main...HEAD` against `CLAUDE.md`. Fix every BLOCKER, commit, push, and ask again until the verdict is PASS.
4. **Pull request.** Find the tracking issue: `gh issue list --state open --search "in:title $ARGUMENTS:"`. Write the PR body to a temp file from `.github/pull_request_template.md` (summary, tasks, "Done when" evidence with commands and key output lines, metrics if any, the reviewer's verdict line, risks, `Closes #<issue>`). Then `gh pr create --base main --title "$ARGUMENTS: <milestone title>" --body-file <file>`.
5. **CI.** `gh pr checks --watch`. If a check fails, read `gh run view --log-failed`, fix, push, and watch again. If no checks are configured yet, say so and continue.
6. **Merge.** `gh pr merge --squash --delete-branch`.
7. **Tag.** `git switch main && git pull --ff-only`, then the annotated tag from the table in `docs/GITHUB_WORKFLOW.md` §5 (e.g. `git tag -a v0.5.0 -m "$ARGUMENTS: <title>"`) and `git push origin <tag>`. M0 and M12 have no tag.
8. **Report** to the user in a few lines: PR link, tag, what's next in the plan, anything waiting on a human.
