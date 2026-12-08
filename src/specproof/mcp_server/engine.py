"""Adapter between the MCP tools / demo and the pipelines built by other lanes.

Pipelines are imported lazily. When a lane has not merged yet, the call falls back to the
matching `contracts.examples` object (fully synthetic) and says so in `run.warnings`
("stub: <pipeline> not available"), so clients and tests always get a typed result.
Every result is saved in the `Store` by id, so `get_report`, `draft_review` and
`backcheck_submittal` can find it later.
"""

from __future__ import annotations

import base64
import importlib
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from specproof import __version__
from specproof.config import Settings, get_settings
from specproof.contracts import (
    SCHEMA_VERSION,
    BackCheckReport,
    ComplianceReport,
    DocRole,
    DocumentInfo,
    Evidence,
    ProjectContext,
    RequirementSet,
    ReviewDraft,
    ServerInfo,
)
from specproof.contracts import examples as ex
from specproof.contracts.enums import STAMP_LABELS
from specproof.contracts.ids import stable_id
from specproof.contracts.mcp_io import (
    BackcheckInput,
    CheckSubmittalInput,
    DocumentRef,
    DraftReviewInput,
    ExtractRequirementsInput,
    GetEvidenceInput,
    GetReportInput,
    IngestDocumentInput,
)
from specproof.errors import DocNotFoundError, InvalidInputError
from specproof.store import Store

log = logging.getLogger(__name__)

TOOL_NAMES = [
    "extract_requirements",
    "check_submittal",
    "backcheck_submittal",
    "find_equivalents",
    "compare_vendors",
    "draft_review",
    "get_evidence",
    "get_report",
    "ingest_document",
    "server_info",
]
CUT_TOOLS = ("find_equivalents", "compare_vendors")


def _lazy(module: str, attr: str) -> Callable[..., Any] | None:
    """Import `module.attr`, or None when that lane has not merged yet."""
    try:
        mod = importlib.import_module(module)
    except ModuleNotFoundError as exc:
        # Only "this lane's module does not exist" means not merged; a broken import inside
        # a real pipeline must fail loudly, never turn into example output.
        if exc.name and module.startswith(exc.name):
            log.info("pipeline %s not available: %s", module, exc)
            return None
        raise
    fn = getattr(mod, attr, None)
    return fn if callable(fn) else None


def _stub_warning(name: str) -> str:
    return f"stub: {name} pipeline not available in this build (synthetic example returned)"


def _mark_stub(obj: Any, name: str) -> Any:
    run = obj.run.model_copy(update={"warnings": [*obj.run.warnings, _stub_warning(name)]})
    return obj.model_copy(update={"run": run})


STUB_BANNER = (
    "> **STUB: synthetic contract example, not a review of your submittal.** A pipeline this "
    "result depends on is not available in this build."
)


def is_stub(report: ComplianceReport) -> bool:
    """True when the report (or anything it came from) is a synthetic stand-in."""
    return any(w.startswith("stub:") for w in report.run.warnings)


def label_stub_draft(report: ComplianceReport, draft: ReviewDraft) -> ReviewDraft:
    """Carry the stub label and the report's disclaimers into the transmittal."""
    if not is_stub(report):
        return draft
    from specproof.report.common import all_disclaimers

    nl = "\n"
    notes = nl.join(f"- {d}" for d in all_disclaimers(report))
    text = f"{STUB_BANNER}{nl}{nl}{draft.transmittal_markdown}{nl}### Notes{nl}{notes}{nl}"
    return draft.model_copy(update={"transmittal_markdown": text})


def fallback_draft(report: ComplianceReport, reviewer_name: str | None = None) -> ReviewDraft:
    """Deterministic draft built only from the report's own fields (used until M9b merges)."""
    label = STAMP_LABELS[report.stamp_recommendation]
    lines = [
        "## Submittal review (DRAFT, not approved)",
        "",
        f"- Project: {report.project_id}",
        f"- Spec section: {report.spec_section}",
        f"- Submittal: {report.submittal.file_name}"
        + (f" rev {report.submittal.revision}" if report.submittal.revision else ""),
        f"- Recommended action: {report.stamp_recommendation.value} ({label})"
        + (" PROVISIONAL" if report.stamp_provisional else ""),
        f"- Reviewer: {reviewer_name or '(to be assigned)'}",
        "",
        report.summary,
        "",
        "### Comments",
    ]
    if not report.reviewer_comments:
        lines.append("No comments.")
    for i, c in enumerate(report.reviewer_comments, 1):
        page = f" p.{c.spec_ref.page}" if c.spec_ref.page else ""
        lines.append(
            f"{i}. [{c.severity.value}] {c.req_id} (spec {c.spec_ref.paragraph_id or ''}{page}):"
            f" {c.text}"
        )
    lines += [
        "",
        "This is a recommendation drafted by SpecProof. A person must review and apply the stamp.",
        "(Fallback draft: the ReviewDraft pipeline is not available in this build.)",
    ]
    return ReviewDraft(
        draft_id=stable_id("drf", report.report_id, reviewer_name or ""),
        report_id=report.report_id,
        stamp=report.stamp_recommendation,
        stamp_label=label,
        transmittal_markdown="\n".join(lines) + "\n",
        comments=report.reviewer_comments,
    )


class CheckTerms(BaseModel):
    """The terms a report was checked under, so a back-check re-checks the resubmittal alike."""

    project: ProjectContext | None = None
    proposed_variant: str | None = None


class Engine:
    """All tool logic, independent of the MCP transport (used by the server, demo and tests)."""

    def __init__(self, store: Store, settings: Settings | None = None) -> None:
        self.store = store
        self.settings = settings or get_settings()

    # -- helpers -------------------------------------------------------------

    def _gateway(self) -> Any:
        from specproof.llm.gateway import LLMGateway

        return LLMGateway(self.settings)

    def resolve_document(self, ref: DocumentRef, role: DocRole, **meta: Any) -> DocumentInfo:
        """Store (and parse) the referenced document; returns its `DocumentInfo`."""
        from specproof.ingest.pipeline import ingest_bytes

        if ref.doc_id:
            return self.store.get_document(ref.doc_id)
        if ref.url:
            raise InvalidInputError(
                "url documents are not fetched by this build; download the file and pass `path`"
            )
        if ref.path:
            path = Path(ref.path)
            if not path.is_file():
                raise DocNotFoundError(f"no file at {ref.path}")
            data, name = path.read_bytes(), path.name
        else:
            try:
                data = base64.b64decode(ref.content_base64 or "", validate=True)
            except ValueError as exc:
                raise InvalidInputError("content_base64 is not valid base64") from exc
            name = ref.filename or "document.pdf"
        return ingest_bytes(self.store, data, name, role, **meta).info

    def _save(self, kind: str, artifact_id: str, obj: BaseModel) -> None:
        self.store.save(kind, artifact_id, obj)

    def get_reqset(self, reqset_id: str) -> RequirementSet:
        return self.store.load("reqsets", reqset_id, RequirementSet)

    # -- tools ---------------------------------------------------------------

    async def extract_requirements(self, inp: ExtractRequirementsInput) -> RequirementSet:
        fn = _lazy("specproof.spec_reader.pipeline", "extract_requirements")
        if fn is None:
            rs = _mark_stub(ex.example_requirement_set(), "SpecReader")
        else:
            info = self.resolve_document(inp.spec, DocRole.SPEC)
            rs = await fn(
                self.store.original_path(info.doc_id),
                gateway=self._gateway(),
                project_id=inp.project_id,
                section=inp.spec_section,
                apply_overrides=inp.apply_overrides,
            )
        self._save("reqsets", rs.reqset_id, rs)
        return rs  # type: ignore[no-any-return]

    async def check_submittal(self, inp: CheckSubmittalInput) -> ComplianceReport:
        fn = _lazy("specproof.check.pipeline", "check_submittal")
        if fn is None:
            report = _mark_stub(ex.example_compliance_report(), "SubmittalCheck")
        else:
            reqset = self.get_reqset(inp.reqset_id)
            info = self.resolve_document(inp.submittal, DocRole.SUBMITTAL)
            report = await self.run_check(
                reqset,
                self.store.original_path(info.doc_id),
                inp.project_context,
                inp.proposed_variant,
            )
        self._save("reports", report.report_id, report)
        return report  # type: ignore[no-any-return]

    async def run_check(
        self,
        reqset: RequirementSet,
        submittal_path: Path,
        project: ProjectContext | None = None,
        proposed_variant: str | None = None,
    ) -> ComplianceReport:
        """Run SubmittalCheck on a file (falls back to the stub) and store the report."""
        fn = _lazy("specproof.check.pipeline", "check_submittal")
        if fn is None:
            report: ComplianceReport = _mark_stub(ex.example_compliance_report(), "SubmittalCheck")
        else:
            report = await fn(
                reqset,
                submittal_path,
                gateway=self._gateway(),
                project=project,
                proposed_variant=proposed_variant,
            )
        self._save("reports", report.report_id, report)
        terms = CheckTerms(project=project, proposed_variant=proposed_variant)
        self._save("check_terms", report.report_id, terms)
        return report

    async def backcheck_submittal(self, inp: BackcheckInput) -> BackCheckReport:
        prior = self.get_report(GetReportInput(report_id=inp.prior_report_id))
        fn = _lazy("specproof.backcheck.pipeline", "backcheck")
        check = _lazy("specproof.check.pipeline", "check_submittal")
        if fn is None or check is None:
            missing = "BackCheck" if fn is None else "SubmittalCheck"
            bc = _mark_stub(ex.example_backcheck_report(), missing)
        else:
            reqset = self.get_reqset(prior.reqset_id)
            info = self.resolve_document(inp.resubmittal, DocRole.SUBMITTAL)
            known = self.store.exists("check_terms", prior.report_id)
            terms = (
                self.store.load("check_terms", prior.report_id, CheckTerms)
                if known
                else CheckTerms()
            )
            current = await self.run_check(
                reqset,
                self.store.original_path(info.doc_id),
                terms.project,
                terms.proposed_variant,
            )
            if not known:
                note = (
                    "back-check: the prior check's project context and proposed variant were not "
                    "on record, so the resubmittal was checked without them"
                )
                current = current.model_copy(
                    update={
                        "run": current.run.model_copy(
                            update={"warnings": [*current.run.warnings, note]}
                        )
                    }
                )
            bc = fn(prior, current)
        self._save("backchecks", bc.backcheck_id, bc)
        return bc  # type: ignore[no-any-return]

    def backcheck_reports(
        self, prior: ComplianceReport, current: ComplianceReport
    ) -> BackCheckReport:
        """Back-check two stored reports (demo path)."""
        fn = _lazy("specproof.backcheck.pipeline", "backcheck")
        bc = (
            _mark_stub(ex.example_backcheck_report(), "BackCheck")
            if fn is None
            else fn(prior, current)
        )
        self._save("backchecks", bc.backcheck_id, bc)
        return bc  # type: ignore[no-any-return]

    def draft_review(self, inp: DraftReviewInput) -> ReviewDraft:
        report = self.get_report(GetReportInput(report_id=inp.report_id))
        fn = _lazy("specproof.review.draft", "draft_review")
        draft: ReviewDraft = (
            fallback_draft(report, inp.reviewer_name)
            if fn is None
            else fn(report, reviewer_name=inp.reviewer_name)
        )
        draft = label_stub_draft(report, draft)
        self._save("drafts", draft.draft_id, draft)
        return draft

    def get_evidence(self, inp: GetEvidenceInput) -> Evidence:
        from specproof.ingest.evidence import get_evidence

        return get_evidence(
            self.store,
            inp.doc_id,
            inp.page,
            quote=inp.quote,
            bbox=inp.bbox,
            render_image=inp.render_image,
        )

    def get_report(self, inp: GetReportInput) -> ComplianceReport:
        if not self.store.exists("reports", inp.report_id):
            raise DocNotFoundError(f"report {inp.report_id} not found; run check_submittal first")
        return self.store.load("reports", inp.report_id, ComplianceReport)

    def ingest_document(self, inp: IngestDocumentInput) -> DocumentInfo:
        return self.resolve_document(
            inp.document,
            inp.role,
            manufacturer=inp.manufacturer,
            product_family=inp.product_family,
            url=inp.url,
        )

    def server_info(self) -> ServerInfo:
        from specproof.llm.router import ROLES, Router

        router = Router(self.settings)
        models = {}
        for role in ROLES:
            r = router.route(role)
            models[role] = f"{r.provider}:{r.model}"
        return ServerInfo(
            version=__version__,
            schema_version=SCHEMA_VERSION,
            mode=self.settings.llm_mode,
            models=models,
            catalog_documents=len(self.store.list_documents(DocRole.CATALOG)),
            tools=list(TOOL_NAMES),
        )

    def seed_examples(self) -> list[str]:
        """Store the synthetic example report so clients can try get_report/draft_review offline."""
        report = _mark_stub(ex.example_compliance_report(), "example")
        self._save("reports", report.report_id, report)
        return [report.report_id]
