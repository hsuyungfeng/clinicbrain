"""AI 助理揭露：真實 uvicorn 伺服器 + 真實瀏覽器（不 mock API）。

紅旗問句同步回傳、不呼叫本機 LLM，可穩定驗證 cookie 生命週期。
"""

from __future__ import annotations

import socket
import threading
import time

import pytest
import uvicorn

from src.api.app import create_app
from src.api.config import config
from src.general.disclaimer import AI_DISCLOSURE_TEXT

RED_FLAG_QUERY = "我胸口好痛"
COOKIE = "cb_ai_disclosed"
DISCLOSURE_MARK = AI_DISCLOSURE_TEXT[:8]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def live_server(isolated_db_path, monkeypatch):
    monkeypatch.setattr(config, "db_path", isolated_db_path)
    monkeypatch.setattr(config, "cookie_secure", True)
    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("uvicorn 未能在時限內啟動")
        time.sleep(0.05)
    yield f"http://localhost:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def _ask(page, question: str):
    page.fill("#consultInput", question)
    page.click("#btnSubmit")
    page.wait_for_selector("#resultArea", state="visible")
    page.wait_for_function(
        "() => document.getElementById('resultMessage').textContent.length > 0"
    )


def _open(context, base_url):
    page = context.new_page()
    page.goto(f"{base_url}/admin/consult.html")
    page.wait_for_selector("#consultInput")
    return page


def test_live_first_interaction_discloses_then_hides(playwright_browser, live_server):
    context = playwright_browser.new_context()
    try:
        page = _open(context, live_server)
        _ask(page, RED_FLAG_QUERY)
        assert DISCLOSURE_MARK in page.inner_text("#resultDisclaimer")

        _ask(page, RED_FLAG_QUERY)
        assert DISCLOSURE_MARK not in page.inner_text("#resultDisclaimer")
        assert "【就醫提醒】" in page.inner_text("#resultDisclaimer")
    finally:
        context.close()


def test_live_cookie_is_httponly_secure_and_persists_across_reload(playwright_browser, live_server):
    context = playwright_browser.new_context()
    try:
        page = _open(context, live_server)
        _ask(page, RED_FLAG_QUERY)

        cookies = [c for c in context.cookies() if c["name"] == COOKIE]
        assert len(cookies) == 1
        assert cookies[0]["httpOnly"] is True
        assert cookies[0]["secure"] is True
        assert cookies[0]["value"] == "1"

        page.reload()
        page.wait_for_selector("#consultInput")
        _ask(page, RED_FLAG_QUERY)
        assert DISCLOSURE_MARK not in page.inner_text("#resultDisclaimer")
    finally:
        context.close()


def test_live_new_browser_context_discloses_again(playwright_browser, live_server):
    first = playwright_browser.new_context()
    try:
        _ask(_open(first, live_server), RED_FLAG_QUERY)
    finally:
        first.close()

    second = playwright_browser.new_context()
    try:
        page = _open(second, live_server)
        _ask(page, RED_FLAG_QUERY)
        assert DISCLOSURE_MARK in page.inner_text("#resultDisclaimer")
    finally:
        second.close()
