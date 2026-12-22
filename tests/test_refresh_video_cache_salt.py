"""引擎改版後只更新影片快取紀錄、不重新渲染的腳本測試（scripts/refresh_video_cache_salt.py）。

依據：Phase 72 驗收時，5 支既有動畫以新舊引擎渲染出的 mp4 逐位元相同；
因此「對舊引擎是最新、且 IR 不含新功能參數」的影片，可直接把 meta 的 sha256 換成新引擎的值。
"""

import json
import sqlite3
from pathlib import Path

import pytest

from scripts import refresh_video_cache_salt as rv
import src.visual.video_queue as vq

OLD_SALT = "aaaaaaaaaaaa"
NEW_SALT = "bbbbbbbbbbbb"


def _ir(extra_s2=None, extra_s3=None, s1="pathology_mechanism"):
    s2 = {"left": {"title": "錯誤"}, "right": {"title": "正確", **(extra_s2 or {})}}
    s3 = {"milestones": ["一", "二", "三"], **(extra_s3 or {})}
    return {"scenes": [{"blueprint": s1, "params": {}}, {"blueprint": "contrast", "params": s2},
                       {"blueprint": "timeline", "params": s3}]}


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(vq, "_visual_engine_salt", lambda: NEW_SALT)
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE visual_assets (id INTEGER PRIMARY KEY, topic_key TEXT, ir_json TEXT)")
    vdir = tmp_path / "videos"
    vdir.mkdir()
    cases = {
        "fresh-old": (_ir(), OLD_SALT),                                  # 舊引擎下最新 → 應更新
        "stale": (_ir(), None),                                          # meta 是過期 IR 的雜湊 → 不動
        "new-feature": (_ir(extra_s3={"red_flags": ["血便請就醫"]}), OLD_SALT),  # 含新功能 → 不動
        "already-new": (_ir(), NEW_SALT),                                # 已是新雜湊 → 跳過
    }
    for tk, (ir, salt) in cases.items():
        conn.execute("INSERT INTO visual_assets (topic_key, ir_json) VALUES (?, ?)", (tk, json.dumps(ir, ensure_ascii=False)))
        (vdir / f"{tk}_landscape.mp4").write_bytes(b"x")
        sha = rv.hash_with_salt(ir, salt) if salt else "0" * 64
        (vdir / f"{tk}_landscape.meta.json").write_text(json.dumps({"sha256": sha}), encoding="utf-8")
    conn.commit()
    return conn, vdir


def test_plan_classifies_each_case(tmp_path, monkeypatch):
    conn, vdir = _setup(tmp_path, monkeypatch)
    plan = rv.plan_refresh(conn, vdir, OLD_SALT)
    by_key = {a["topic_key"]: a["action"] for a in plan}
    assert by_key == {
        "fresh-old": "update",
        "stale": "leave_stale",
        "new-feature": "leave_new_feature",
        "already-new": "skip_current",
    }


def test_dry_run_writes_nothing_and_apply_backs_up_then_updates(tmp_path, monkeypatch):
    conn, vdir = _setup(tmp_path, monkeypatch)
    meta = vdir / "fresh-old_landscape.meta.json"
    before = meta.read_text(encoding="utf-8")

    plan = rv.plan_refresh(conn, vdir, OLD_SALT)
    assert meta.read_text(encoding="utf-8") == before  # 規劃階段不寫入

    backup = tmp_path / "backup"
    n = rv.apply_refresh(plan, backup)
    assert n == 1
    assert (backup / "fresh-old_landscape.meta.json").read_text(encoding="utf-8") == before
    ir = _ir()
    assert json.loads(meta.read_text(encoding="utf-8"))["sha256"] == rv.hash_with_salt(ir, NEW_SALT)
    # 其他三支的 meta 不得被改動
    stale = json.loads((vdir / "stale_landscape.meta.json").read_text(encoding="utf-8"))
    assert stale["sha256"] == "0" * 64


def test_updated_meta_is_a_cache_hit_for_the_renderer(tmp_path, monkeypatch):
    """更新後的 sha 必須與渲染器 compute_ir_sha256 一致，才會被判定為快取命中、不重新渲染。"""
    conn, vdir = _setup(tmp_path, monkeypatch)
    rv.apply_refresh(rv.plan_refresh(conn, vdir, OLD_SALT), tmp_path / "backup")
    ir_raw = conn.execute("SELECT ir_json FROM visual_assets WHERE topic_key='fresh-old'").fetchone()[0]
    meta = json.loads((vdir / "fresh-old_landscape.meta.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == vq.compute_ir_sha256(json.loads(ir_raw))
