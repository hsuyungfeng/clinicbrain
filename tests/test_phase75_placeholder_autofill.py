"""Phase 75: gap_check 52 字佔位答案自鎖修正與回歸測試。"""

from __future__ import annotations

import sqlite3

from src.batch.gap_checker import _DEFAULT_PLACEHOLDER_ANSWER
from src.pageindex.answer_generator import is_answer_thin
from src.pageindex.batch_answer_job import get_pending_unanswered_ids


def test_t1_is_answer_thin_recognizes_gap_placeholder():
    """T1: is_answer_thin 應精確辨識 gap 52 字佔位答案為待補齊 (True)。"""
    assert is_answer_thin("腦中風（腦梗塞）是什麼？", _DEFAULT_PLACEHOLDER_ANSWER) is True


def test_t1_get_pending_unanswered_ids_picks_up_gap_placeholder():
    """T1: 臨時 DB 寫入 gap 佔位列後，get_pending_unanswered_ids 應能挑中。"""
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE faq_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT,
            answer TEXT,
            review_status TEXT DEFAULT 'pending',
            source_type TEXT DEFAULT 'gap_check'
        )
        """
    )
    conn.execute(
        "INSERT INTO faq_cache (question, answer, review_status, source_type) VALUES (?, ?, 'pending', 'llm_generated')",
        ("腦中風（腦梗塞）是什麼？", _DEFAULT_PLACEHOLDER_ANSWER),
    )
    ids = get_pending_unanswered_ids(conn, limit=50)
    assert len(ids) == 1


def test_t1_substantive_answer_not_marked_thin():
    """T1 覆蓋保護：≥30 字的實質內容仍應判定為 False（不得被誤判為待補齊）。"""
    substantive = "腦中風分為缺血性與出血性兩種，常見警訊包含臉部歪斜、單側無力與說話不清，出現症狀應立即就醫評估。"
    assert len(substantive) >= 30
    assert is_answer_thin("腦中風（腦梗塞）是什麼？", substantive) is False
