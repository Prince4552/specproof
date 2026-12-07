"""`specproof llm-smoke`: one tiny structured call to prove the local model works."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from specproof.contracts import LLMMode, RunMeta
from specproof.llm.gateway import LLMGateway
from specproof.llm.prompts import DocBlock

SMOKE_TEXT = (
    "SYNTHETIC SMOKE DOCUMENT (fictional).\n"
    "Short-circuit current rating: 65 kA RMS symmetrical at 480 V.\n"
    "Enclosure: indoor, NEMA 1."
)


class SmokeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parameter: str = Field(description="snake_case name of the rated value")
    value: float | None
    unit: str | None
    quote: str | None = Field(description="exact words copied from the document")


async def run_smoke(gateway: LLMGateway | None = None) -> tuple[SmokeAnswer, RunMeta, bool]:
    """Returns (answer, run meta, quote_found_verbatim)."""
    gw = gateway or LLMGateway.from_settings(mode=LLMMode.LIVE)
    answer = await gw.parse(
        "llm_smoke",
        SmokeAnswer,
        documents=[DocBlock(doc_id="doc_smoke", page=1, text=SMOKE_TEXT)],
        max_tokens=256,
    )
    found = bool(answer.quote) and (answer.quote or "") in SMOKE_TEXT
    return answer, gw.run_meta(), found
