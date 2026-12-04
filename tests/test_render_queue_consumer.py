import sqlite3

import pytest

import src.visual.video_queue as vq


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.executescript(
        """
        CREATE TABLE page_index_trees (id INTEGER PRIMARY KEY, doc_id TEXT);
        CREATE TABLE visual_assets (topic_key TEXT, review_status TEXT);
        CREATE TABLE video_render_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT, tree_id TEXT NOT NULL,
            content_version INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE(tree_id, content_version));
        INSERT INTO page_index_trees (id, doc_id) VALUES (1, 'botox'), (2, 'laser'), (3, 'nomatch');
        INSERT INTO visual_assets VALUES ('tree-botox', 'approved'), ('laser', 'pending');
        INSERT INTO video_render_queue (tree_id, status) VALUES ('1','pending'), ('2','pending'), ('3','pending');
        """
    )
    yield c
    c.close()


def _fake_render(calls, fail_keys=()):
    def _render(conn, topic_key, output_dir=None, aspect="landscape", force=False):
        calls.append(topic_key)
        if topic_key in fail_keys:
            raise RuntimeError("boom")
        return {"status": "rendered"}
    return _render


def test_approved_asset_is_rendered_and_queue_marked(conn, monkeypatch):
    calls = []
    monkeypatch.setattr(vq, "render_asset_to_video", _fake_render(calls))
    stats = vq.consume_render_queue(conn)
    assert calls == ["tree-botox"]
    assert stats["rendered"] == 1
    status = dict(conn.execute("SELECT tree_id, status FROM video_render_queue").fetchall())
    assert status == {"1": "rendered", "2": "pending", "3": "pending"}


def test_unapproved_or_missing_asset_waits_in_queue(conn, monkeypatch):
    calls = []
    monkeypatch.setattr(vq, "render_asset_to_video", _fake_render(calls))
    stats = vq.consume_render_queue(conn)
    assert "laser" not in calls
    assert stats["waiting_asset"] == 2
    still_pending = {r[0] for r in conn.execute("SELECT tree_id FROM video_render_queue WHERE status='pending'")}
    assert still_pending == {"2", "3"}


def test_render_failure_marks_failed_and_continues(conn, monkeypatch):
    conn.execute("INSERT INTO visual_assets VALUES ('tree-extra', 'approved')")
    conn.execute("INSERT INTO page_index_trees (id, doc_id) VALUES (4, 'extra')")
    conn.execute("INSERT INTO video_render_queue (tree_id, status) VALUES ('4','pending')")
    conn.commit()
    calls = []
    monkeypatch.setattr(vq, "render_asset_to_video", _fake_render(calls, fail_keys={"tree-botox"}))
    stats = vq.consume_render_queue(conn)
    assert stats["failed"] == 1
    status = dict(conn.execute("SELECT tree_id, status FROM video_render_queue").fetchall())
    assert status["1"] == "failed"
    assert status["4"] == "rendered"


def test_limit_caps_rows_considered(conn, monkeypatch):
    calls = []
    monkeypatch.setattr(vq, "render_asset_to_video", _fake_render(calls))
    stats = vq.consume_render_queue(conn, limit=1)
    assert stats["considered"] == 1
