from __future__ import annotations

import sqlite3
import subprocess
import sys
from pathlib import Path

from src.pageindex.faq_review import list_faqs
from src.pageindex.faq_writer import upsert_faqs


def _init_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    return conn


def _seed_faqs(conn: sqlite3.Connection) -> None:
    items = [
        ("問題1？", "b-topic", '{"source_kind": "platform_generic"}'),
        ("問題2？", "a-topic", '{"source_kind": "clinic_own"}'),
        ("問題3？", "b-topic", '{"source_kind": "platform_generic"}'),
        ("問題4？", "a-topic", "{}"),
        ("問題5？", "c-topic", '{"source_kind": "clinic_own"}'),
    ]
    rows = [
        {
            "question": q,
            "answer": (
                "這是一段符合字數規範的衛教回答內容，說明常見口腔照護與注意事項。"
                "請依醫師指示定期回診檢查，維持良好口腔清潔習慣。"
                "若出現持續高燒不退、呼吸困難或胸痛等情形，請立即就醫或前往急診評估。"
            ),
            "category": "general",
            "clinic_id": None,
            "topic_key": topic,
            "metadata": meta,
        }
        for q, topic, meta in items
    ]
    upsert_faqs(conn, rows, source_type="llm_generated")


def test_list_faqs_default_preserves_id_order_and_batch_sorts_by_topic() -> None:
    conn = _init_memory_db()
    _seed_faqs(conn)

    default_rows = list_faqs(conn, status="pending")
    assert [r["id"] for r in default_rows] == sorted(r["id"] for r in default_rows)

    batched_rows = list_faqs(conn, status="pending", batch=3)
    assert len(batched_rows) == 3
    assert [r["topic_key"] for r in batched_rows] == ["a-topic", "a-topic", "b-topic"]


def test_list_faqs_source_kind_filter() -> None:
    conn = _init_memory_db()
    _seed_faqs(conn)

    pg = list_faqs(conn, status="pending", source_kind="platform_generic")
    assert len(pg) == 2

    co = list_faqs(conn, status="pending", source_kind="clinic_own")
    assert len(co) == 2

    empty = list_faqs(conn, status="pending", source_kind="empty")
    assert len(empty) == 1


def test_cli_list_batch_shows_remaining_count(tmp_path: Path) -> None:
    db_path = tmp_path / "batch.db"
    conn = sqlite3.connect(db_path)
    schema_path = Path(__file__).resolve().parents[1] / "src" / "db" / "clinic_schema.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    _seed_faqs(conn)
    conn.close()

    proc = subprocess.run(
        [sys.executable, "scripts/review_faq.py", "--db", str(db_path), "list", "--batch", "2"],
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
    )
    assert proc.returncode == 0
    assert "還有 3 筆待審" in proc.stdout
