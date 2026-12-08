"""Run options for SubmittalCheck, including the ablation switches used by the eval lane."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CheckOptions(BaseModel):
    """Options for one `check_submittal` run (defaults = the full system)."""

    model_config = ConfigDict(extra="forbid")

    tau: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Abstention threshold; None = config/calibration.yaml.",
    )
    no_quote_verification: bool = Field(
        default=False, description="Ablation: keep attributes whose quote was not located."
    )
    llm_decides_numbers: bool = Field(
        default=False, description="Ablation: the judge decides numeric requirements too."
    )
    no_abstention: bool = Field(default=False, description="Ablation: tau = 0.")
