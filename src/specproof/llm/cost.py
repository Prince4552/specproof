"""Cost meter. Local Ollama calls cost $0; prices for optional paid models come from
`config/pricing.yaml` (USD per million tokens, optionally tiered by prompt length)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from specproof.config import REPO_ROOT
from specproof.contracts import LLMMode, RunMeta
from specproof.contracts.ids import run_id as new_run_id
from specproof.errors import InvalidInputError

PRICING_YAML = REPO_ROOT / "config" / "pricing.yaml"


def load_pricing(path: Path = PRICING_YAML) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def call_cost(
    pricing: dict[str, Any], provider: str, model: str, input_tokens: int, output_tokens: int
) -> float:
    """USD for one call. Local and fake providers are free.

    A model entry is `{input, output}` per million tokens, or has `tiers`: a list of
    `{max_prompt_tokens, input, output}` checked in order (the last tier may omit the max).
    """
    if provider in ("ollama", "fake"):
        return 0.0
    entry = (pricing.get(provider) or {}).get(model)
    if not entry:
        raise InvalidInputError(
            f"no price for {provider}/{model} in config/pricing.yaml; "
            "refusing an unmetered paid call"
        )
    rates = entry
    for tier in entry.get("tiers", []) or []:
        limit = tier.get("max_prompt_tokens")
        if limit is None or input_tokens <= int(limit):
            rates = tier
            break
    cost = input_tokens * float(rates.get("input", 0)) + output_tokens * float(
        rates.get("output", 0)
    )
    return round(cost / 1_000_000, 6)


def percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    if len(values) == 1:
        return values[0]
    qs = statistics.quantiles(sorted(values), n=100, method="inclusive")
    return int(qs[max(0, min(98, int(pct) - 1))])


@dataclass
class RunMeter:
    """Accumulates calls for one run and produces `RunMeta`."""

    mode: LLMMode
    run_id: str = field(default_factory=new_run_id)
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    models: set[str] = field(default_factory=set)
    llm_calls: int = 0
    live_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    replay_hits: int = 0
    cost_usd: float = 0.0
    prompt_versions: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    latencies_ms: list[int] = field(default_factory=list)

    def record(
        self,
        *,
        model: str,
        prompt: str,
        version: str,
        input_tokens: int,
        output_tokens: int,
        cost: float,
        latency_ms: int,
        replay_hit: bool,
    ) -> None:
        self.models.add(model)
        self.llm_calls += 1
        self.prompt_versions[prompt] = version
        if replay_hit:
            self.replay_hits += 1
        else:
            self.live_calls += 1
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens
            self.cost_usd = round(self.cost_usd + cost, 6)
            self.latencies_ms.append(latency_ms)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def to_run_meta(self, *, include_hardware: bool = True) -> RunMeta:
        duration = int((datetime.now(UTC) - self.started_at).total_seconds() * 1000)
        warnings = list(self.warnings)
        if include_hardware and self.live_calls:
            from specproof.llm.hardware import hardware_summary

            hw = f"hardware: {hardware_summary()}"
            if hw not in warnings:
                warnings.append(hw)
            warnings.append(
                f"llm latency p50={percentile(self.latencies_ms, 50)} ms "
                f"p95={percentile(self.latencies_ms, 95)} ms over {self.live_calls} live calls"
            )
        return RunMeta(
            run_id=self.run_id,
            started_at=self.started_at,
            duration_ms=max(0, duration),
            mode=self.mode,
            models=sorted(self.models),
            llm_calls=self.llm_calls,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            replay_hits=self.replay_hits,
            cost_usd=self.cost_usd,
            prompt_versions=dict(sorted(self.prompt_versions.items())),
            warnings=warnings,
        )
