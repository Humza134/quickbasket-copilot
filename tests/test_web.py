"""Offline checks for the customer web entry point and its trust boundary."""

import re
from pathlib import Path

import pytest

from tests.test_api import Rig, client_for, denied, rig as rig


def test_W8_a_root_html(rig: Rig) -> None:
    with client_for(rig) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        for label in ("Customer ID", "Last 4", "/static/style.css", "/static/app.js"):
            assert label in page.text


def test_W8_a_static_assets(rig: Rig) -> None:
    with client_for(rig) as client:
        for name, kind in (("style.css", "css"), ("app.js", "javascript")):
            asset = client.get("/static/" + name)
            assert asset.status_code == 200
            assert kind in asset.headers["content-type"]
            assert asset.content.strip()


def test_W8_a_route_isolation(rig: Rig) -> None:
    with client_for(rig) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        for path in ("missing.css", ".env", "copilot/api.py"):
            assert client.get("/static/" + path).status_code == 404


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer invalid"}])
def test_W7_c_protected_routes(rig: Rig, headers: dict[str, str]) -> None:
    with client_for(rig) as client:
        denied(client, headers)


def test_W8_a_no_secrets() -> None:
    web = Path(__file__).resolve().parents[1] / "web"
    assert (web / "index.html").is_file()
    forbidden = re.compile(
        r"AIza|gemini|pinecone|api[_-]?key|secret|private key|sk-[a-z0-9]{16,}|"
        r"Bearer\s+[a-z0-9._-]{12,}|https?://", re.I
    )
    for file in web.rglob("*"):
        if file.is_file():
            assert file.suffix in {".html", ".css", ".js"}
            if forbidden.search(file.read_text(encoding="utf-8")):
                pytest.fail(f"Review sensitive or external content in {file.name}")
