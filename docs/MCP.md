# SpecProof over MCP

SpecProof is an MCP server. Amber (or Claude Code, Claude Desktop, or any MCP client) calls
its tools and gets typed, structured results: every tool publishes an `outputSchema` and
returns `structuredContent` plus the same JSON as text. Errors come back as tool errors
(`isError: true`) whose text is an `ErrorInfo` JSON: `{"code": "E_...", "message": "...",
"retryable": false}`.

Everything runs on the laptop: the model is a local open-weight model served by Ollama, so a
call costs $0 and no document leaves the machine. Every result is a recommendation, never a
final approval; a person reviews and applies the stamp.

## README section (for the integrator)

### Use SpecProof from Claude Code or Claude Desktop

Claude Code (project scope; this repo already ships `.mcp.json`, so opening the repo is enough):

```bash
claude mcp add --transport stdio --scope project specproof -- uv --directory <absolute path> run specproof serve-mcp
```

Claude Desktop: copy `examples/mcp_configs/claude_desktop.json` into the Desktop config and
replace `/ABSOLUTE/PATH/TO/specproof` with the repo path.

Check it works without a model:

```bash
uv run specproof mcp-smoke          # spawns the server over stdio, lists tools, calls a few
uv run specproof demo --replay      # keyless Project Alpha demo, writes var/demo/report.html
```

HTTP instead of stdio (bound to 127.0.0.1 only):

```bash
SPECPROOF_MCP_TOKEN=change-me uv run specproof serve-mcp --http --port 8765
# endpoint: http://127.0.0.1:8765/mcp   header: Authorization: Bearer change-me
```

Without `SPECPROOF_MCP_TOKEN` the HTTP server runs unauthenticated (it still only listens on
127.0.0.1) and logs a warning.

## Tools

Inputs are the models in `src/specproof/contracts/mcp_io.py`; each tool takes one argument,
`request`, holding that model. A `DocumentRef` gives exactly one of `path`, `doc_id` or
`content_base64` + `filename` (`url` is not fetched by this build).

| Tool | Input (`request`) | Output | Typical latency (laptop, local model) |
|---|---|---|---|
| `extract_requirements` | `ExtractRequirementsInput` | `RequirementSet` | 2-10 min per section; seconds on replay |
| `check_submittal` | `CheckSubmittalInput` | `ComplianceReport` | 3-15 min; seconds on replay |
| `backcheck_submittal` | `BackcheckInput` | `BackCheckReport` | as `check_submittal` |
| `draft_review` | `DraftReviewInput` | `ReviewDraft` | < 10 s |
| `get_evidence` | `GetEvidenceInput` | `Evidence` (page crop, base64 PNG) | < 2 s |
| `get_report` | `GetReportInput` | `ComplianceReport` | < 1 s |
| `ingest_document` | `IngestDocumentInput` | `DocumentInfo` | 1-10 s |
| `server_info` | none | `ServerInfo` | < 1 s |
| `find_equivalents` | `FindEquivalentsInput` | `EquivalentsReport` | not available in this build (returns an `E_INTERNAL` error saying so) |
| `compare_vendors` | `CompareVendorsInput` | `VendorMatrix` | not available in this build (returns an `E_INTERNAL` error saying so) |

Results are stored by id under `$SPECPROOF_VAR_DIR/store`, so `get_report`, `draft_review` and
`backcheck_submittal` find earlier results across calls and restarts.

Verdicts: `complies`, `deviates`, `missing`, `needs_review`, `not_applicable`.
`needs_review` means SpecProof could not prove the point either way and a person must decide;
it is never a guess.

### Example call (`check_submittal`)

```json
{
  "request": {
    "reqset_id": "rqs_0f1e2d3c4b5a6978",
    "submittal": {"path": "C:/projects/alpha/submittals/SWGR-R0.pdf"},
    "project_context": {
      "project_id": "alpha",
      "submittal_date": "2026-12-08",
      "quoted_lead_time_weeks": 42,
      "need_on_site_date": "2027-12-15"
    }
  }
}
```

If the recommended stamp is C/D or `schedule_impact.at_risk` is true, notify the PM and attach
the HTML report (`specproof demo` shows the renderer; `src/specproof/report/html.py`).

## Pipelines not merged yet

The server imports each pipeline lazily (`src/specproof/mcp_server/engine.py`). If a pipeline
is missing from the build, the tool returns the synthetic contract example and adds
`stub: <pipeline> pipeline not available in this build` to `run.warnings`; `draft_review`
builds a plain draft from the report's own fields. Clients should treat any result whose
`run.warnings` starts with `stub:` as a placeholder, not a review.

## Amber loop example

`examples/amber_conductor.py` drives the server over stdio the way Amber would: check, then
(stamp C/D or at risk) find equivalents (logged as not available), then draft the review,
logging every call with its run id.

```bash
uv run python examples/amber_conductor.py --reqset-id <id> --submittal <path to PDF>
uv run python examples/amber_conductor.py --example   # offline, uses the stored example
```
