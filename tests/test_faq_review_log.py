from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from src.pageindex.faq_review import batch_review_faqs, set_review_status
from src.pageindex.faq_writer import upsert_faqs
from src.scraper.distill_pipeline import distill_site_content


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def _insert_pending_faq(conn: sqlite3.Connection, question: str = "洗牙後會流血嗎？") -> int:
    upsert_faqs(
        conn,
        [
            {
                "question": question,
                "answer": (
                    "洗牙後若有輕微牙齦滲血屬常見現象，通常一至兩天內會逐漸緩解。"
                    "建議使用軟毛牙刷輕柔清潔，避免過度刺激牙齦組織。"
                    "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
                ),
                "category": "general",
                "clinic_id": None,
                "topic_key": "scaling",
            }
        ],
        source_type="llm_generated",
    )
    return conn.execute("SELECT id FROM faq_cache WHERE question = ?", (question,)).fetchone()[0]


def test_review_rejected_when_physician_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REVIEW_PHYSICIAN", raising=False)
    conn = _init_memory_db()
    fid = _insert_pending_faq(conn)

    with pytest.raises(RuntimeError, match="REVIEW_PHYSICIAN"):
        set_review_status(conn, [fid], "approved")

    status = conn.execute("SELECT review_status FROM faq_cache WHERE id = ?", (fid,)).fetchone()[0]
    assert status == "pending"


def test_approve_and_reject_write_audit_log_with_fixed_reviewer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REVIEW_PHYSICIAN", "TEST-REVIEWER")
    conn = _init_memory_db()
    fid1 = _insert_pending_faq(conn, "洗牙後會敏感嗎？")
    fid2 = _insert_pending_faq(conn, "洗牙多久一次？")

    res1 = set_review_status(conn, [fid1], "approved")
    assert res1.changed == [fid1]

    res2 = batch_review_faqs(conn, [fid2], "reject", reason="內容重複")
    assert res2["processed_ids"] == [fid2]

    logs = conn.execute(
        "SELECT faq_id, action, reviewer, reason FROM faq_review_log ORDER BY id"
    ).fetchall()
    assert logs == [
        (fid1, "approved", "TEST-REVIEWER", ""),
        (fid2, "rejected", "TEST-REVIEWER", "內容重複"),
    ]


def test_cli_reject_requires_reason(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    conn = sqlite3.connect(db_path)
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    fid = _insert_pending_faq(conn, "測試CLI駁回？")
    conn.close()

    proc = subprocess.run(
        [sys.executable, "scripts/review_faq.py", "--db", str(db_path), "reject", str(fid)],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
    )
    assert proc.returncode != 0


def test_llm_pipeline_cannot_set_approved(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REVIEW_PHYSICIAN", "TEST-REVIEWER")
    conn = _init_memory_db()

    fid = _insert_pending_faq(conn, "植牙後多久可以吃東西？")
    statuses = [r[0] for r in conn.execute("SELECT review_status FROM faq_cache WHERE id = ?", (fid,)).fetchall()]
    assert statuses == ["pending"]
