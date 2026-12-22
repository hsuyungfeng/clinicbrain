"""批次渲染限量排序測試（src/visual/video_queue.py::batch_render_queue）。

驗證：限量時，尚無 mp4 的資產（新草稿）優先於既有快取資產；
渲染函式以 monkeypatch 取代，測試不實際呼叫 Playwright／ffmpeg，且只使用臨時資料庫與臨時目錄。
"""

import sqlite3
from pathlib import Path

import pytest

import src.visual.video_queue as vq


def _make_db(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE visual_assets (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "topic_key TEXT, review_status TEXT)"
    )
    # 既有快取資產先建立（id 較小），新草稿後建立（id 較大）
    for tk in ["tree-old-a", "tree-old-b", "tree-old-c"]:
        conn.execute("INSERT INTO visual_assets (topic_key, review_status) VALUES (?, 'approved')", (tk,))
    for tk in ["tree-new-x", "tree-new-y"]:
        conn.execute("INSERT INTO visual_assets (topic_key, review_status) VALUES (?, 'approved')", (tk,))
    conn.commit()
    return conn


def test_limited_batch_renders_assets_without_mp4_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    conn = _make_db(tmp_path / "t.db")
    out = tmp_path / "videos"
    out.mkdir()
    # 既有快取：三支舊資產已有 mp4
    for tk in ["tree-old-a", "tree-old-b", "tree-old-c"]:
        (out / f"{tk}_landscape.mp4").write_bytes(b"x")

    rendered: list[str] = []

    def fake_render(conn, topic_key, output_dir=None, aspect="landscape", force=False, **_):
        rendered.append(topic_key)
        return {"status": "rendered", "topic_key": topic_key}

    monkeypatch.setattr(vq, "render_asset_to_video", fake_render)

    vq.batch_render_queue(conn, output_dir=out, limit=2)

    assert rendered == ["tree-new-x", "tree-new-y"], "限量時新資產應先於既有快取"


def test_batch_renders_pending_drafts_but_not_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """pending 草稿也要渲染（供醫師核准前預覽），rejected 不渲染；限量時無 mp4 的草稿優先。"""
    conn = sqlite3.connect(str(tmp_path / "t.db"))
    conn.execute(
        "CREATE TABLE visual_assets (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "topic_key TEXT, review_status TEXT)"
    )
    rows = [
        ("tree-approved-cached", "approved"),
        ("tree-rejected", "rejected"),
        ("tree-draft-a", "pending"),
        ("tree-draft-b", "pending"),
    ]
    conn.executemany("INSERT INTO visual_assets (topic_key, review_status) VALUES (?, ?)", rows)
    conn.commit()
    out = tmp_path / "videos"
    out.mkdir()
    (out / "tree-approved-cached_landscape.mp4").write_bytes(b"x")

    rendered: list[str] = []

    def fake_render(conn, topic_key, output_dir=None, aspect="landscape", force=False, **_):
        rendered.append(topic_key)
        return {"status": "rendered", "topic_key": topic_key}

    monkeypatch.setattr(vq, "render_asset_to_video", fake_render)

    vq.batch_render_queue(conn, output_dir=out, limit=2)
    assert rendered == ["tree-draft-a", "tree-draft-b"], "限量時 pending 草稿（無 mp4）應優先渲染"

    rendered.clear()
    vq.batch_render_queue(conn, output_dir=out)
    assert "tree-rejected" not in rendered, "rejected 資產不得渲染"
    assert set(rendered) == {"tree-approved-cached", "tree-draft-a", "tree-draft-b"}
