from __future__ import annotations

import sqlite3
from pathlib import Path

from src.pageindex.faq_writer import upsert_faqs


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def test_faq_provenance_tracks_first_and_last_touch_url() -> None:
    conn = _init_memory_db()
    faq = {
        "question": "人工植牙需要多久時間？",
        "answer": "人工植牙通常分為兩階段，整體療程約三至六個月。",
        "category": "general",
        "clinic_id": None,
        "topic_key": "implant",
    }

    res1 = upsert_faqs(conn, [faq], source_type="web_upload", source_url="https://example.com/p1")
    assert res1 == (1, 0, 0)

    # 第二個 URL 寫入相同問題（內容相同，unchanged=1，但 provenance 應更新 touch_count=2）
    res2 = upsert_faqs(conn, [faq], source_type="web_upload", source_url="https://example.com/p2")
    assert res2 == (0, 0, 1)

    row = conn.execute(
        "SELECT first_source_url, last_touch_url, touch_count FROM faq_provenance"
    ).fetchone()
    assert row == ("https://example.com/p1", "https://example.com/p2", 2)


def test_count_reconciliation_helper() -> None:
    from scripts.run_web_research_batch import reconcile_faq_counts

    assert reconcile_faq_counts(initial_count=10, final_count=15, page_deltas=[2, 3]) is True
    assert reconcile_faq_counts(initial_count=10, final_count=15, page_deltas=[2, 2]) is False
