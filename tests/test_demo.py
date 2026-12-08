"""`specproof demo`: stub path (no smoke set, no lanes) and the full story with fake pipelines."""

from __future__ import annotations

import asyncio
import sys
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from specproof.config import reset_settings
from specproof.contracts import ProjectContext, Verdict
from specproof.contracts import examples as ex
from specproof.demo import run_demo
from specproof.errors import ReplayMissError
from specproof.store import Store
from specproof.synth.labels import CaseLabels, ItemLabel, save_case


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SPECPROOF_VAR_DIR", str(tmp_path / "var"))
    monkeypatch.setenv("SPECPROOF_LLM_MODE", "auto")
    reset_settings()
    yield
    reset_settings()


def _pdf(path: Path, text: str) -> None:
    from reportlab.pdfgen import canvas

    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path))
    c.drawString(72, 700, text)
    c.save()


def test_demo_without_smoke_set_uses_examples_and_says_so(tmp_path: Path) -> None:
    out = tmp_path / "demo"
    res = asyncio.run(
        run_demo(out, replay=True, store=Store(tmp_path / "s"), smoke_dir=tmp_path / "none")
    )
    names = {p.name for p in res.files}
    assert names == {
        "requirements.md",
        "report.html",
        "report.md",
        "transmittal.md",
        "backcheck.md",
    }
    assert any("Smoke set not found" in n for n in res.notes)
    assert any("find_equivalents" in n for n in res.notes)
    assert res.stubbed and res.cost_usd == 0 and res.llm_calls == 0
    assert "Stub result" in (out / "report.html").read_text(encoding="utf-8")


def _smoke(tmp_path: Path) -> Path:
    smoke = tmp_path / "smoke"
    _pdf(smoke / "mini_spec.pdf", "Switchgear shall be rated 100 kA.")
    rs = ex.example_requirement_set()
    (smoke / "requirements.gold.json").write_text(rs.model_dump_json(), encoding="utf-8")
    ctx = ProjectContext(project_id="alpha")
    for cid, prior in (("c01_r0", None), ("c01_r1", "c01_r0")):
        _pdf(smoke / "cases" / cid / "submittal.pdf", f"{cid} withstand 65 kA")
        save_case(
            smoke / "cases" / cid,
            CaseLabels(
                case_id=cid,
                set="smoke",
                spec_section="26 23 00",
                reqset_path="eval/datasets/smoke/requirements.gold.json",
                project_context=ctx,
                prior_case=prior,
                labels={rs.requirements[0].req_id: ItemLabel(verdict=Verdict.DEVIATES)},
            ),
        )
    return smoke


def _install(monkeypatch: pytest.MonkeyPatch, name: str, **attrs: Any) -> None:
    parent = name.rpartition(".")[0]
    monkeypatch.setitem(sys.modules, parent, types.ModuleType(parent))
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    monkeypatch.setitem(sys.modules, name, mod)


def test_demo_full_story_with_fake_pipelines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    async def fake_extract(spec_path: Path, **kw: Any) -> Any:
        return ex.example_requirement_set()

    async def fake_check(reqset: Any, path: Path, **kw: Any) -> Any:
        seen.append(path.parent.name)
        rid = f"rpt_{len(seen):016d}"
        return ex.example_compliance_report().model_copy(update={"report_id": rid})

    def fake_backcheck(prior: Any, current: Any) -> Any:
        return ex.example_backcheck_report().model_copy(
            update={"prior_report_id": prior.report_id, "new_report_id": current.report_id}
        )

    _install(monkeypatch, "specproof.spec_reader.pipeline", extract_requirements=fake_extract)
    _install(monkeypatch, "specproof.check.pipeline", check_submittal=fake_check)
    _install(monkeypatch, "specproof.backcheck.pipeline", backcheck=fake_backcheck)
    res = asyncio.run(
        run_demo(
            tmp_path / "out", replay=True, store=Store(tmp_path / "s"), smoke_dir=_smoke(tmp_path)
        )
    )
    assert seen == ["c01_r0", "c01_r1"]
    assert res.backcheck is not None
    assert res.backcheck.prior_report_id == "rpt_0000000000000001"
    assert res.backcheck.new_report_id == "rpt_0000000000000002"
    assert not res.stubbed
    assert any("gold smoke requirement set" in n for n in res.notes)
    assert (tmp_path / "out" / "backcheck.md").exists()


def test_demo_replay_miss_fails_loudly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def miss(*a: Any, **kw: Any) -> Any:
        raise ReplayMissError("no recorded answer for spec_reader.extract")

    _install(monkeypatch, "specproof.spec_reader.pipeline", extract_requirements=miss)
    with pytest.raises(ReplayMissError):
        asyncio.run(
            run_demo(
                tmp_path / "out",
                replay=True,
                store=Store(tmp_path / "s"),
                smoke_dir=_smoke(tmp_path),
            )
        )
