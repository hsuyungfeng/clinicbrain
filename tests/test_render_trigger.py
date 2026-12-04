"""單元測試：src/visual/render_trigger.py"""

from __future__ import annotations

import sqlite3

from src.visual.render_trigger import enqueue_tree_render


def test_enqueue_tree_render_idempotent() -> None:
    conn = sqlite3.connect(":memory:")
    assert enqueue_tree_render(conn, "tree_1", 1) is True
    # 同一 (tree_id, content_version) 重複呼叫應冪等跳過
    assert enqueue_tree_render(conn, "tree_1", 1) is False
    # 不同 content_version 應可再次排隊
    assert enqueue_tree_render(conn, "tree_1", 2) is True

    count = conn.execute("SELECT COUNT(*) FROM video_render_queue").fetchone()[0]
    assert count == 2
