from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from scripts.run_web_research_batch import _ensure_cache_table
from src.scraper.distill_pipeline import distill_site_content


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def test_tree_gate_skipped_no_procedure_sets_reason_and_stops_early() -> None:
    conn = _init_memory_db()
    calls: list[str] = []

    def fake_llm(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) == 1:
            return "[]"
        return json.dumps({"has_procedure": False, "procedure_title": ""})

    res = distill_site_content(
        "這是一段診所一般衛教文章，沒有特定療程。",
        clinic_id=None,
        clinic_name="測試診所",
        conn=conn,
        llm_call=fake_llm,
        max_trees=1,
        source_url="https://example.com/1",
        category="general",
    )

    assert res.trees_attempted == 0
    assert "skipped_no_procedure" in res.errors
    assert res.tree_gate == "skipped_no_procedure"
    assert len(calls) == 1


def test_tree_gate_has_procedure_true_attempts_tree() -> None:
    conn = _init_memory_db()
    calls: list[str] = []

    def fake_llm(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) == 1:
            return json.dumps({"has_procedure": True, "procedure_title": "人工植牙"})
        if len(calls) == 2:
            return "[]"
        return "{}"

    res = distill_site_content(
        "人工植牙是一種常見的缺牙重建療程，術前需評估骨質。",
        clinic_id=None,
        clinic_name="測試診所",
        conn=conn,
        llm_call=fake_llm,
        max_trees=1,
        source_url="https://example.com/2",
        category="general",
    )

    assert res.trees_attempted >= 1
    assert res.tree_gate == "passed"


@pytest.mark.parametrize(
    ("exc", "expected_code"),
    [
        (TimeoutError("timed out"), "faq_llm:timeout"),
        (ConnectionError("refused"), "faq_llm:connect"),
        (ValueError("bad json"), "faq_llm:bad_response"),
    ],
)
def test_faq_llm_error_classification(exc: Exception, expected_code: str) -> None:
    conn = _init_memory_db()

    def failing_llm(prompt: str) -> str:
        raise exc

    res = distill_site_content(
        "這是一段測試內文，用來驗證 LLM 錯誤分類。",
        clinic_id="3503190424",
        clinic_name="測試診所",
        conn=conn,
        llm_call=failing_llm,
        max_trees=0,
        source_url="https://example.com/3",
        category="special",
    )

    assert expected_code in res.errors


def test_ensure_cache_table_adds_errors_column_on_existing_table() -> None:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE web_research_cache (
            url TEXT PRIMARY KEY,
            clinic_name TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            last_crawled_at TEXT NOT NULL,
            status TEXT NOT NULL,
            faq_inserted INTEGER NOT NULL DEFAULT 0,
            trees_written INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    _ensure_cache_table(conn)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(web_research_cache)").fetchall()]
    assert "errors" in cols


def test_clinic_schema_sql_creates_web_research_cache_with_errors() -> None:
    conn = _init_memory_db()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(web_research_cache)").fetchall()]
    assert "errors" in cols
