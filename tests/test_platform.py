"""M1 platform tests: errors, settings, store."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from specproof.config import Settings
from specproof.contracts import DocRole, ErrorInfo, LLMMode
from specproof.contracts.examples import example_compliance_report
from specproof.errors import (
    ERRORS_BY_CODE,
    BudgetExceededError,
    DocNotFoundError,
    InvalidInputError,
    LLMUnavailableError,
    SpecProofError,
)
from specproof.store import Store, atomic_write_text, read_jsonl, write_jsonl


def test_every_error_code_has_a_class() -> None:
    codes = set(ErrorInfo.model_fields["code"].annotation.__args__)  # type: ignore[union-attr]
    assert set(ERRORS_BY_CODE) == codes


def test_error_info_round_trip() -> None:
    err = BudgetExceededError("cap $5.00 reached")
    info = err.info()
    assert info.code == "E_BUDGET_EXCEEDED" and info.retryable is False
    assert LLMUnavailableError("down").info().retryable is True
    assert isinstance(err, SpecProofError)
    assert "E_BUDGET_EXCEEDED" in str(err)


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("SPECPROOF_DATA_DIR", "SPECPROOF_VAR_DIR", "SPECPROOF_LLM_MODE"):
        monkeypatch.delenv(var, raising=False)
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.var_dir == Path("var")
    assert s.raw_dir == Path("data/raw")
    assert s.store_dir == Path("var/store")
    assert s.llm_mode == LLMMode.AUTO


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPECPROOF_VAR_DIR", str(tmp_path))
    monkeypatch.setenv("SPECPROOF_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("SPECPROOF_LLM_MODE", "replay")
    monkeypatch.setenv("SPECPROOF_MCP_TOKEN", "t0ken")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.llm_mode == LLMMode.REPLAY
    assert s.raw_dir == tmp_path / "data" / "raw"
    assert s.mcp_token is not None and "t0ken" not in repr(s)


def test_store_documents_are_content_addressed(tmp_path: Path) -> None:
    store = Store(tmp_path)
    a = store.put_document(b"%PDF-1.4 one", "a.pdf", DocRole.SUBMITTAL, synthetic=True)
    b = store.put_document(b"%PDF-1.4 one", "copy.pdf", DocRole.SUBMITTAL)
    c = store.put_document(b"%PDF-1.4 two", "c.pdf", DocRole.SPEC)
    assert a.doc_id == b.doc_id != c.doc_id
    assert store.get_document(a.doc_id).synthetic is True  # merge keeps earlier metadata
    assert store.original_path(a.doc_id).read_bytes() == b"%PDF-1.4 one"
    assert [d.doc_id for d in store.list_documents(DocRole.SPEC)] == [c.doc_id]
    with pytest.raises(DocNotFoundError):
        store.get_document("doc_0000000000000000")
    with pytest.raises(InvalidInputError):
        store.put_document(b"", "empty.pdf", DocRole.OTHER)


def test_store_artifacts_round_trip(tmp_path: Path) -> None:
    store = Store(tmp_path)
    report = example_compliance_report()
    store.save("reports", report.report_id, report)
    assert store.exists("reports", report.report_id)
    assert store.load("reports", report.report_id, type(report)) == report
    assert store.list_ids("reports") == [report.report_id]
    with pytest.raises(InvalidInputError):
        store.save("reports", "../escape", report)
    with pytest.raises(InvalidInputError):
        store.save("nope", "x", report)
    with pytest.raises(DocNotFoundError):
        store.load("reports", "rpt_missing", type(report))


def test_jsonl_round_trip(tmp_path: Path) -> None:
    info = ErrorInfo(code="E_INTERNAL", message="x", retryable=False)
    path = tmp_path / "x.jsonl"
    assert write_jsonl(path, [info, info]) == 2
    assert read_jsonl(path, ErrorInfo) == [info, info]
    assert read_jsonl(tmp_path / "missing.jsonl", ErrorInfo) == []


def test_atomic_writes_under_threads(tmp_path: Path) -> None:
    path = tmp_path / "shared.json"

    def writer(n: int) -> None:
        for _ in range(20):
            atomic_write_text(path, str(n) * 1000)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    text = path.read_text()
    assert len(text) == 1000 and len(set(text)) == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_store_rejects_path_traversal(tmp_path: Path) -> None:
    store = Store(tmp_path)
    for bad in ("../../x", "doc_../../etc", "", "doc_ZZZZZZZZZZZZZZZZ"):
        with pytest.raises(InvalidInputError):
            store.get_document(bad)
    with pytest.raises(InvalidInputError):
        store.save_text("reports", "../x.html", "x")
    with pytest.raises(InvalidInputError):
        store.save_text("nope", "x.html", "x")
    assert store.save_text("reports", "rpt_1.html", "<p>").name == "rpt_1.html"


def test_store_metadata_keeps_first_registration(tmp_path: Path) -> None:
    store = Store(tmp_path)
    a = store.put_document(b"bytes", "a.pdf", DocRole.CATALOG, manufacturer="First")
    b = store.put_document(b"bytes", "b.PDF", DocRole.SPEC, manufacturer="Second", revision="R1")
    assert b.manufacturer == "First" and b.revision == "R1"
    assert b.file_name == "a.pdf" and b.role == DocRole.CATALOG
    assert len(list(store.document_dir(a.doc_id).glob("original.*"))) == 1
    with pytest.raises(InvalidInputError):
        store.put_document(b"bytes", "a.pdf", DocRole.SPEC, sha256="0" * 64)


def test_raw_dir_when_data_dir_is_raw(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPECPROOF_DATA_DIR", str(tmp_path / "raw"))
    assert Settings(_env_file=None).raw_dir == tmp_path / "raw"  # type: ignore[call-arg]


def test_settings_provider_is_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPECPROOF_PROVIDER", "Ollama")
    monkeypatch.setenv("SPECPROOF_LLM_MODE", "Replay")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.provider == "ollama"
    assert s.llm_mode.value == "replay"
