"""fetch-data without network: httpx is mocked with a MockTransport."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from specproof import data_sources
from specproof.cli import app
from specproof.data_sources import ManifestEntry, Source, fetch_one

PDF = b"%PDF-1.4 fake body"


def _client() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "blocked.example":
            return httpx.Response(403, headers={"content-type": "text/html"}, content=b"<html>")
        if request.url.host == "html.example":
            return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html>")
        return httpx.Response(200, headers={"content-type": "application/pdf"}, content=PDF)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _src(
    id_: str, url: str | None, fallbacks: list[str] | None = None, manual: bool = False
) -> Source:
    return Source(
        id=id_,
        role="spec",
        title="t",
        filename=f"{id_}.pdf",
        url=url,
        fallback_urls=fallbacks or [],
        manual=manual,
    )


def test_fetch_one_ok_fallback_failed_manual(tmp_path: Path) -> None:
    with _client() as client:
        ok = fetch_one(_src("A", "https://ok.example/a"), tmp_path, client)
        assert ok.status == "OK" and ok.bytes == len(PDF) and (tmp_path / "A.pdf").exists()
        again = fetch_one(_src("A", "https://ok.example/a"), tmp_path, client)
        assert again.status == "OK" and again.detail == "already present"
        fb = fetch_one(
            _src("B", "https://blocked.example/b", ["https://ok.example/b"]), tmp_path, client
        )
        assert fb.status == "OK" and fb.url == "https://ok.example/b"
        bad = fetch_one(
            _src("C", "https://blocked.example/c", ["https://html.example/c"]), tmp_path, client
        )
        assert bad.status == "FAILED" and "403" in bad.detail and bad.sha256 is None
        assert not (tmp_path / "C.pdf").exists()
        man = fetch_one(_src("D", None, manual=True), tmp_path, client)
        assert man.status == "MANUAL_NEEDED"


def test_fetch_data_cli_prints_table(monkeypatch: pytest.MonkeyPatch) -> None:
    entries = {
        "A": ManifestEntry(
            id="A",
            url="u",
            filename="a.pdf",
            sha256="0" * 64,
            bytes=10,
            retrieved_at="t",
            status="OK",
        ),
        "B": ManifestEntry(
            id="B",
            url="u",
            filename="b.pdf",
            sha256=None,
            bytes=None,
            retrieved_at=None,
            status="FAILED",
            detail="HTTP 403",
        ),
    }
    seen: dict[str, object] = {}

    def fake_fetch_all(settings: object, only: list[str] | None = None) -> dict[str, ManifestEntry]:
        seen["only"] = only
        return entries

    monkeypatch.setattr(data_sources, "fetch_all", fake_fetch_all)
    res = CliRunner().invoke(app, ["fetch-data", "--only", "A", "--only", "B"])
    assert res.exit_code == 0, res.output
    assert seen["only"] == ["A", "B"]
    assert "OK" in res.output and "FAILED" in res.output and "HTTP 403" in res.output
    monkeypatch.setattr(data_sources, "register_manual", lambda settings: entries)
    res = CliRunner().invoke(app, ["register-manual"])
    assert res.exit_code == 0 and "FAILED=1" in res.output
