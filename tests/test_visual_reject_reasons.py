"""Phase 72 T5 單元測試：動畫駁回原因 API（422 守護、metadata 紀錄）與 autodraft 自癒提示。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.dependencies import get_read_db, get_write_db, verify_admin_key
from src.api.app import app
from src.visual import autodraft


def _setup_visual_db(tmp_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(tmp_path / "test_visual.db"), check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE visual_assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            clinic_id TEXT,
            topic_key TEXT NOT NULL,
            title TEXT NOT NULL,
            keywords TEXT,
            ir_json TEXT NOT NULL,
            source_type TEXT DEFAULT 'llm_generated',
            review_status TEXT DEFAULT 'pending',
            reviewed_at TEXT,
            content_version INTEGER DEFAULT 1,
            metadata TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            template_override TEXT,
            edu_json TEXT,
            edu_updated_at TEXT
        )
        """
    )
    conn.execute(
        "INSERT INTO visual_assets (topic_key, title, ir_json, review_status) VALUES (?, ?, ?, ?)",
        ("icd-a09-gastroenteritis", "急性腸胃炎", '{"version":"1.0","scenes":[]}', "pending"),
    )
    conn.commit()
    return conn


def test_t5_reject_requires_reason_code_422_and_saves_metadata(tmp_path: Path, monkeypatch):
    conn = _setup_visual_db(tmp_path)
    app.dependency_overrides[get_read_db] = lambda: conn
    app.dependency_overrides[get_write_db] = lambda: conn
    app.dependency_overrides[verify_admin_key] = lambda: "admin"
    monkeypatch.setenv("REVIEW_PHYSICIAN", "Dr.Test")

    try:
        client = TestClient(app)

        # 缺 reason_code → 422 且 DB 不變
        r1 = client.post("/api/v1/admin/visuals/1/reject", json={})
        assert r1.status_code == 422
        row = conn.execute("SELECT review_status, metadata FROM visual_assets WHERE id = 1").fetchone()
        assert row[0] == "pending"
        assert row[1] is None

        # reason_code="other" 但 reason_text 不足 4 字 → 422
        r2 = client.post(
            "/api/v1/admin/visuals/1/reject",
            json={"reason_code": "other", "reason_text": "太短"},
        )
        assert r2.status_code == 422

        # 合法 reason_code → 200 且 metadata 寫入 review_reasons
        r3 = client.post(
            "/api/v1/admin/visuals/1/reject",
            json={"reason_code": "wrong_organ_or_region", "reason_text": "器官標示錯誤"},
        )
        assert r3.status_code == 200
        row2 = conn.execute("SELECT review_status, metadata FROM visual_assets WHERE id = 1").fetchone()
        assert row2[0] == "rejected"
        meta = json.loads(row2[1])
        assert len(meta["review_reasons"]) == 1
        assert meta["review_reasons"][0]["reason_code"] == "wrong_organ_or_region"
    finally:
        app.dependency_overrides.clear()
        conn.close()
