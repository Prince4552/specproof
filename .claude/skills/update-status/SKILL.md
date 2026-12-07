---
name: update-status
description: Update docs/STATUS.md, the project's flight recorder, so any new session can resume from files alone. Use after each milestone, before a session ends, after a human decision, and about every two hours.
---

# Update docs/STATUS.md

Rewrite these sections at the top of `docs/STATUS.md`:
- **Now:** IST timestamp, current branch, milestone, what's in progress.
- **Done:** append the milestone with its PR link, tag and key numbers.
- **Next:** the next three concrete steps.
- **Waiting on human:** exact asks (what, where, how long), or "nothing".
- **Risks / blockers:** short.
- **Latest metrics:** from the newest `eval/reports/*/metrics.json`, if any.

Keep it under 120 lines; move older "Done" entries into "Log" at the bottom as one-liners. Commit `docs(status): <one line>` and push.
