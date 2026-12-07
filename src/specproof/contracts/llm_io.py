"""Shapes the model must return (Claude structured outputs).

Constraints for every model here (checked by tests via schema_tools.structured_output_issues):
- extra="forbid" (additionalProperties: false on every object)
- every field required (nullable instead of optional-with-default)
- no dict fields, no recursion, no oneOf, no numeric/length constraints
These are drafts. Code verifies quotes and decides verdicts before anything reaches a report.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from specproof.contracts.enums import Op, Qualifier, ReqCategory, ScopeClauseKind


class LLMContract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConditionDraft(LLMContract):
    key: str = Field(description="snake_case condition name, e.g. load_pct, ambient_c, altitude_m.")
    op: Literal["eq", "ge", "le", "between"]
    value: float | None
    value_max: float | None
    unit: str | None
    text: str = Field(description="Condition exactly as written.")


class RequirementDraft(LLMContract):
    paragraph_id: str = Field(description="Paragraph number the quote comes from.")
    quote: str = Field(description="Exact words copied from that paragraph. No paraphrase.")
    text: str = Field(description="The single requirement restated plainly.")
    category: ReqCategory
    parameter: str = Field(description="snake_case parameter, e.g. short_circuit_rating_ka.")
    op: Op
    value_text: str | None = Field(description="Target exactly as written, e.g. '100 kA'.")
    value: float | None
    value_max: float | None
    unit: str | None
    qualifier: Qualifier
    allowed_values: list[str]
    conditions: list[ConditionDraft]
    mandatory: bool = Field(description="True for 'shall', False for 'should'.")
    checkable_from_product_data: bool
    ambiguity: list[str] = Field(
        description="Flags: unresolved_bracket, as_indicated, drawing_reference, conflicting."
    )


class RequirementDraftBatch(LLMContract):
    requirements: list[RequirementDraft]
    skipped_paragraph_ids: list[str] = Field(description="Paragraphs with no product requirement.")
    notes: str | None


class AttributeDraft(LLMContract):
    req_id: str
    found: bool
    page: int | None
    quote: str | None = Field(description="Exact words copied from that page. Null if not found.")
    value_text: str | None
    value: float | None
    value_max: float | None
    unit: str | None
    qualifier: Qualifier
    conditions: list[ConditionDraft]
    variant_label: str | None = Field(
        description="Model or rating column the value belongs to, exactly as printed."
    )
    note: str | None


class AttributeDraftBatch(LLMContract):
    attributes: list[AttributeDraft]


class JudgeVote(LLMContract):
    req_id: str
    verdict: Literal["complies", "deviates", "missing", "needs_review"]
    page: int | None
    quote: str | None
    reason: str


class JudgeVoteBatch(LLMContract):
    votes: list[JudgeVote]


class VariantDraft(LLMContract):
    variant_labels_seen: list[str]
    proposed_variant: str | None
    page: int | None
    quote: str | None
    reason: str


class DocIdentityDraft(LLMContract):
    manufacturer: str | None
    product_family: str | None
    vendor: str | None
    revision: str | None
    equipment_class: str | None
    page: int | None
    quote: str | None


class ScopeClauseDraft(LLMContract):
    kind: ScopeClauseKind
    page: int
    quote: str
    related_req_ids: list[str]
    note: str


class ScopeClauseBatch(LLMContract):
    clauses: list[ScopeClauseDraft]


class BaselineVerdict(LLMContract):
    """Output of the naive one-shot baseline used only in evaluation."""

    req_id: str
    verdict: Literal["complies", "deviates", "missing", "needs_review", "not_applicable"]
    page: int | None
    quote: str | None
    reason: str


class BaselineBatch(LLMContract):
    verdicts: list[BaselineVerdict]


LLM_IO_MODELS: tuple[type[LLMContract], ...] = (
    RequirementDraftBatch,
    AttributeDraftBatch,
    JudgeVoteBatch,
    VariantDraft,
    DocIdentityDraft,
    ScopeClauseBatch,
    BaselineBatch,
)
