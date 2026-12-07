# Contributing

## Setup
```bash
uv sync
ollama pull qwen3:8b        # free local model (ADR-0007); no API key needed
cp .env.example .env        # never commit .env
git config core.hooksPath .githooks
uv run pytest -q -m "not live and not data"
```

## Workflow
- One branch per milestone (`m<N>-<slug>`); Conventional Commits ending in the task id, e.g. `feat(check): add supports comparator (M5-T6)`.
- Push after every task. Open one PR per milestone with the template filled in, wait for green CI, squash-merge, tag. Details: `docs/GITHUB_WORKFLOW.md`.
- Claude Code sessions follow `CLAUDE.md` and use `/milestone`, `/finish-milestone`, `/update-status`, `/demo-check`, `/eval-report`.

## Rules that block a merge
- Facts in outputs that aren't backed by a verified quote.
- Model-decided numeric comparisons.
- Hard-coded answers, special cases for files or products, or eval labels used outside `eval/`.
- Contract changes without an ADR and a schema version bump.
- Secrets, `.env`, or third-party PDFs in git.
- Tests that need the network, Ollama or an API key without the `live`/`data` marker.
- Any paid service, hosted model API or required API key (free mode, ADR-0007).

## Adding things
- **A prompt:** `src/specproof/prompts/<name>.md` with a front-matter `version`; bump the version on every edit.
- **An equipment class:** vocab entries in `config/vocab/`, severity patterns in `config/severity.yaml`, sources in `data/sources.yaml`, a gold requirement set and synthetic cases. No new code paths keyed on the class.
- **An eval case:** a case YAML under `eval/datasets/<split>/`; build it with `specproof synth build`. Never add to `test` or `heldout` after looking at results.
- **A decision:** a new ADR in `docs/adr/` (copy the format of 0001).
