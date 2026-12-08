"""Label format for one evaluation case (shared by the generator and the eval harness).

Layout on disk (see docs/INTEGRATION.md):
    eval/datasets/<set>/cases/<case_id>/labels.json   (this model)
    eval/datasets/<set>/cases/<case_id>/submittal.pdf
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from specproof.contracts import ProjectContext, Verdict


class ItemLabel(BaseModel):
    """Gold verdict for one requirement in one case."""

    verdict: Verdict
    operator: str | None = Field(default=None, description="mutation operator that set it, if any")
    note: str = ""


class CaseLabels(BaseModel):
    case_id: str
    set: str = Field(description="smoke | dev | test | real | heldout")
    spec_section: str
    reqset_path: str = Field(description="repo-relative path to the gold RequirementSet JSON")
    submittal: str = Field(default="submittal.pdf", description="file name inside the case folder")
    synthetic: bool = True
    proposed_variant: str | None = None
    project_context: ProjectContext | None = None
    operators: list[str] = Field(default_factory=list)
    clean_twin: str | None = Field(default=None, description="case_id of the un-injected twin")
    prior_case: str | None = Field(default=None, description="R0 case_id when this is an R1")
    seed: int | None = None
    labels: dict[str, ItemLabel] = Field(description="req_id -> gold label; one per requirement")


def load_case(case_dir: Path) -> CaseLabels:
    """Read `labels.json` from a case folder."""
    return CaseLabels.model_validate_json((case_dir / "labels.json").read_text(encoding="utf-8"))


def save_case(case_dir: Path, labels: CaseLabels) -> None:
    """Write `labels.json` (sorted keys, LF) into a case folder."""
    case_dir.mkdir(parents=True, exist_ok=True)
    text = labels.model_dump_json(indent=2, exclude_none=False)
    (case_dir / "labels.json").write_text(text + "\n", encoding="utf-8", newline="\n")


def iter_cases(set_dir: Path) -> list[Path]:
    """Case folders of a set, sorted by name."""
    cases = set_dir / "cases"
    return (
        sorted(p for p in cases.iterdir() if (p / "labels.json").exists()) if cases.exists() else []
    )
