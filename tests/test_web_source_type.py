"""單元測試：網路發現路徑寫入 faq_cache 的 source_type 必須為 web_upload。"""

from __future__ import annotations

import json
import sqlite3

from src.scraper.distill_pipeline import distill_site_content


def test_distill_site_content_writes_faq_with_web_upload_source_type() -> None:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE faq_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            topic_key TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'general',
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            keywords TEXT,
            source_type TEXT NOT NULL DEFAULT 'llm_generated',
            review_status TEXT NOT NULL DEFAULT 'pending',
            reviewed_at TEXT,
            content_hash TEXT,
            content_version INTEGER NOT NULL DEFAULT 1,
            needs_regeneration INTEGER NOT NULL DEFAULT 0,
            metadata TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(clinic_id, topic_key, question)
        )
        """
    )

    def _mock_llm(_prompt: str) -> str:
        if "has_procedure" in _prompt:
            return json.dumps({"has_procedure": True, "procedure_title": "感冒鼻塞"}, ensure_ascii=False)
        return json.dumps(
            [
                {
                    "question": "感冒鼻塞為什麼會流鼻水？",
                    "answer": (
                        "感冒鼻塞多由病毒引起，病原會附著在鼻咽黏膜上造成充血與水腫，因此常見流鼻水與喉嚨不適。"
                        "身體的免疫清除機制會逐步處理病原，多數人在數日內就能逐漸緩解，黏膜的纖毛功能也會慢慢恢復。"
                        "居家可以充分休息、補充溫開水並保持室內濕潤，避免過勞與熬夜，讓屏障修復有足夠時間。"
                        "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
                    ),
                    "keywords": ["玻尿酸", "術前注意"],
                }
            ],
            ensure_ascii=False,
        )

    raw_text = (
        "施打玻尿酸前請由專業醫師進行完整臉部評估，確認個人膚況、過敏史與身體狀況是否適合。"
        "術後應避免高溫環境並依醫囑照護，實際療程請由專業醫師現場評估後決定。"
    ) * 4
    res = distill_site_content(
        raw_text,
        None,
        "測試醫美",
        conn=conn,
        llm_call=_mock_llm,
        max_trees=0,
        category="general",
    )
    row = conn.execute("SELECT source_type FROM faq_cache LIMIT 1").fetchone()
    assert row is not None
    assert row[0] == "web_upload"
