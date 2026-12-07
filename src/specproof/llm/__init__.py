"""LLM gateway package. Import `LLMGateway`; never call a provider SDK elsewhere."""

from specproof.llm.fake import FakeLLM
from specproof.llm.gateway import LLMGateway
from specproof.llm.prompts import DocBlock

__all__ = ["DocBlock", "FakeLLM", "LLMGateway"]
