"""事件驅動視覺渲染佇列觸發模組（冪等）。"""

from __future__ import annotations

import sqlite3


def _ensure_video_render_queue(conn: sqlite3.Connection) -> None:
    """確保 video_render_queue 資料表存在。"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS video_render_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tree_id TEXT NOT NULL,
            content_version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tree_id, content_version)
        )
        """
    )


def enqueue_tree_render(
    conn: sqlite3.Connection,
    tree_id: str,
    content_version: int = 1,
) -> bool:
    """將已核准的推理樹寫入渲染佇列；同一 (tree_id, content_version) 冪等不重複排隊。"""
    _ensure_video_render_queue(conn)
    cur = conn.execute(
        """
        INSERT OR IGNORE INTO video_render_queue (tree_id, content_version, status)
        VALUES (?, ?, 'pending')
        """,
        (str(tree_id), int(content_version)),
    )
    conn.commit()
    return cur.rowcount > 0
