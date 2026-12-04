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


def test_distill_site_content_records_faq_provenance() -> None:
    import json
    from src.scraper.distill_pipeline import distill_site_content

    conn = _init_memory_db()

    def fake_llm(prompt: str) -> str:
        if "has_procedure" in prompt:
            return json.dumps({"has_procedure": True, "procedure_title": "人工植牙"}, ensure_ascii=False)
        return json.dumps(
            [
                {
                    "question": "人工植牙術後要注意什麼？",
                    "answer": (
                        "人工植牙術後應避免咀嚼過硬或過熱的食物，並依醫囑按時服藥與使用軟毛牙刷清潔口腔。"
                        "術後四十八小時內可適度冰敷以減輕腫脹，切勿吸菸或飲酒以免影響傷口癒合。"
                        "建議定期回診追蹤傷口癒合與骨整合狀況，維持良好衛生習慣。"
                        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
                    ),
                }
            ],
            ensure_ascii=False,
        )

    res = distill_site_content(
        "人工植牙術後衛教說明。",
        clinic_id=None,
        clinic_name="測試診所",
        conn=conn,
        llm_call=fake_llm,
        max_trees=0,
        source_url="https://example.com/distill-p1",
        category="general",
    )
    assert res.faq_written == (1, 0, 0)
    row = conn.execute(
        "SELECT first_source_url, last_touch_url, touch_count FROM faq_provenance"
    ).fetchone()
    assert row == ("https://example.com/distill-p1", "https://example.com/distill-p1", 1)
