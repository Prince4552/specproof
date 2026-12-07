"""Domain and report contracts: what SpecProof returns to Amber and stores on disk.

Rules (see docs/CONTRACTS.md):
- Every model forbids unknown fields (extra="forbid").
- Every claim about a document carries a SourceRef whose quote code has located on the page.
- Frozen after milestone M1. Changes need an ADR and a SCHEMA_VERSION bump.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from specproof.contracts.enums import (
    BackCheckStatus,
    DecidedBy,
    DocRole,
    LLMMode,
    Op,
    Qualifier,
    QuantityKind,
    ReqCategory,
    ScopeClauseKind,
    SecurityFlagKind,
    Severity,
    Stamp,
    Verdict,
)

SCHEMA_VERSION = "1.0"
DOC_ID_PATTERN = r"^doc_[0-9a-f]{16}$"


class Contract(BaseModel):
    """Base for every contract model."""

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Provenance
# ---------------------------------------------------------------------------


class SourceRef(Contract):
    """Where a fact came from. The quote is verbatim and has been located by code."""

    doc_id: str = Field(pattern=DOC_ID_PATTERN, description="Content-addressed document id.")
    file_name: str
    page: int | None = Field(default=None, ge=1, description="1-based page; None for DOCX.")
    paragraph_id: str | None = Field(default=None, description="Spec paragraph, e.g. '2.2.1'.")
    quote: str = Field(max_length=600, description="Verbatim text located on the page.")
    bbox: list[float] | None = Field(
        default=None,
        min_length=4,
        max_length=4,
        description="PDF points [x0, y0, x1, y1] of the quote on the page.",
    )
    match_score: float = Field(ge=0, le=100, description="Quote match score (100 = exact).")
    url: str | None = None
    doc_revision: str | None = None


class DocumentInfo(Contract):
    doc_id: str = Field(pattern=DOC_ID_PATTERN)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    file_name: str
    role: DocRole
    pages: int | None = None
    title: str | None = None
    manufacturer: str | None = Field(
        default=None, description="Verbatim from the document or from human registration."
    )
    product_family: str | None = None
    revision: str | None = None
    url: str | None = None
    retrieved_at: datetime | None = None
    synthetic: bool = Field(default=False, description="True for team-generated sample documents.")


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------


class Quantity(Contract):
    """A stated value. `text` is as written; norm_* are canonical units chosen by code."""

    text: str
    value: float | None = None
    value_max: float | None = None
    unit: str | None = None
    norm_value: float | None = None
    norm_value_max: float | None = None
    norm_unit: str | None = None
    kind: QuantityKind = QuantityKind.OTHER
    qualifier: Qualifier = Qualifier.UNSPECIFIED


class Condition(Contract):
    """A condition attached to a value, e.g. efficiency 'at 50% load'."""

    key: str = Field(description="snake_case, e.g. load_pct, ambient_c, altitude_m, power_factor.")
    op: Literal["eq", "ge", "le", "between"] = "eq"
    value: float | None = None
    value_max: float | None = None
    unit: str | None = None
    text: str


# ---------------------------------------------------------------------------
# SpecReader
# ---------------------------------------------------------------------------


class Override(Contract):
    """A project choice that resolved a bracketed option in a guide spec."""

    paragraph_id: str
    original_text: str
    chosen_text: str
    rationale: str
    approved_by: str | None = None


class Requirement(Contract):
    req_id: str = Field(description="'{section}/{paragraph}#{n}', e.g. '262300/2.2.1#3'.")
    spec_section: str
    paragraph_id: str
    text: str = Field(description="One atomic requirement in plain words.")
    category: ReqCategory
    parameter: str = Field(description="snake_case parameter name, canonical when known.")
    op: Op
    target: Quantity | None = None
    allowed_values: list[str] = Field(default_factory=list)
    conditions: list[Condition] = Field(default_factory=list)
    mandatory: bool = Field(default=True, description="'shall' = True; 'should' = False.")
    checkable_from_product_data: bool = True
    severity: Severity = Severity.MAJOR
    ambiguity: list[str] = Field(
        default_factory=list,
        description="Flags such as unresolved_bracket, as_indicated, drawing_reference.",
    )
    source: SourceRef


class RunMeta(Contract):
    """Cost, speed and model trail for one tool run."""

    run_id: str
    started_at: datetime
    duration_ms: int = Field(ge=0)
    mode: LLMMode
    models: list[str] = Field(default_factory=list)
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    replay_hits: int = 0
    cost_usd: float = 0.0
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class RequirementSet(Contract):
    schema_version: Literal["1.0"] = "1.0"
    reqset_id: str
    project_id: str
    spec_section: str
    spec_title: str | None = None
    equipment_class: str | None = None
    spec_doc: DocumentInfo
    overrides_applied: list[Override] = Field(default_factory=list)
    requirements: list[Requirement]
    paragraphs_scanned: int = Field(ge=0)
    dropped_unverified: int = Field(ge=0, description="Model drafts dropped: quote not found.")
    run: RunMeta


# ---------------------------------------------------------------------------
# SubmittalCheck
# ---------------------------------------------------------------------------


class ProductAttribute(Contract):
    """A verified value found in a submittal or product document."""

    parameter: str
    value: Quantity
    conditions: list[Condition] = Field(default_factory=list)
    variant_label: str | None = Field(
        default=None, description="Rating column/model the value belongs to, verbatim."
    )
    source: SourceRef
    extraction_confidence: float = Field(ge=0, le=1)


class Finding(Contract):
    finding_id: str
    req_id: str
    parameter: str
    verdict: Verdict
    severity: Severity
    decided_by: DecidedBy
    confidence: float = Field(ge=0, le=1)
    confidence_factors: dict[str, float] = Field(default_factory=dict)
    required_text: str
    required: Quantity | None = None
    provided: list[ProductAttribute] = Field(default_factory=list)
    spec_ref: SourceRef
    evidence_refs: list[SourceRef] = Field(default_factory=list)
    rule: str | None = Field(default=None, description="Deterministic rule applied, if any.")
    rationale: str
    flags: list[str] = Field(
        default_factory=list,
        description="e.g. typical_value, condition_mismatch, variant_ambiguous, kind_mismatch.",
    )
    reviewer_comment: str | None = None


class Coverage(Contract):
    requirements_total: int = Field(ge=0)
    findings_total: int = Field(ge=0)
    by_verdict: dict[str, int]
    auto_decided: int = Field(ge=0)
    needs_review: int = Field(ge=0)
    unaccounted: int = Field(default=0, ge=0, description="Must be 0: one finding per requirement.")


class ProjectContext(Contract):
    """Dates Amber already knows. SpecProof never predicts lead times."""

    project_id: str
    package_id: str | None = None
    submittal_date: date | None = None
    review_cycle_days: int = Field(default=14, ge=0)
    resubmittal_prep_days: int = Field(default=7, ge=0)
    shipping_days: int = Field(default=7, ge=0)
    quoted_lead_time_weeks: float | None = Field(default=None, ge=0)
    order_by_date: date | None = None
    need_on_site_date: date | None = None


class ScheduleImpact(Contract):
    expected_resubmittal_cycles: int = Field(ge=0)
    projected_approval_date: date | None = None
    projected_delivery_date: date | None = None
    float_days: int | None = None
    misses_order_by: bool | None = None
    at_risk: bool
    assumptions: list[str] = Field(description="Every input and default used, in words.")


class SecurityFlag(Contract):
    kind: SecurityFlagKind
    detail: str
    source: SourceRef | None = None


class ReviewerComment(Contract):
    comment_id: str
    req_id: str
    severity: Severity
    text: str
    spec_ref: SourceRef
    evidence_ref: SourceRef | None = None


class VariantContext(Contract):
    resolved_variant: str | None = None
    method: Literal["input", "cover_sheet", "bill_of_materials", "single_variant", "unresolved"]
    candidates_seen: list[str] = Field(default_factory=list)
    source: SourceRef | None = None


class ComplianceReport(Contract):
    schema_version: Literal["1.0"] = "1.0"
    report_id: str
    project_id: str
    reqset_id: str
    spec_section: str
    submittal: DocumentInfo
    vendor_as_stated: str | None = None
    variant: VariantContext
    stamp_recommendation: Stamp
    stamp_provisional: bool = Field(
        description="True when critical findings still need a person before stamping."
    )
    stamp_confidence: float = Field(ge=0, le=1)
    requires_human_approval: Literal[True] = True
    summary: str
    coverage: Coverage
    findings: list[Finding]
    reviewer_comments: list[ReviewerComment] = Field(default_factory=list)
    schedule_impact: ScheduleImpact | None = None
    security_flags: list[SecurityFlag] = Field(default_factory=list)
    disclaimers: list[str] = Field(default_factory=list)
    run: RunMeta


# ---------------------------------------------------------------------------
# BackCheck
# ---------------------------------------------------------------------------


class BackCheckItem(Contract):
    req_id: str
    parameter: str
    prior_verdict: Verdict | None = None
    new_verdict: Verdict
    status: BackCheckStatus
    note: str
    evidence_ref: SourceRef | None = None


class BackCheckReport(Contract):
    schema_version: Literal["1.0"] = "1.0"
    backcheck_id: str
    prior_report_id: str
    new_report_id: str
    items: list[BackCheckItem]
    counts: dict[str, int]
    stamp_recommendation: Stamp
    requires_human_approval: Literal[True] = True
    summary: str
    run: RunMeta


# ---------------------------------------------------------------------------
# OrEqual (equivalents)
# ---------------------------------------------------------------------------


class UnknownItem(Contract):
    req_id: str
    parameter: str
    ask_vendor: str = Field(description="Question to send the vendor to close this gap.")


class Candidate(Contract):
    candidate_id: str
    rank: int = Field(ge=1)
    manufacturer: str = Field(description="Verbatim as printed in a source document.")
    product_family: str = Field(description="Verbatim as printed in a source document.")
    variant: str | None = Field(default=None, description="Verbatim rating/model label.")
    source_docs: list[DocumentInfo]
    report_id: str = Field(description="Full ComplianceReport for this candidate.")
    counts: dict[str, int]
    blocking: list[str] = Field(description="req_ids with a critical deviation.")
    unknowns: list[UnknownItem] = Field(default_factory=list)
    fit_score: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    why_matches: list[str] = Field(default_factory=list)
    why_falls_short: list[str] = Field(default_factory=list)
    lead_time_weeks: float | None = Field(
        default=None, description="Only if the caller supplied it."
    )
    lead_time_source: str | None = None


class ExcludedCandidate(Contract):
    manufacturer: str
    product_family: str
    reason: str
    source: SourceRef | None = None


class EquivalentsReport(Contract):
    schema_version: Literal["1.0"] = "1.0"
    equiv_id: str
    reqset_id: str
    basis_of_design: str | None = None
    constraints: dict[str, str] = Field(default_factory=dict)
    candidates: list[Candidate]
    excluded: list[ExcludedCandidate] = Field(default_factory=list)
    search_scope: str = Field(description="What was searched; never implies a full market search.")
    substitution_request_markdown: str | None = None
    requires_human_approval: Literal[True] = True
    run: RunMeta


# ---------------------------------------------------------------------------
# VendorMatrix (technical comparison)
# ---------------------------------------------------------------------------


class VendorColumn(Contract):
    vendor_label: str
    doc: DocumentInfo
    report_id: str
    counts: dict[str, int]
    blocking: int = Field(ge=0)
    unknown_critical: int = Field(ge=0)


class MatrixCell(Contract):
    vendor_label: str
    verdict: Verdict
    confidence: float = Field(ge=0, le=1)
    finding_id: str


class MatrixRow(Contract):
    req_id: str
    parameter: str
    severity: Severity
    cells: list[MatrixCell]


class ScopeClause(Contract):
    vendor_label: str
    kind: ScopeClauseKind
    source: SourceRef
    related_req_ids: list[str] = Field(default_factory=list)
    note: str


class VendorMatrix(Contract):
    schema_version: Literal["1.0"] = "1.0"
    matrix_id: str
    reqset_id: str
    vendors: list[VendorColumn]
    rows: list[MatrixRow]
    scope_clauses: list[ScopeClause] = Field(default_factory=list)
    summary: str
    run: RunMeta


# ---------------------------------------------------------------------------
# Review draft, evidence, server info, errors
# ---------------------------------------------------------------------------


class ReviewDraft(Contract):
    schema_version: Literal["1.0"] = "1.0"
    draft_id: str
    report_id: str
    stamp: Stamp
    stamp_label: str
    transmittal_markdown: str
    comments: list[ReviewerComment]
    requires_human_approval: Literal[True] = True


class Evidence(Contract):
    source: SourceRef
    page_text_excerpt: str
    image_png_base64: str | None = Field(
        default=None, description="Page crop with the quote boxed."
    )


class ServerInfo(Contract):
    name: Literal["specproof"] = "specproof"
    version: str
    schema_version: str
    mode: LLMMode
    models: dict[str, str]
    catalog_documents: int = Field(ge=0)
    tools: list[str]


ErrorCode = Literal[
    "E_INVALID_INPUT",
    "E_DOC_NOT_FOUND",
    "E_PARSE_FAILED",
    "E_BUDGET_EXCEEDED",
    "E_LLM_UNAVAILABLE",
    "E_REPLAY_MISS",
    "E_CONTRACT_VIOLATION",
    "E_INTERNAL",
]


class ErrorInfo(Contract):
    code: ErrorCode
    message: str
    retryable: bool
