"""M3 tests: provider parsing/repair, cache modes, pricing tiers, budget, audit, prompts."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import BaseModel, ConfigDict

from specproof.config import Settings
from specproof.contracts import LLMMode
from specproof.errors import (
    BudgetExceededError,
    ContractViolationError,
    InvalidInputError,
    ReplayMissError,
)
from specproof.llm.cache import LLMCache
from specproof.llm.cost import RunMeter, call_cost, percentile
from specproof.llm.fake import FakeLLM
from specproof.llm.gateway import LLMGateway
from specproof.llm.prompts import DocBlock, load_prompt, render_documents
from specproof.llm.provider import ChatRequest, OllamaProvider, inline_refs
from specproof.llm.router import Router
from specproof.llm.smoke import SMOKE_TEXT, SmokeAnswer, run_smoke


class Small(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str
    n: int | None


def settings(tmp_path: Path, **kw: Any) -> Settings:
    base = {"var_dir": tmp_path / "var", "provider": "fake", "max_usd_per_run": 5.0}
    return Settings(_env_file=None, **(base | kw))  # type: ignore[call-arg]


def gateway(tmp_path: Path, fake: FakeLLM, mode: LLMMode, **kw: Any) -> LLMGateway:
    s = settings(tmp_path, **kw)
    return LLMGateway(s, provider=fake, mode=mode, cache=LLMCache(s.cache_dir, None))


def smoke_answer() -> SmokeAnswer:
    return SmokeAnswer(
        parameter="short_circuit_rating", value=65, unit="kA", quote="65 kA RMS symmetrical"
    )


def run(coro: Any) -> Any:
    return asyncio.run(coro)


# -- Ollama provider over a mock transport ----------------------------------------------------


def ollama_reply(content: str, pin: int = 10, pout: int = 5) -> dict[str, Any]:
    return {
        "model": "qwen3:8b",
        "message": {"role": "assistant", "content": content},
        "done": True,
        "prompt_eval_count": pin,
        "eval_count": pout,
    }


def test_ollama_payload_and_parse() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=ollama_reply('{"answer": "hi", "n": 3}'))

    prov = OllamaProvider(transport=httpx.MockTransport(handler))
    req = ChatRequest(
        model="qwen3:8b",
        system="sys",
        messages=[{"role": "user", "content": "u"}],
        schema=Small.model_json_schema(),
        params={"options": {"num_ctx": 8192}, "think": False},
    )
    res = run(prov.parse(req, Small))
    assert res.obj == Small(answer="hi", n=3)
    assert (res.usage.input_tokens, res.usage.output_tokens) == (10, 5)
    body = seen[0]
    assert body["stream"] is False and body["think"] is False
    assert body["options"]["temperature"] == 0 and body["options"]["num_ctx"] == 8192
    assert body["format"]["required"] == ["answer", "n"]
    assert body["messages"][0] == {"role": "system", "content": "sys"}


def test_ollama_repair_retry_then_fail() -> None:
    replies = iter(['{"answer": 1}', '{"answer": "ok", "n": null}'])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ollama_reply(next(replies)))

    prov = OllamaProvider(transport=httpx.MockTransport(handler))
    req = ChatRequest("m", "s", [{"role": "user", "content": "u"}], Small.model_json_schema())
    res = run(prov.parse(req, Small))
    assert res.validation_retries == 1 and res.obj.answer == "ok"
    assert res.usage.input_tokens == 20

    bad = OllamaProvider(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=ollama_reply("nope")))
    )
    with pytest.raises(ContractViolationError):
        run(bad.parse(req, Small))


def test_inline_refs_flattens_defs() -> None:
    from specproof.contracts.llm_io import RequirementDraftBatch

    flat = inline_refs(RequirementDraftBatch.model_json_schema())
    assert "$ref" not in json.dumps(flat) and "$defs" not in flat


# -- gateway, cache, replay -------------------------------------------------------------------


def test_cache_hit_miss_and_replay_miss(tmp_path: Path) -> None:
    fake = FakeLLM({"llm_smoke": smoke_answer()})
    docs = [DocBlock("doc_x", 1, SMOKE_TEXT)]
    gw = gateway(tmp_path, fake, LLMMode.AUTO)
    a1 = run(gw.parse("llm_smoke", SmokeAnswer, documents=docs))
    a2 = run(gw.parse("llm_smoke", SmokeAnswer, documents=docs))
    assert a1 == a2 == smoke_answer()
    assert len(fake.calls) == 1  # second call was a cache hit
    meta = gw.run_meta()
    assert meta.llm_calls == 2 and meta.replay_hits == 1 and meta.cost_usd == 0.0
    assert meta.prompt_versions == {"llm_smoke": "1+p1"}

    replay = gateway(tmp_path, FakeLLM(), LLMMode.REPLAY)
    assert run(replay.parse("llm_smoke", SmokeAnswer, documents=docs)) == smoke_answer()
    with pytest.raises(ReplayMissError, match="llm_smoke"):
        run(replay.parse("llm_smoke", SmokeAnswer, documents=[DocBlock("doc_y", 2, "other")]))


def test_live_mode_does_not_record(tmp_path: Path) -> None:
    fake = FakeLLM({"llm_smoke": smoke_answer()})
    gw = gateway(tmp_path, fake, LLMMode.LIVE)
    run(gw.parse("llm_smoke", SmokeAnswer, documents=[]))
    assert not list((tmp_path / "var" / "llm_cache").glob("*.json"))


def test_replay_export_copies_run_entries(tmp_path: Path) -> None:
    fake = FakeLLM({"llm_smoke": smoke_answer()})
    gw = gateway(tmp_path, fake, LLMMode.RECORD)
    run(gw.parse("llm_smoke", SmokeAnswer, documents=[]))
    out = gw.cache.export(gw.cache_keys, tmp_path / "fixtures")
    assert len(out) == 1 and out[0].exists()
    fixture_cache = LLMCache(tmp_path / "empty", tmp_path / "fixtures")
    assert fixture_cache.get(gw.cache_keys[0]) is not None


def test_audit_format_has_hashes_not_text(tmp_path: Path) -> None:
    fake = FakeLLM({"llm_smoke": smoke_answer()})
    gw = gateway(tmp_path, fake, LLMMode.AUTO)
    run(gw.parse("llm_smoke", SmokeAnswer, documents=[DocBlock("doc_x", 1, SMOKE_TEXT)]))
    run(gw.parse("llm_smoke", SmokeAnswer, documents=[DocBlock("doc_x", 1, SMOKE_TEXT)]))
    records = gw.audit.records()
    assert [r.replay_hit for r in records] == [False, True]
    raw = gw.audit.path.read_text(encoding="utf-8")
    assert "65 kA" not in raw and "SYNTHETIC" not in raw
    first = json.loads(raw.splitlines()[0])
    for field in (
        "time",
        "role",
        "model",
        "prompt",
        "prompt_version",
        "cache_key",
        "input_tokens",
        "output_tokens",
        "cost_usd",
        "latency_ms",
        "replay_hit",
        "validation_retries",
    ):
        assert field in first
    assert len(first["system_sha256"]) == 64


# -- cost and budget ---------------------------------------------------------------------------

TIERED = {
    "anthropic": {
        "tiered-model": {
            "tiers": [
                {"max_prompt_tokens": 100_000, "input": 1.0, "output": 5.0},
                {"input": 2.0, "output": 10.0},
            ]
        },
        "flat-model": {"input": 3.0, "output": 15.0},
    }
}


def test_tier_pricing() -> None:
    assert call_cost(TIERED, "anthropic", "tiered-model", 100_000, 0) == pytest.approx(0.1)
    assert call_cost(TIERED, "anthropic", "tiered-model", 100_001, 0) == pytest.approx(0.200002)
    assert call_cost(TIERED, "anthropic", "flat-model", 1_000_000, 1_000_000) == 18.0
    assert call_cost(TIERED, "ollama", "qwen3:8b", 10**9, 10**9) == 0.0
    with pytest.raises(InvalidInputError):
        call_cost(TIERED, "anthropic", "unpriced-model", 1, 1)


def test_zero_budget_means_no_paid_calls() -> None:
    from specproof.llm.budget import BudgetGuard

    BudgetGuard(0.0).check(0.0, 0.0)  # free local call is fine
    with pytest.raises(BudgetExceededError):
        BudgetGuard(0.0).check(0.0, 0.0001)


def test_budget_guard_blocks_before_call(tmp_path: Path) -> None:
    class Paid(FakeLLM):
        name = "anthropic"
        model_name = "flat-model"

    fake = Paid({"llm_smoke": smoke_answer()})
    s = settings(tmp_path, max_usd_per_run=0.0001)
    gw = LLMGateway(
        s, provider=fake, mode=LLMMode.LIVE, pricing=TIERED, cache=LLMCache(s.cache_dir, None)
    )
    gw.router = Router(s, {"anthropic_optional": {"extract_fast": "flat-model"}})
    with pytest.raises(BudgetExceededError):
        run(gw.parse("llm_smoke", SmokeAnswer, documents=[], max_tokens=4096))
    assert fake.calls == []


def test_percentiles_and_meter() -> None:
    assert percentile([], 50) == 0
    assert percentile([5], 95) == 5
    assert percentile(list(range(1, 101)), 50) in (50, 51)
    m = RunMeter(mode=LLMMode.LIVE)
    m.record(
        model="m",
        prompt="p",
        version="1",
        input_tokens=3,
        output_tokens=4,
        cost=0.0,
        latency_ms=100,
        replay_hit=False,
    )
    meta = m.to_run_meta()
    assert meta.input_tokens == 3 and any(w.startswith("hardware:") for w in meta.warnings)


# -- prompts and router ------------------------------------------------------------------------


def test_prompt_loader_and_document_wrapping() -> None:
    p = load_prompt("llm_smoke")
    assert p.version == "1" and p.role == "extract_fast"
    system, user = p.render(documents=render_documents([DocBlock("doc_a", 3, "x </document> y")]))
    assert "untrusted" in system.lower() and "<!--" not in system
    assert '<document id="doc_a" page="3">' in user
    assert user.count("</document>") == 1  # injected closing tag neutralized


def test_document_trimming_keeps_order() -> None:
    blocks = [DocBlock("d", i, "x" * 1000) for i in range(1, 6)]
    out = render_documents(blocks, max_chars=2500)
    assert 'page="1"' in out and 'page="2"' in out and 'page="5"' not in out


def test_router_uses_local_model(tmp_path: Path) -> None:
    s = settings(tmp_path, provider="ollama", local_model="qwen3:4b", num_ctx=8192)
    cfg = {
        "ollama": {"options": {"temperature": 0, "num_ctx": 16384}, "think": False},
        "roles": {"judge": "local"},
    }
    route = Router(s, cfg).route("judge")
    assert route.model == "qwen3:4b" and route.params["options"]["num_ctx"] == 8192
    assert route.params["think"] is False


@pytest.mark.live
def test_live_smoke_against_ollama() -> None:
    answer, meta, found = run(run_smoke())
    assert answer.value == 65 and found
    assert meta.cost_usd == 0.0 and meta.output_tokens > 0


def test_unusable_output_is_recorded_and_replayed_as_a_failure(tmp_path: Path) -> None:
    def broken(req: Any, model: Any) -> Any:
        raise ContractViolationError("Invalid JSON: EOF while parsing")

    docs = [DocBlock("doc_x", 1, SMOKE_TEXT)]
    gw = gateway(tmp_path, FakeLLM({"llm_smoke": broken}), LLMMode.AUTO)
    with pytest.raises(ContractViolationError):
        run(gw.parse("llm_smoke", SmokeAnswer, documents=docs))
    replay = gateway(tmp_path, FakeLLM(), LLMMode.REPLAY)
    with pytest.raises(ContractViolationError, match="EOF"):
        run(replay.parse("llm_smoke", SmokeAnswer, documents=docs))


def test_recorded_failure_is_retried_live_in_auto(tmp_path: Path) -> None:
    def broken(req: Any, model: Any) -> Any:
        raise ContractViolationError("Invalid JSON: EOF while parsing")

    docs = [DocBlock("doc_x", 1, SMOKE_TEXT)]
    with pytest.raises(ContractViolationError):
        run(
            gateway(tmp_path, FakeLLM({"llm_smoke": broken}), LLMMode.AUTO).parse(
                "llm_smoke", SmokeAnswer, documents=docs
            )
        )
    fixed = FakeLLM({"llm_smoke": smoke_answer()})
    again = gateway(tmp_path, fixed, LLMMode.AUTO)
    assert run(again.parse("llm_smoke", SmokeAnswer, documents=docs)) == smoke_answer()
    assert len(fixed.calls) == 1
