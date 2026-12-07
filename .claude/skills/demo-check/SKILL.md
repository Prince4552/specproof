---
name: demo-check
description: Verify the keyless judge demo still works (replay mode, no API key). Use after every merge to main, before releases, and whenever the user asks whether the demo works.
---

# Check the keyless demo

1. On the branch to verify (usually `main` after `git pull --ff-only`), run:
   `SPECPROOF_LLM_MODE=replay ANTHROPIC_API_KEY= uv run specproof demo --replay`
   Before M8 exists, run `uv run pytest -q -m "not live and not data"` instead and say the demo isn't built yet.
2. Pass means: no errors, a stamp printed, coverage 100%, an HTML report path printed, and duration under 2 minutes.
3. On failure: find the cause (missing replay fixture, prompt version bump, contract change, path), fix it on `fix/demo-<slug>`, rerun, then PR → CI → squash-merge (no tag).
4. Report duration, outputs and warnings in two or three lines.
