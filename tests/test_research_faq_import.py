"""Phase 78 單元測試：scripts/import_research_faqs.py（暫存 DB）。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from scripts.import_research_faqs import import_research_faqs


def _init_temp_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE faq_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            topic_key TEXT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            category TEXT NOT NULL,
            source_type TEXT,
            content_version INTEGER NOT NULL DEFAULT 1,
            needs_regeneration INTEGER NOT NULL DEFAULT 0,
            review_status TEXT DEFAULT 'pending',
            reviewed_at TIMESTAMP,
            reviewed_by TEXT,
            metadata TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(clinic_id, topic_key, question)
        )
        """
    )
    conn.commit()
    return conn


def _valid_item() -> dict:
    return {
        "topic_key": "icd-m179-knee-osteoarthritis",
        "question": "膝蓋退化可以做哪些運動？",
        "answer": "建議選擇游泳等低衝擊運動並適度減重。若出現劇痛或無法負重，請盡速就醫。",
        "metadata": {
            "source_kind": "research",
            "sources": [
                {
                    "url": "https://www.nhi.gov.tw/example-knee",
                    "title": "健保署衛教資料",
                    "published_date": "2025-05-01",
                    "evidence_level": "guideline",
                }
            ],
            "flags": [],
        },
    }


def test_import_dry_run_makes_zero_writes(tmp_path: Path):
    conn = _init_temp_db(tmp_path / "test.db")
    try:
        report = import_research_faqs(conn, [_valid_item()], apply=False)
        assert report["dry_run"] is True
        assert report["inserted"] == 1
        count = conn.execute("SELECT COUNT(*) FROM faq_cache").fetchone()[0]
        assert count == 0
    finally:
        conn.close()


def test_import_apply_and_rerun_does_not_overwrite(tmp_path: Path):
    conn = _init_temp_db(tmp_path / "test.db")
    try:
        item = _valid_item()
        report1 = import_research_faqs(conn, [item], apply=True)
        conn.commit()
        assert report1["inserted"] == 1
        assert report1["skipped_existing"] == 0

        # 驗證 provenance 與 metadata
        prov = conn.execute("SELECT first_source_url, touch_count FROM faq_provenance").fetchone()
        assert prov == ("https://www.nhi.gov.tw/example-knee", 1)

        row = conn.execute("SELECT review_status, source_type, metadata FROM faq_cache").fetchone()
        assert row[0] == "pending"
        assert row[1] == "llm_generated"
        meta = json.loads(row[2])
        assert meta["source_kind"] == "research"

        # 模擬已被醫師核准
        conn.execute("UPDATE faq_cache SET review_status='approved'")
        conn.commit()

        # 重跑同一題不得覆寫或打回 pending
        item2 = _valid_item()
        item2["answer"] = "這是不同的答案。若出現紅腫熱痛，請盡速就醫。"
        report2 = import_research_faqs(conn, [item2], apply=True)
        conn.commit()
        assert report2["inserted"] == 0
        assert report2["skipped_existing"] == 1
        status_after = conn.execute("SELECT review_status FROM faq_cache").fetchone()[0]
        assert status_after == "approved"
    finally:
        conn.close()


def test_import_rejects_unreviewed_proposed_warning(tmp_path: Path):
    conn = _init_temp_db(tmp_path / "test.db")
    try:
        bad1 = _valid_item()
        bad1["proposed_warning"] = "若出現發燒請盡速就醫。"

        bad2 = _valid_item()
        bad2["question"] = "另一題未審閱警訊？"
        bad2["warning_status"] = "proposed"

        bad3 = _valid_item()
        bad3["question"] = "第三題未審閱警訊？"
        bad3["warning_reviewed"] = False

        report = import_research_faqs(conn, [bad1, bad2, bad3], apply=True)
        conn.commit()
        assert report["inserted"] == 0
        assert len(report["rejected"]) == 3
        count = conn.execute("SELECT COUNT(*) FROM faq_cache").fetchone()[0]
        assert count == 0
    finally:
        conn.close()
