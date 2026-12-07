"""Model providers. Every model call in SpecProof goes through `llm/gateway.py`, which uses these.

`OllamaProvider` (default, free, local; ADR-0007) calls `POST /api/chat` with `stream: false`, the
output model's JSON schema in `format`, `options` (temperature 0, num_ctx) and `think: false`.
Responses are validated with pydantic; on failure we retry once with the validation error appended.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from specproof.errors import ContractViolationError, LLMUnavailableError

T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class RawResult:
    text: str
    usage: Usage
    latency_ms: int


@dataclass
class ParsedResult(Generic[T]):
    obj: T
    usage: Usage
    model: str
    latency_ms: int
    validation_retries: int = 0
    raw_text: str = ""


@dataclass
class ChatRequest:
    """Provider-neutral request. `messages` are {'role': 'user'|'assistant', 'content': str}."""

    model: str
    system: str
    messages: list[dict[str, str]]
    schema: dict[str, Any]
    max_tokens: int = 4096
    params: dict[str, Any] = field(default_factory=dict)


def inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve `$ref`s into `$defs` so small-model grammar engines get a flat schema."""
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                merged = {k: v for k, v in node.items() if k != "$ref"}
                return walk({**defs[name], **merged})
            return {k: walk(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    out = walk(schema)
    assert isinstance(out, dict)
    return out


def strip_json_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t[3:]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()


class LLMProvider:
    """Base provider: `complete` returns raw JSON text; `parse` validates and repairs once."""

    name = "base"

    async def complete(self, req: ChatRequest) -> RawResult:  # pragma: no cover - abstract
        raise NotImplementedError

    async def parse(self, req: ChatRequest, output_model: type[T]) -> ParsedResult[T]:
        """Call the model, validate against `output_model`, retry once with the error."""
        raw = await self.complete(req)
        usage = Usage(raw.usage.input_tokens, raw.usage.output_tokens)
        latency = raw.latency_ms
        try:
            obj = output_model.model_validate_json(strip_json_fences(raw.text))
            return ParsedResult(obj, usage, req.model, latency, 0, raw.text)
        except ValidationError as exc:
            error = _short_error(exc)
        repair = ChatRequest(
            model=req.model,
            system=req.system,
            messages=[
                *req.messages,
                {"role": "assistant", "content": raw.text[:20000]},
                {
                    "role": "user",
                    "content": "Your JSON did not validate against the schema:\n"
                    f"{error}\nReturn the corrected JSON object only.",
                },
            ],
            schema=req.schema,
            max_tokens=req.max_tokens,
            params=req.params,
        )
        raw2 = await self.complete(repair)
        usage.input_tokens += raw2.usage.input_tokens
        usage.output_tokens += raw2.usage.output_tokens
        latency += raw2.latency_ms
        try:
            obj = output_model.model_validate_json(strip_json_fences(raw2.text))
        except ValidationError as exc:
            raise ContractViolationError(
                f"model output failed validation twice for {output_model.__name__}: "
                f"{_short_error(exc)}"
            ) from exc
        return ParsedResult(obj, usage, req.model, latency, 1, raw2.text)


def _short_error(exc: ValidationError) -> str:
    lines = [f"- {'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:12]]
    return "\n".join(lines) or str(exc)[:1000]


class _Retryable(Exception):
    pass


class OllamaProvider(LLMProvider):
    """Free local model through Ollama's native chat API."""

    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout_s: float = 600.0,
        think: bool | None = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.think = think
        self._transport = transport

    def _payload(self, req: ChatRequest) -> dict[str, Any]:
        options = {"temperature": 0, **req.params.get("options", {})}
        options.setdefault("num_predict", req.max_tokens)
        payload: dict[str, Any] = {
            "model": req.model,
            "stream": False,
            "format": inline_refs(req.schema),
            "options": options,
            "messages": [{"role": "system", "content": req.system}, *req.messages],
        }
        think = req.params.get("think", self.think)
        if think is not None:
            payload["think"] = think
        return payload

    async def complete(self, req: ChatRequest) -> RawResult:
        payload = self._payload(req)
        start = time.perf_counter()
        data: dict[str, Any] = {}
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_random_exponential(multiplier=1, max=20),
                retry=retry_if_exception_type(_Retryable),
                reraise=True,
            ):
                with attempt:
                    data = await self._post(payload)
        except _Retryable as exc:
            raise LLMUnavailableError(
                f"Ollama at {self.base_url} failed: {exc}. Start the Ollama app and check "
                f"`ollama list` shows {req.model}."
            ) from exc
        latency = int((time.perf_counter() - start) * 1000)
        text = str((data.get("message") or {}).get("content") or "")
        usage = Usage(int(data.get("prompt_eval_count") or 0), int(data.get("eval_count") or 0))
        return RawResult(text=text, usage=usage, latency_ms=latency)

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url, timeout=self.timeout_s, transport=self._transport
            ) as client:
                resp = await client.post("/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise _Retryable(f"{type(exc).__name__}: {exc}") from exc
        if resp.status_code >= 500 or resp.status_code == 429:
            raise _Retryable(f"HTTP {resp.status_code}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise LLMUnavailableError(f"Ollama HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            out = resp.json()
        except json.JSONDecodeError as exc:
            raise _Retryable("non-JSON response") from exc
        if not isinstance(out, dict):
            raise _Retryable("unexpected response shape")
        return out


class AnthropicProvider(LLMProvider):
    """Optional paid adapter (ADR-0007). Not used by default, in CI, or in the demo."""

    name = "anthropic"

    async def complete(self, req: ChatRequest) -> RawResult:
        raise LLMUnavailableError(
            "The Anthropic adapter is disabled in free mode (ADR-0007). "
            "Set SPECPROOF_PROVIDER=ollama to use the local model."
        )
