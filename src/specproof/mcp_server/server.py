"""SpecProof MCP server (official `mcp` SDK v2, `MCPServer`).

Every tool returns a typed contract model, so clients get `structuredContent` validated
against the tool's `outputSchema` plus the same JSON as text. Errors come back as tool
errors (`isError=true`) whose text is an `ErrorInfo` JSON.

Transports: stdio (default) and streamable HTTP on 127.0.0.1 with an optional bearer
token from `SPECPROOF_MCP_TOKEN`.
"""

from __future__ import annotations

import hmac
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, ValidationError

from specproof import __version__
from specproof.config import Settings, get_settings
from specproof.contracts import (
    BackCheckReport,
    ComplianceReport,
    DocumentInfo,
    EquivalentsReport,
    ErrorInfo,
    Evidence,
    RequirementSet,
    ReviewDraft,
    ServerInfo,
    VendorMatrix,
)
from specproof.contracts.mcp_io import (
    BackcheckInput,
    CheckSubmittalInput,
    CompareVendorsInput,
    DraftReviewInput,
    ExtractRequirementsInput,
    FindEquivalentsInput,
    GetEvidenceInput,
    GetReportInput,
    IngestDocumentInput,
)
from specproof.errors import SpecProofError
from specproof.mcp_server.engine import Engine
from specproof.store import Store

log = logging.getLogger(__name__)

# Return types: a CallToolResult validated against (and advertising) the contract model.
OutBackCheckReport = Annotated[CallToolResult, BackCheckReport]
OutComplianceReport = Annotated[CallToolResult, ComplianceReport]
OutDocumentInfo = Annotated[CallToolResult, DocumentInfo]
OutEquivalentsReport = Annotated[CallToolResult, EquivalentsReport]
OutEvidence = Annotated[CallToolResult, Evidence]
OutRequirementSet = Annotated[CallToolResult, RequirementSet]
OutReviewDraft = Annotated[CallToolResult, ReviewDraft]
OutServerInfo = Annotated[CallToolResult, ServerInfo]
OutVendorMatrix = Annotated[CallToolResult, VendorMatrix]

_COMMON = (
    " Runs on a local open-weight model (Ollama) on the user's laptop: cost $0, no data leaves"
    " the machine. Verdicts: complies | deviates | missing | needs_review | not_applicable."
    " `needs_review` means SpecProof could not verify the point with proof and a person must"
    " decide; it is never a guess. Every claim carries a verbatim quote with document and page."
    " Output is a recommendation, never a final approval: a person reviews and stamps."
)

INSTRUCTIONS = (
    "SpecProof checks construction submittals for long-lead electrical equipment against the"
    " spec, with proof from both documents. Typical flow: extract_requirements once per spec"
    " section (keep the reqset_id) -> check_submittal for each vendor submittal (keep the"
    " report_id) -> draft_review for the transmittal -> backcheck_submittal for a resubmittal."
    " get_evidence shows the page crop behind any finding. Results are stored by id; get_report"
    " re-reads them instantly. Errors are ErrorInfo JSON with a code and a retryable flag."
    + _COMMON
)

DESCRIPTIONS: dict[str, str] = {
    "extract_requirements": (
        "Turn one construction spec section (PDF/DOCX) into atomic, cited requirements."
        " Call once when a spec section is issued or revised, then reuse the returned"
        " `reqset_id` for every submittal on that package. Input: `spec` (a DocumentRef: path,"
        " doc_id or content_base64+filename), project_id, optional spec_section and"
        " apply_overrides (project choices for bracketed guide-spec options). Output:"
        " RequirementSet; each requirement has a parameter, operator, target and a verified"
        " spec quote with page. Typical latency on a laptop local model: 2-10 minutes"
        " per section (seconds on a replay/cache hit)."
    ),
    "check_submittal": (
        "The main tool. Check a vendor submittal against a stored requirement set and return"
        " one finding per requirement with proof from both documents (spec quote + submittal"
        " quote, page and box). Call when a submittal or product data sheet arrives. Input:"
        " reqset_id (from extract_requirements), submittal (DocumentRef), optional"
        " project_context (dates Amber knows: submittal date, quoted lead time, need-on-site"
        " date) and proposed_variant. Output: ComplianceReport with a recommended review stamp"
        " (A no exceptions, B make corrections, C revise and resubmit, D rejected), a"
        " provisional flag when critical items still need a person, coverage, schedule impact"
        " and security flags. If the stamp is C/D or schedule_impact.at_risk is true, notify"
        " the PM. Numbers are compared by deterministic code, not by the model. Typical latency"
        " on a laptop local model: 3-15 minutes."
    ),
    "backcheck_submittal": (
        "Re-check a resubmittal against the earlier review: which comments were resolved,"
        " which are still open and what regressed. Call when a revised submittal (R1, R2...)"
        " arrives. Input: prior_report_id (a stored ComplianceReport) and resubmittal"
        " (DocumentRef). Output: BackCheckReport with per-requirement status and a recommended"
        " stamp; escalate regressions. Typical latency: same as check_submittal."
    ),
    "find_equivalents": (
        "Find verified or-equal products from the local catalog when equipment fails the spec"
        " or arrives too late. NOT AVAILABLE IN THIS BUILD: returns an E_INTERNAL error"
        " saying so; tell the PM to source alternates manually."
    ),
    "compare_vendors": (
        "Compare 2-8 vendor documents technically against one spec. NOT AVAILABLE IN THIS"
        " BUILD: returns an E_INTERNAL error saying so; call check_submittal once per vendor"
        " instead and compare the reports."
    ),
    "draft_review": (
        "Draft the review stamp, reviewer comments and transmittal text for a stored"
        " ComplianceReport. Call after check_submittal when the PM wants a review package."
        " Input: report_id, optional reviewer_name. Output: ReviewDraft (stamp, label,"
        " transmittal markdown, comments with spec and evidence references). Draft only; a"
        " person edits and stamps, and Amber sends it only after approval. Latency < 10 s."
    ),
    "get_evidence": (
        "Show the proof: locate a quote (or a box) on a page of a stored document and return"
        " the page text excerpt plus a PNG crop with the quote boxed (base64). Call when a"
        " person asks 'show me' about a finding: pass the doc_id and page from the finding's"
        " spec_ref or evidence_refs and its quote. Latency < 2 s."
    ),
    "get_report": (
        "Return a stored ComplianceReport by report_id (from check_submittal). Use it to"
        " re-read a report without re-running the check. Latency < 1 s."
    ),
    "ingest_document": (
        "Add a document (spec, submittal, catalog, proposal) to the local store: pages, words"
        " with boxes, spec paragraphs, tables and hidden-text/injection flags. Returns"
        " DocumentInfo with the content-addressed doc_id you can pass as DocumentRef.doc_id."
        " Latency 1-10 s."
    ),
    "server_info": (
        "Version, schema version, LLM mode (live/record/replay/auto), model per role, catalog"
        " size and the tool list. Call first to check the server is up. Latency < 1 s."
    ),
}
for _k in DESCRIPTIONS:
    if _k not in ("find_equivalents", "compare_vendors"):
        DESCRIPTIONS[_k] += _COMMON


def _error_result(info: ErrorInfo) -> CallToolResult:
    """A tool error whose only text is the `ErrorInfo` JSON (docs/CONTRACTS.md section 5)."""
    return CallToolResult(
        content=[TextContent(type="text", text=info.model_dump_json())], is_error=True
    )


def _ok(obj: BaseModel) -> CallToolResult:
    """Structured result plus the same JSON as text for older clients."""
    return CallToolResult(
        content=[TextContent(type="text", text=obj.model_dump_json())],
        structured_content=obj.model_dump(mode="json"),
    )


async def _guard(fn: Callable[[], Awaitable[BaseModel]]) -> CallToolResult:
    """Run a tool body; map every failure to an `ErrorInfo` tool error."""
    try:
        return _ok(await fn())
    except SpecProofError as exc:
        return _error_result(exc.info())
    except ValidationError as exc:
        return _error_result(
            ErrorInfo(code="E_CONTRACT_VIOLATION", message=str(exc)[:2000], retryable=False)
        )
    except Exception as exc:
        log.exception("tool failed")
        return _error_result(
            ErrorInfo(code="E_INTERNAL", message=f"{type(exc).__name__}: {exc}", retryable=False)
        )


def _sync(fn: Callable[[], BaseModel]) -> Callable[[], Awaitable[BaseModel]]:
    async def run() -> BaseModel:
        return fn()

    return run


def _not_available(tool: str) -> CallToolResult:
    return _error_result(
        ErrorInfo(
            code="E_INTERNAL",
            message=f"{tool} is not available in this build of SpecProof (cut from the demo"
            " scope). No result was produced; handle this step manually.",
            retryable=False,
        )
    )


def build_server(store: Store | None = None, settings: Settings | None = None) -> MCPServer:
    """Create the MCP server with every SpecProof tool registered."""
    settings = settings or get_settings()
    engine = Engine(store or Store(settings.store_dir), settings)
    mcp: MCPServer = MCPServer(name="specproof", version=__version__, instructions=INSTRUCTIONS)
    ro = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    rw = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

    @mcp.tool(description=DESCRIPTIONS["extract_requirements"], annotations=rw)
    async def extract_requirements(
        request: ExtractRequirementsInput,
    ) -> OutRequirementSet:
        return await _guard(lambda: engine.extract_requirements(request))

    @mcp.tool(description=DESCRIPTIONS["check_submittal"], annotations=rw)
    async def check_submittal(
        request: CheckSubmittalInput,
    ) -> OutComplianceReport:
        return await _guard(lambda: engine.check_submittal(request))

    @mcp.tool(description=DESCRIPTIONS["backcheck_submittal"], annotations=rw)
    async def backcheck_submittal(
        request: BackcheckInput,
    ) -> OutBackCheckReport:
        return await _guard(lambda: engine.backcheck_submittal(request))

    @mcp.tool(description=DESCRIPTIONS["find_equivalents"], annotations=ro)
    async def find_equivalents(
        request: FindEquivalentsInput,
    ) -> OutEquivalentsReport:
        return _not_available("find_equivalents")

    @mcp.tool(description=DESCRIPTIONS["compare_vendors"], annotations=ro)
    async def compare_vendors(
        request: CompareVendorsInput,
    ) -> OutVendorMatrix:
        return _not_available("compare_vendors")

    @mcp.tool(description=DESCRIPTIONS["draft_review"], annotations=rw)
    async def draft_review(request: DraftReviewInput) -> OutReviewDraft:
        return await _guard(_sync(lambda: engine.draft_review(request)))

    @mcp.tool(description=DESCRIPTIONS["get_evidence"], annotations=ro)
    async def get_evidence(request: GetEvidenceInput) -> OutEvidence:
        return await _guard(_sync(lambda: engine.get_evidence(request)))

    @mcp.tool(description=DESCRIPTIONS["get_report"], annotations=ro)
    async def get_report(request: GetReportInput) -> OutComplianceReport:
        return await _guard(_sync(lambda: engine.get_report(request)))

    @mcp.tool(description=DESCRIPTIONS["ingest_document"], annotations=rw)
    async def ingest_document(
        request: IngestDocumentInput,
    ) -> OutDocumentInfo:
        return await _guard(_sync(lambda: engine.ingest_document(request)))

    @mcp.tool(description=DESCRIPTIONS["server_info"], annotations=ro)
    async def server_info() -> OutServerInfo:
        return await _guard(_sync(engine.server_info))

    return mcp


class BearerAuth:
    """Tiny ASGI wrapper: require `Authorization: Bearer <token>` on every HTTP request."""

    def __init__(self, app: Any, token: str) -> None:
        self.app = app
        self.token = token.encode()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            headers = dict(scope.get("headers") or [])
            got = headers.get(b"authorization", b"")
            if not hmac.compare_digest(got, b"Bearer " + self.token):
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                body = ErrorInfo(
                    code="E_INVALID_INPUT", message="missing or bad bearer token", retryable=False
                ).model_dump_json()
                await send({"type": "http.response.body", "body": body.encode()})
                return
        await self.app(scope, receive, send)


def http_app(server: MCPServer, token: str | None) -> Any:
    """Streamable HTTP ASGI app at /mcp, wrapped with bearer auth when a token is set."""
    app = server.streamable_http_app(host="127.0.0.1")
    return BearerAuth(app, token) if token else app


def serve(http: bool = False, port: int = 8765) -> None:
    """Run the server: stdio by default, streamable HTTP on 127.0.0.1 with `http=True`."""
    settings = get_settings()
    server = build_server(settings=settings)
    if not http:
        server.run("stdio")
        return
    import uvicorn

    token = settings.mcp_token.get_secret_value() if settings.mcp_token else None
    if not token:
        log.warning("SPECPROOF_MCP_TOKEN not set: HTTP server runs without auth on 127.0.0.1")
    uvicorn.run(http_app(server, token), host="127.0.0.1", port=port, log_level="info")
