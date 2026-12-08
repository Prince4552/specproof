"""The one LLM gateway (CLAUDE.md rule 10): routing, record/replay, cost, budget, audit.

gw = LLMGateway.from_settings()
batch = await gw.parse("spec_extract", RequirementDraftBatch,
                       variables={...}, documents=[DocBlock(...)])
meta = gw.run_meta()
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from specproof.config import Settings, get_settings
from specproof.contracts import LLMMode, RunMeta
from specproof.errors import (
    ContractViolationError,
    InternalError,
    InvalidInputError,
    ReplayMissError,
    SpecProofError,
)
from specproof.llm.audit import AuditLog, AuditRecord, messages_digest, sha256_text
from specproof.llm.budget import BudgetGuard
from specproof.llm.cache import CacheEntry, LLMCache, cache_key
from specproof.llm.cost import RunMeter, call_cost, load_pricing
from specproof.llm.prompts import (
    CHARS_PER_TOKEN,
    DocBlock,
    estimate_tokens,
    load_prompt,
    render_documents,
)
from specproof.llm.provider import (
    AnthropicProvider,
    ChatRequest,
    LLMProvider,
    OllamaProvider,
    ParsedResult,
)
from specproof.llm.router import Route, Router

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger(__name__)


def provider_from_settings(settings: Settings) -> LLMProvider:
    if settings.provider == "anthropic":
        return AnthropicProvider()
    if settings.provider == "fake":
        from specproof.llm.fake import FakeLLM

        return FakeLLM()
    return OllamaProvider(settings.ollama_url, timeout_s=settings.llm_timeout_s)


class LLMGateway:
    """Per-run gateway. Create one per tool run; read `run_meta()` at the end."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        provider: LLMProvider | None = None,
        mode: LLMMode | None = None,
        cache: LLMCache | None = None,
        router: Router | None = None,
        pricing: dict[str, Any] | None = None,
        runs_dir: Path | None = None,
        meter: RunMeter | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or provider_from_settings(self.settings)
        self.mode = mode or self.settings.llm_mode
        self.cache = cache or LLMCache(self.settings.cache_dir)
        self.router = router or Router(self.settings)
        self.pricing = pricing if pricing is not None else load_pricing()
        self.budget = BudgetGuard(self.settings.max_usd_per_run)
        self.meter = meter or RunMeter(mode=self.mode)
        self.audit = AuditLog(runs_dir or self.settings.runs_dir, self.meter.run_id)
        self._sem = asyncio.Semaphore(self.settings.concurrency)
        self.cache_keys: list[str] = []

    @classmethod
    def from_settings(cls, **kwargs: Any) -> LLMGateway:
        return cls(get_settings(), **kwargs)

    @property
    def run_id(self) -> str:
        return self.meter.run_id

    def _route(self, role: str) -> Route:
        route = self.router.route(role)
        if route.provider != self.provider.name:
            model = getattr(self.provider, "model_name", f"{self.provider.name}-model")
            route = Route(role=role, provider=self.provider.name, model=model, params={})
        return route

    def build_request(
        self,
        prompt_name: str,
        output_model: type[BaseModel],
        *,
        variables: dict[str, Any] | None = None,
        documents: list[DocBlock] | None = None,
        role: str | None = None,
        max_tokens: int = 4096,
    ) -> tuple[ChatRequest, Route, str]:
        """Render the prompt and fit documents into the context window."""
        prompt = load_prompt(prompt_name)
        route = self._route(role or prompt.role)
        vars_ = dict(variables or {})
        if documents is not None and "documents" in vars_:
            raise InvalidInputError("pass documents as `documents` or in variables, not both")
        if documents is not None:
            sys0, user0 = prompt.render(**vars_, documents="")
            num_ctx = int(route.params.get("options", {}).get("num_ctx", self.settings.num_ctx))
            spare_tokens = num_ctx - max_tokens - estimate_tokens(sys0 + user0) - 64
            max_chars = max(2000, int(spare_tokens * CHARS_PER_TOKEN))
            rendered = render_documents(documents, max_chars=max_chars)
            shown = rendered.count("</document>")
            if shown < len(documents):
                self.meter.warn(
                    f"{prompt_name}: context limit, sent {shown} of {len(documents)} "
                    "document blocks"
                )
            vars_["documents"] = rendered
        system, user = prompt.render(**vars_)
        req = ChatRequest(
            model=route.model,
            system=system,
            messages=[{"role": "user", "content": user}],
            schema=output_model.model_json_schema(),
            max_tokens=max_tokens,
            params={**route.params, "_prompt": prompt_name},
        )
        return req, route, prompt.full_version

    async def parse(
        self,
        prompt_name: str,
        output_model: type[T],
        *,
        variables: dict[str, Any] | None = None,
        documents: list[DocBlock] | None = None,
        role: str | None = None,
        max_tokens: int = 4096,
    ) -> T:
        """Render, then replay or call the model, validate, record, meter and audit."""
        req, route, version = self.build_request(
            prompt_name,
            output_model,
            variables=variables,
            documents=documents,
            role=role,
            max_tokens=max_tokens,
        )
        key_params = {k: v for k, v in req.params.items() if k != "_prompt"}
        key = cache_key(
            provider=route.provider,
            model=route.model,
            prompt=prompt_name,
            prompt_version=version,
            system=req.system,
            messages=req.messages,
            schema=req.schema,
            params={**key_params, "max_tokens": max_tokens},
        )
        self.cache_keys.append(key)
        base = {
            "run_id": self.run_id,
            "role": route.role,
            "provider": route.provider,
            "model": route.model,
            "prompt": prompt_name,
            "prompt_version": version,
            "cache_key": key,
            "system_sha256": sha256_text(req.system),
            "messages_sha256": messages_digest(req.messages),
        }
        if self.mode in (LLMMode.REPLAY, LLMMode.AUTO):
            entry = self.cache.get(key)
            if entry is not None and entry.error is not None:
                if self.mode == LLMMode.REPLAY:
                    # Reproduce the recorded failure so code that reacts to it replays alike.
                    self.meter.record(
                        model=route.model,
                        prompt=prompt_name,
                        version=version,
                        input_tokens=entry.input_tokens,
                        output_tokens=entry.output_tokens,
                        cost=0.0,
                        latency_ms=0,
                        replay_hit=True,
                    )
                    self.audit.write(
                        AuditRecord(
                            **base,
                            input_tokens=entry.input_tokens,
                            output_tokens=entry.output_tokens,
                            cost_usd=0.0,
                            latency_ms=0,
                            replay_hit=True,
                            validation_retries=0,
                            error=ContractViolationError.code,
                        )
                    )
                    raise ContractViolationError(entry.error)
                entry = None  # AUTO: a recorded failure is retried live, never frozen in
            if entry is not None:
                try:
                    obj = output_model.model_validate_json(entry.output_json)
                except ValidationError as exc:
                    raise ContractViolationError(
                        f"cached output for {prompt_name} no longer matches "
                        f"{output_model.__name__}; re-record it"
                    ) from exc
                self.meter.record(
                    model=route.model,
                    prompt=prompt_name,
                    version=version,
                    input_tokens=entry.input_tokens,
                    output_tokens=entry.output_tokens,
                    cost=0.0,
                    latency_ms=0,
                    replay_hit=True,
                )
                self.audit.write(
                    AuditRecord(
                        **base,
                        input_tokens=entry.input_tokens,
                        output_tokens=entry.output_tokens,
                        cost_usd=0.0,
                        latency_ms=0,
                        replay_hit=True,
                        validation_retries=0,
                    )
                )
                return obj
            if self.mode == LLMMode.REPLAY:
                raise ReplayMissError(
                    f"no recorded response for prompt {prompt_name!r} v{version} "
                    f"(key {key[:16]}…). Record it with SPECPROOF_LLM_MODE=record."
                )
        projected = call_cost(
            self.pricing,
            route.provider,
            route.model,
            estimate_tokens(req.system + req.messages[0]["content"]),
            max_tokens,
        )
        self.budget.check(self.meter.cost_usd, projected)
        try:
            async with self._sem:
                result: ParsedResult[T] = await self.provider.parse(req, output_model)
        except Exception as exc:
            code = exc.code if isinstance(exc, SpecProofError) else InternalError.code
            self.audit.write(
                AuditRecord(
                    **base,
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    latency_ms=0,
                    replay_hit=False,
                    validation_retries=0,
                    error=code,
                )
            )
            if isinstance(exc, ContractViolationError) and self.mode in (
                LLMMode.RECORD,
                LLMMode.AUTO,
            ):
                self.cache.put(
                    CacheEntry(
                        key=key,
                        prompt=prompt_name,
                        prompt_version=version,
                        provider=route.provider,
                        model=route.model,
                        output_json="",
                        error=exc.message,
                    )
                )
            raise
        cost = call_cost(
            self.pricing,
            route.provider,
            route.model,
            result.usage.input_tokens,
            result.usage.output_tokens,
        )
        self.meter.record(
            model=result.model,
            prompt=prompt_name,
            version=version,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            cost=cost,
            latency_ms=result.latency_ms,
            replay_hit=False,
        )
        if self.mode in (LLMMode.RECORD, LLMMode.AUTO):
            self.cache.put(
                CacheEntry(
                    key=key,
                    prompt=prompt_name,
                    prompt_version=version,
                    provider=route.provider,
                    model=result.model,
                    output_json=result.obj.model_dump_json(),
                    input_tokens=result.usage.input_tokens,
                    output_tokens=result.usage.output_tokens,
                    latency_ms=result.latency_ms,
                )
            )
        self.audit.write(
            AuditRecord(
                **base,
                input_tokens=result.usage.input_tokens,
                output_tokens=result.usage.output_tokens,
                cost_usd=cost,
                latency_ms=result.latency_ms,
                replay_hit=False,
                validation_retries=result.validation_retries,
            )
        )
        log.info(
            "llm call %s model=%s tokens=%d/%d latency=%dms",
            prompt_name,
            result.model,
            result.usage.input_tokens,
            result.usage.output_tokens,
            result.latency_ms,
        )
        return result.obj

    def run_meta(self) -> RunMeta:
        return self.meter.to_run_meta()
