"""AI 助理揭露前端 E2E：sessionStorage 旗標控制首次互動揭露（真實瀏覽器）。"""

from __future__ import annotations

import functools
import http.server
import json
import threading
from pathlib import Path

import pytest

from src.general.disclaimer import AI_DISCLOSURE_TEXT

STATIC_DIR = Path(__file__).resolve().parent.parent / "src" / "web" / "static"
DISCLOSURE_MARK = AI_DISCLOSURE_TEXT[:8]
COOKIE_NAME = "cb_ai_disclosed"


class _StaticHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        mapping = {
            "/admin/consult.html": ("consult.html", "text/html; charset=utf-8"),
            "/admin/consult.js": ("consult.js", "application/javascript; charset=utf-8"),
            "/admin/visual_engine.js": ("visual_engine.js", "application/javascript; charset=utf-8"),
        }
        path_only = self.path.split("?")[0]
        if path_only not in mapping:
            self.send_response(404)
            self.end_headers()
            return
        name, ctype = mapping[path_only]
        content = (STATIC_DIR / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def static_base_url():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StaticHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _mock_consult_api(route, request_log: list[dict]):
    """模擬伺服器行為：僅在 ai_disclosure_shown=False 時附上 ai_disclosure。"""
    cookie_present = COOKIE_NAME in (route.request.headers.get("cookie") or "")
    request_log.append({"cookie_present": cookie_present})
    payload = {
        "status": "no_match",
        "message": "目前資料庫沒有與您問題直接相關的一般衛教資料。",
        "label": None,
        "disclaimer": "【免責宣告】測試用免責聲明。",
        "booking_url": "https://doctor-toolbox.com/",
        "visual": None,
        "videos": None,
        "followup_chips": [],
    }
    headers = {"content-type": "application/json"}
    if not cookie_present:
        payload["ai_disclosure"] = AI_DISCLOSURE_TEXT
        headers["set-cookie"] = f"{COOKIE_NAME}=1; Path=/; HttpOnly; SameSite=Lax"
    route.fulfill(status=200, headers=headers, body=json.dumps(payload))


def _ask(page, question: str):
    page.fill("#consultInput", question)
    page.click("#btnSubmit")
    page.wait_for_selector("#resultArea", state="visible")
    page.wait_for_function(
        "() => document.getElementById('resultMessage').textContent.length > 0"
    )


@pytest.fixture
def consult_page(playwright_browser, static_base_url):
    context = playwright_browser.new_context(viewport={"width": 900, "height": 900})
    page = context.new_page()
    request_log: list[dict] = []
    page.route(
        "**/api/v1/general/consult/jobs",
        functools.partial(_mock_consult_api, request_log=request_log),
    )
    page.goto(f"{static_base_url}/admin/consult.html")
    yield page, request_log
    context.close()


def test_first_interaction_shows_disclosure_then_hides_in_same_tab(consult_page):
    page, log = consult_page

    _ask(page, "測試問題一")
    assert log[-1]["cookie_present"] is False
    assert DISCLOSURE_MARK in page.inner_text("#resultDisclaimer")

    _ask(page, "測試問題二")
    assert log[-1]["cookie_present"] is True
    assert DISCLOSURE_MARK not in page.inner_text("#resultDisclaimer")
    assert "【免責宣告】" in page.inner_text("#resultDisclaimer")


def test_disclosure_flag_survives_reload_in_same_tab(consult_page):
    page, log = consult_page

    _ask(page, "測試問題一")
    page.reload()
    page.wait_for_selector("#consultInput")

    _ask(page, "重新整理後問題")
    assert log[-1]["cookie_present"] is True
    assert DISCLOSURE_MARK not in page.inner_text("#resultDisclaimer")


def test_new_browser_context_shows_disclosure_again(playwright_browser, static_base_url):
    context = playwright_browser.new_context(viewport={"width": 900, "height": 900})
    try:
        page = context.new_page()
        log: list[dict] = []
        page.route(
            "**/api/v1/general/consult/jobs",
            functools.partial(_mock_consult_api, request_log=log),
        )
        page.goto(f"{static_base_url}/admin/consult.html")
        _ask(page, "第一次")
        assert DISCLOSURE_MARK in page.inner_text("#resultDisclaimer")
    finally:
        context.close()

    fresh = playwright_browser.new_context(viewport={"width": 900, "height": 900})
    try:
        page = fresh.new_page()
        log2: list[dict] = []
        page.route(
            "**/api/v1/general/consult/jobs",
            functools.partial(_mock_consult_api, request_log=log2),
        )
        page.goto(f"{static_base_url}/admin/consult.html")
        _ask(page, "新視窗第一次")
        assert log2[-1]["cookie_present"] is False
        assert DISCLOSURE_MARK in page.inner_text("#resultDisclaimer")
    finally:
        fresh.close()
