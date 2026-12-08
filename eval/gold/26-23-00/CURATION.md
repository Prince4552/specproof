# Gold set curation: UFGS 26 23 00

- curated_by: build-agent (Claude Code), 2026-12-08, by reading the spec text paragraph by paragraph (not from SpecReader output, so SpecReader precision/recall against it is meaningful).
- human_spot_check: pending (15 random items; see docs/STATUS.md "Waiting on human").
- Every quote was located verbatim on its spec page by the M2 locator (`scripts/build_gold.py` fails otherwise); all matches are exact (score 100).
- Targets fill bracketed options with Project Alpha's choices (`projects/alpha/spec_overrides.yaml`, status draft-autopilot).
- Scope: the requirements a submittal's product data can settle (ratings, listings, construction, performance), plus factory tests as not_applicable. Smaller than the plan's 30-50 because of the deadline; n is reported with every number.
- Rebuild: `uv run python scripts/build_gold.py eval/gold/26-23-00/gold.yaml data/raw/UFGS-26-23-00.pdf`
