"""新知提案核准寫回（src/refresh/applier.py）的治理測試。

涵蓋：
1. 權威來源（manual / clinic_upload）改題時拒絕刪除，整筆提案回滾。
2. 改題時刪除的原列為非權威來源，且只核准本次寫入的那一列。
"""

import json

import pytest

from src.refresh.applier import approve_proposal
from src.refresh.schema import ensure_refresh_tables

CLINIC = "3503190424"
TOPIC = "zz-applier-topic"


def _insert_faq(conn, question, answer, source_type, review_status="approved"):
    conn.execute(
        """
        INSERT INTO faq_cache (clinic_id, topic_key, question, answer, category, source_type, review_status)
        VALUES (?, ?, ?, ?, 'special', ?, ?)
        """,
        (CLINIC, TOPIC, question, answer, source_type, review_status),
    )
    conn.commit()
    return conn.execute(
        "SELECT id FROM faq_cache WHERE topic_key = ? AND question = ? AND source_type = ?",
        (TOPIC, question, source_type),
    ).fetchone()[0]


def _insert_proposal(conn, fid, proposed):
    ensure_refresh_tables(conn)
    cur = conn.execute(
        """
        INSERT INTO knowledge_refresh_proposals
            (target_type, target_key, clinic_id, title, source_url, source_domain,
             evidence_summary, diff_summary, current_snapshot, proposed_json, status)
        VALUES ('faq', ?, ?, 'test', 'https://example.test', 'example.test', '', '', '{}', ?, 'pending')
        """,
        (str(fid), CLINIC, json.dumps(proposed, ensure_ascii=False)),
    )
    conn.commit()
    return cur.lastrowid


def test_authoritative_source_question_change_is_refused(isolated_conn):
    """權威來源（clinic_upload）改題不得刪除原列；拋錯且提案保持 pending。"""
    fid = _insert_faq(isolated_conn, "原始題目甲？", "原始答案甲。", "clinic_upload")
    pid = _insert_proposal(isolated_conn, fid, {"question": "改寫後題目乙？", "answer": "新答案乙。"})

    with pytest.raises(ValueError, match="權威來源"):
        approve_proposal(isolated_conn, pid)

    assert isolated_conn.execute("SELECT COUNT(*) FROM faq_cache WHERE id = ?", (fid,)).fetchone()[0] == 1
    status = isolated_conn.execute("SELECT status FROM knowledge_refresh_proposals WHERE id = ?", (pid,)).fetchone()[0]
    assert status == "pending"


def test_question_change_on_non_authoritative_row_replaces_and_approves_only_new_row(isolated_conn):
    """非權威來源改題：原列刪除，寫入的新列為 approved，且只有一列同題目。"""
    fid = _insert_faq(isolated_conn, "舊題目丙？", "舊答案丙。", "llm_generated", review_status="pending")
    pid = _insert_proposal(isolated_conn, fid, {"question": "新題目丁？", "answer": "新答案丁。"})

    approve_proposal(isolated_conn, pid)

    assert isolated_conn.execute("SELECT COUNT(*) FROM faq_cache WHERE id = ?", (fid,)).fetchone()[0] == 0
    rows = isolated_conn.execute(
        "SELECT review_status FROM faq_cache WHERE topic_key = ? AND question = ?", (TOPIC, "新題目丁？")
    ).fetchall()
    assert rows == [("approved",)]
