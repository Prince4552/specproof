"""FakeLLM: canned objects by prompt name, for tests and offline development.

    fake = FakeLLM({"spec_extract": [batch1, batch2], "judge_plain": lambda req, model: ...})

A list is served in order (the last item repeats); a callable gets the request and output model.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel

from specproof.errors import ReplayMissError
from specproof.llm.provider import ChatRequest, LLMProvider, ParsedResult, RawResult, Usage

T = TypeVar("T", bound=BaseModel)
Responder = Callable[[ChatRequest, type[BaseModel]], BaseModel]
Canned = BaseModel | list[BaseModel] | Responder


@dataclass
class FakeCall:
    prompt: str
    request: ChatRequest
    output_model: str


class FakeLLM(LLMProvider):
    name = "fake"
    model_name = "fake-model"

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses: dict[str, Any] = dict(responses or {})
        self.calls: list[FakeCall] = []
        self._served: dict[str, int] = {}

    def set(self, prompt: str, response: Canned) -> None:
        self.responses[prompt] = response
        self._served.pop(prompt, None)

    def calls_for(self, prompt: str) -> list[FakeCall]:
        return [c for c in self.calls if c.prompt == prompt]

    async def complete(self, req: ChatRequest) -> RawResult:  # pragma: no cover - unused
        raise NotImplementedError("FakeLLM serves parsed objects directly")

    async def parse(self, req: ChatRequest, output_model: type[T]) -> ParsedResult[T]:
        prompt = req.params.get("_prompt", "")
        self.calls.append(FakeCall(prompt, req, output_model.__name__))
        if prompt not in self.responses:
            raise ReplayMissError(f"FakeLLM has no canned response for prompt {prompt!r}")
        canned = self.responses[prompt]
        if callable(canned) and not isinstance(canned, BaseModel):
            obj: BaseModel = canned(req, output_model)
        elif isinstance(canned, list):
            i = self._served.get(prompt, 0)
            obj = canned[min(i, len(canned) - 1)]
            self._served[prompt] = i + 1
        else:
            obj = canned
        if not isinstance(obj, output_model):
            obj = output_model.model_validate(obj.model_dump())
        text = obj.model_dump_json()
        usage = Usage(
            input_tokens=len(req.system + str(req.messages)) // 4, output_tokens=len(text) // 4
        )
        return ParsedResult(obj, usage, self.model_name, 1, 0, text)
