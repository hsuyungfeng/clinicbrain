from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from src.scraper.official_edu import (
    DAILY_SEARCH_LIMIT,
    is_allowed_gov_url,
    is_robots_allowed,
    record_search_usage,
    run_official_edu_pilot,
    search_gov_urls,
)


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def test_is_allowed_gov_url() -> None:
    assert is_allowed_gov_url("https://www.mohw.gov.tw/cp-16-1.html") is True
    assert is_allowed_gov_url("http://www.cdc.gov.tw/Disease") is True
    assert is_allowed_gov_url("https://example.com/health") is False
    assert is_allowed_gov_url("ftp://www.mohw.gov.tw/file") is False
    assert is_allowed_gov_url("") is False


def test_is_robots_allowed_respects_disallow() -> None:
    robots_txt = "User-agent: *\nDisallow: /private/\n"
    assert is_robots_allowed("https://www.mohw.gov.tw/public/1", fetcher=lambda _: robots_txt) is True
    assert is_robots_allowed("https://www.mohw.gov.tw/private/1", fetcher=lambda _: robots_txt) is False


def test_search_gov_urls_and_daily_limit() -> None:
    conn = _init_memory_db()
    urls = search_gov_urls(
        conn,
        "急性上呼吸道感染 衛福部",
        search_fn=lambda _: [
            "https://www.mohw.gov.tw/cp-16-1.html",
            "https://med.example.com/cold",
        ],
    )
    assert urls == ["https://www.mohw.gov.tw/cp-16-1.html"]

    for i in range(DAILY_SEARCH_LIMIT - 1):
        record_search_usage(conn, f"q-{i}")

    with pytest.raises(RuntimeError, match="每日搜尋上限"):
        record_search_usage(conn, "over-limit")


def test_run_official_edu_pilot_writes_pending_with_official_web_metadata() -> None:
    conn = _init_memory_db()

    def fake_llm(prompt: str) -> str:
        return json.dumps(
            [
                {
                    "question": "什麼是急性上呼吸道感染（感冒）？",
                    "answer": (
                        "急性上呼吸道感染俗稱感冒，多由病毒引起，常見症狀包含鼻塞、流鼻水、喉嚨痛、打噴嚏與咳嗽。"
                        "一般照護以多休息、補充溫開水、保持室內空氣流通與適度症狀緩解為主，通常一週左右會逐漸改善。"
                        "請注意個人衛生並勤洗手，咳嗽或打噴嚏時掩住口鼻，避免傳染給家中長輩或幼童。"
                        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
                    ),
                }
            ],
            ensure_ascii=False,
        )

    res = run_official_edu_pilot(
        conn,
        "急性上呼吸道感染（感冒）",
        "https://www.cdc.gov.tw/Category/Page/cold",
        page_fetcher=lambda _: (
            "<html><body><p>急性上呼吸道感染俗稱感冒，多由病毒引起，常見症狀包含鼻塞、流鼻水、喉嚨痛、打噴嚏與咳嗽。"
            "一般照護以多休息、補充溫開水、保持室內空氣流通與適度症狀緩解為主，通常一週左右會逐漸改善。"
            "請注意個人衛生並勤洗手，咳嗽或打噴嚏時掩住口鼻，避免傳染給家中長輩或幼童。"
            "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。</p></body></html>"
        ),
        robots_fetcher=lambda _: "User-agent: *\nAllow: /\n",
        llm_call=fake_llm,
    )
    assert res["status"] == "ok"
    assert res["url"] == "https://www.cdc.gov.tw/Category/Page/cold"
    assert "fetched_at" in res
