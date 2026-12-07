"""Inputs for the MCP tools. Outputs are the report models in models.py."""

from datetime import date

from pydantic import Field, model_validator

from specproof.contracts.enums import DocRole
from specproof.contracts.models import Contract, ProjectContext


class DocumentRef(Contract):
    """Point at a document in exactly one way."""

    path: str | None = Field(default=None, description="Local path readable by the server.")
    url: str | None = Field(default=None, description="https URL; downloaded and hashed.")
    doc_id: str | None = Field(default=None, description="A document already ingested.")
    content_base64: str | None = Field(default=None, description="Raw file bytes, base64.")
    filename: str | None = Field(default=None, description="Required with content_base64.")

    @model_validator(mode="after")
    def _exactly_one(self) -> "DocumentRef":
        given = [v for v in (self.path, self.url, self.doc_id, self.content_base64) if v]
        if len(given) != 1:
            raise ValueError("Provide exactly one of path, url, doc_id, content_base64.")
        if self.content_base64 and not self.filename:
            raise ValueError("filename is required with content_base64.")
        return self


class ExtractRequirementsInput(Contract):
    spec: DocumentRef
    project_id: str = "alpha"
    spec_section: str | None = Field(default=None, description="e.g. '26 23 00'; detected if None.")
    equipment_class: str | None = None
    apply_overrides: bool = True


class CheckSubmittalInput(Contract):
    reqset_id: str
    submittal: DocumentRef
    project_context: ProjectContext | None = None
    proposed_variant: str | None = Field(
        default=None, description="Rating/model being submitted, if the caller knows it."
    )


class BackcheckInput(Contract):
    prior_report_id: str
    resubmittal: DocumentRef


class FindEquivalentsInput(Contract):
    reqset_id: str
    basis_of_design: str | None = None
    max_candidates: int = Field(default=5, ge=1, le=20)
    need_on_site_date: date | None = None
    known_lead_times_weeks: dict[str, float] = Field(
        default_factory=dict, description="Key 'Manufacturer|Product family'; caller-supplied only."
    )
    exclude_manufacturers: list[str] = Field(default_factory=list)


class VendorDocument(Contract):
    vendor_label: str
    document: DocumentRef


class CompareVendorsInput(Contract):
    reqset_id: str
    documents: list[VendorDocument] = Field(min_length=2, max_length=8)
    extract_scope_clauses: bool = True


class DraftReviewInput(Contract):
    report_id: str
    reviewer_name: str | None = None


class GetEvidenceInput(Contract):
    doc_id: str
    page: int = Field(ge=1)
    quote: str | None = None
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    render_image: bool = True


class GetReportInput(Contract):
    report_id: str


class IngestDocumentInput(Contract):
    document: DocumentRef
    role: DocRole
    manufacturer: str | None = None
    product_family: str | None = None
    url: str | None = None
