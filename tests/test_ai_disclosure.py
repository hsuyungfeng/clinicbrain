"""AI 助理揭露：以伺服器端 cookie 控制，僅於瀏覽器工作階段首次收到回應時回傳。"""

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.config import config
from src.general.disclaimer import (
    AI_DISCLOSURE_TEXT,
    DISCLAIMER_TEXT,
    RED_FLAG_DISCLAIMER_TEXT,
)

RED_FLAG_QUERY = "我胸口好痛"
COOKIE = "cb_ai_disclosed"


@pytest.fixture
def ai_api_client(isolated_db_path, monkeypatch):
    monkeypatch.setattr(config, "db_path", isolated_db_path)
    monkeypatch.setattr(config, "cookie_secure", False)
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_secure_flag_emitted_when_enabled(isolated_db_path, monkeypatch):
    """cookie_secure 為 True 時揭露 cookie 帶 Secure 旗標。"""
    monkeypatch.setattr(config, "db_path", isolated_db_path)
    monkeypatch.setattr(config, "cookie_secure", True)
    with TestClient(create_app()) as client:
        resp = client.post("/api/v1/general/query", json={"query": RED_FLAG_QUERY})
    assert "secure" in resp.headers.get("set-cookie", "").lower()


def test_disclosure_not_embedded_in_disclaimers():
    """揭露為獨立欄位，不混入法定免責聲明常數。"""
    assert AI_DISCLOSURE_TEXT not in DISCLAIMER_TEXT
    assert AI_DISCLOSURE_TEXT not in RED_FLAG_DISCLAIMER_TEXT


def test_disclosure_states_not_human():
    """揭露文字需明示並非真人醫師或護理人員。"""
    assert "AI" in AI_DISCLOSURE_TEXT
    assert "並非真人醫師" in AI_DISCLOSURE_TEXT


def test_disclosure_has_no_price_digits():
    """揭露文字不得含價格數字（AGENTS.md §3 價格屏蔽規則）。"""
    assert not any(ch.isdigit() for ch in AI_DISCLOSURE_TEXT)


def _assert_marks_cookie(resp):
    set_cookie = resp.headers.get("set-cookie", "")
    assert f"{COOKIE}=1" in set_cookie
    assert "httponly" in set_cookie.lower()


def test_query_first_interaction_sets_cookie_and_discloses(ai_api_client):
    """/general/query：首次回應附揭露並設定 HttpOnly cookie。"""
    resp = ai_api_client.post("/api/v1/general/query", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    assert resp.json()["ai_disclosure"] == AI_DISCLOSURE_TEXT
    _assert_marks_cookie(resp)


def test_query_subsequent_interaction_omits_disclosure(ai_api_client):
    """/general/query：攜帶 cookie 的後續請求不附揭露。"""
    ai_api_client.post("/api/v1/general/query", json={"query": RED_FLAG_QUERY})
    resp = ai_api_client.post("/api/v1/general/query", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    assert resp.json().get("ai_disclosure") is None


def test_consult_first_interaction_sets_cookie_and_discloses(ai_api_client):
    """/general/consult：紅旗回應於首次互動附揭露並設定 cookie（紅旗分支不呼叫模型）。"""
    resp = ai_api_client.post("/api/v1/general/consult", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    assert resp.json()["ai_disclosure"] == AI_DISCLOSURE_TEXT
    _assert_marks_cookie(resp)


def test_consult_subsequent_interaction_omits_disclosure(ai_api_client):
    """/general/consult：攜帶 cookie 的後續請求不附揭露。"""
    ai_api_client.post("/api/v1/general/consult", json={"query": RED_FLAG_QUERY})
    resp = ai_api_client.post("/api/v1/general/consult", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    assert "ai_disclosure" not in resp.json()


def test_jobs_first_red_flag_sets_cookie_and_discloses(ai_api_client):
    """/general/consult/jobs：紅旗同步回應於首次互動附揭露並設定 cookie。"""
    resp = ai_api_client.post("/api/v1/general/consult/jobs", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    assert resp.json()["ai_disclosure"] == AI_DISCLOSURE_TEXT
    _assert_marks_cookie(resp)


def test_jobs_subsequent_red_flag_omits_disclosure_keeps_legal_disclaimer(ai_api_client):
    """/general/consult/jobs：攜帶 cookie 時紅旗回應不附揭露，但仍保留法定免責。"""
    ai_api_client.post("/api/v1/general/consult/jobs", json={"query": RED_FLAG_QUERY})
    resp = ai_api_client.post("/api/v1/general/consult/jobs", json={"query": RED_FLAG_QUERY})
    assert resp.status_code == 200
    body = resp.json()
    assert "ai_disclosure" not in body
    assert body["disclaimer"] == RED_FLAG_DISCLAIMER_TEXT


def test_jobs_result_delivers_disclosure_and_sets_cookie(ai_api_client, monkeypatch):
    """/general/consult/jobs 輪詢結果帶揭露時才設定 cookie（揭露於輪詢時送達）。"""
    result = {
        "status": "no_match",
        "message": "x",
        "disclaimer": DISCLAIMER_TEXT,
        "label": None,
        "booking_url": "https://doctor-toolbox.com/",
        "ai_disclosure": AI_DISCLOSURE_TEXT,
    }
    monkeypatch.setattr("src.api.routes.general.get_job_result", lambda job_id: result)
    resp = ai_api_client.get("/api/v1/general/consult/jobs/some-job")
    assert resp.status_code == 200
    assert resp.json()["ai_disclosure"] == AI_DISCLOSURE_TEXT
    _assert_marks_cookie(resp)


def test_jobs_result_without_disclosure_does_not_set_cookie(ai_api_client, monkeypatch):
    """輪詢結果未附揭露（已送達過）時不得改寫 cookie。"""
    result = {
        "status": "no_match",
        "message": "x",
        "disclaimer": DISCLAIMER_TEXT,
        "label": None,
        "booking_url": "https://doctor-toolbox.com/",
    }
    monkeypatch.setattr("src.api.routes.general.get_job_result", lambda job_id: result)
    resp = ai_api_client.get("/api/v1/general/consult/jobs/some-job")
    assert resp.status_code == 200
    assert COOKIE not in resp.headers.get("set-cookie", "")
