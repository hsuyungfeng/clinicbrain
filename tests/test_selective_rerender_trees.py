"""Phase 11 T6: 醫美療程樹選擇性重算流水線單元測試（全 mock/fixture，不實際算繪與不碰正式 DB）。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import openpyxl

from scripts.selective_rerender_trees import (
    build_rerender_worklist,
    generate_rerender_report,
    prepare_temp_db,
    regenerate_scene0_in_temp_db,
)


def _create_mock_db(db_path: Path) -> None:
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE page_index_trees (id INTEGER PRIMARY KEY, doc_id TEXT, clinic_id TEXT, title TEXT, "
        "pre_op TEXT, procedure TEXT, post_op_short TEXT, maintenance TEXT, review_status TEXT, content_version INTEGER)"
    )
    conn.execute(
        "CREATE TABLE visual_assets (id INTEGER PRIMARY KEY, clinic_id TEXT, topic_key TEXT, title TEXT, "
        "ir_json TEXT, template_override TEXT, edu_json TEXT)"
    )
    conn.execute(
        "INSERT INTO page_index_trees VALUES (1, 'hifu-lifting', '3503190424', '音波拉提', "
        "'術前清潔', '聚焦超音波', '冰敷保濕', '防曬', 'approved', 1)"
    )
    ir = {
        "topic_key": "tree-hifu-lifting",
        "title": "音波拉提原理圖解",
        "keywords": ["音波"],
        "scenes": [
            {"blueprint": "skin_energy", "title": "能量層", "caption": "舊的錯誤藍圖" * 3, "labels": ["表皮"], "params": {}, "duration_sec": 8},
            {"blueprint": "contrast", "title": "比較", "caption": "保留的第二幕" * 3, "labels": ["術前"], "params": {}, "duration_sec": 8},
            {"blueprint": "timeline", "title": "時程", "caption": "保留的第三幕" * 3, "labels": ["一週"], "params": {}, "duration_sec": 8},
        ],
    }
    conn.execute(
        "INSERT INTO visual_assets VALUES (1, '3503190424', 'tree-hifu-lifting', '音波拉提', ?, NULL, ?)",
        (json.dumps(ir, ensure_ascii=False), json.dumps({"summary": "keep_me"})),
    )
    conn.commit()
    conn.close()


def _create_mock_xlsx(xlsx_path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "標註"
    ws.append(["tree_id", "doc_id", "title", "source_text", "physician_blueprint", "evidence_span", "physician_notes"])
    ws.append([1, "hifu-lifting", "音波拉提", "text", "process_diagram", "span", ""])
    wb.save(str(xlsx_path))


def test_build_worklist_and_temp_db_isolation(tmp_path):
    prod_db = tmp_path / "clinic.db"
    _create_mock_db(prod_db)
    xlsx = tmp_path / "labels.xlsx"
    _create_mock_xlsx(xlsx)
    tb49 = tmp_path / "tb49.json"
    tb49.write_text(json.dumps([{"doc_id": "hifu-lifting", "blueprint": "process_diagram"}]), encoding="utf-8")

    vdir = tmp_path / "videos"
    vdir.mkdir()
    (vdir / "tree-hifu-lifting_landscape.mp4").write_bytes(b"live_bytes")

    wl_path = tmp_path / "_rerender_worklist.json"
    wl = build_rerender_worklist(
        prod_db_path=prod_db,
        xlsx_path=xlsx,
        tb49_path=tb49,
        video_dir=vdir,
        out_path=wl_path,
    )
    assert wl["mismatch_count"] == 1
    assert wl["items"][0]["topic_key"] == "tree-hifu-lifting"
    assert wl["items"][0]["current_blueprint"] == "skin_energy"
    assert wl["items"][0]["correct_blueprint"] == "process_diagram"
    assert wl["items"][0]["has_video"] is True

    # 臨時 DB 複本不改動正式 DB
    tmp_db = tmp_path / "tmp_clinic.db"
    prepare_temp_db(prod_db, tmp_db)
    assert tmp_db.exists()


def test_regenerate_scene0_preserves_other_scenes_and_edu(tmp_path, monkeypatch):
    prod_db = tmp_path / "clinic.db"
    _create_mock_db(prod_db)
    tmp_db = tmp_path / "tmp_clinic.db"
    prepare_temp_db(prod_db, tmp_db)

    def fake_autodraft(conn, tree_id, llm_call=None, db_path=None, commit=False):
        return {
            "status": "ok",
            "ir": {
                "scenes": [
                    {"blueprint": "process_diagram", "title": "新步驟", "caption": "新的正確藍圖說明文字" * 2, "labels": ["步驟一"], "params": {}, "duration_sec": 8},
                    {"blueprint": "contrast", "title": "覆寫失敗測試", "caption": "不該出現", "labels": [], "params": {}, "duration_sec": 8},
                ]
            },
        }

    monkeypatch.setattr("scripts.selective_rerender_trees.autodraft_from_tree", fake_autodraft)

    t_conn = sqlite3.connect(str(tmp_db))
    res = regenerate_scene0_in_temp_db(
        t_conn,
        {"topic_key": "tree-hifu-lifting", "doc_id": "hifu-lifting", "tree_id": 1, "correct_blueprint": "process_diagram"},
        tmp_db_path=tmp_db,
    )
    assert res["ok"] is True
    row = t_conn.execute("SELECT ir_json, edu_json FROM visual_assets WHERE topic_key = 'tree-hifu-lifting'").fetchone()
    t_conn.close()

    updated_ir = json.loads(row[0])
    assert updated_ir["scenes"][0]["blueprint"] == "process_diagram"
    assert updated_ir["scenes"][0]["title"] == "新步驟"
    assert updated_ir["scenes"][1]["title"] == "比較"
    assert updated_ir["scenes"][2]["title"] == "時程"
    assert json.loads(row[1])["summary"] == "keep_me"

    # 正式 DB 完全未被改寫
    p_conn = sqlite3.connect(f"file:{prod_db}?mode=ro", uri=True)
    p_ir = json.loads(p_conn.execute("SELECT ir_json FROM visual_assets WHERE topic_key = 'tree-hifu-lifting'").fetchone()[0])
    p_conn.close()
    assert p_ir["scenes"][0]["blueprint"] == "skin_energy"


def test_report_staging_does_not_touch_live_videos(tmp_path):
    live_dir = tmp_path / "videos"
    staging_dir = live_dir / "_restaged"
    live_dir.mkdir()
    staging_dir.mkdir()
    live_file = live_dir / "tree-hifu-lifting_landscape.mp4"
    live_file.write_bytes(b"original_live")

    rep_path = tmp_path / "11-RERENDER-REPORT.md"
    generate_rerender_report(
        [{
            "topic_key": "tree-hifu-lifting",
            "current_blueprint": "skin_energy",
            "correct_blueprint": "process_diagram",
            "render_ok": True,
            "quality_ok": True,
            "elapsed_sec": 12.5,
            "quality": {"duration_sec": 24.0, "frames": 576},
            "staged_file": str(staging_dir / "tree-hifu-lifting_landscape.mp4"),
        }],
        report_path=rep_path,
        staging_dir=staging_dir,
        live_dir=live_dir,
    )
    txt = rep_path.read_text(encoding="utf-8")
    assert "tree-hifu-lifting" in txt
    assert "cp data/videos/_restaged/tree-hifu-lifting_landscape.mp4" in txt
    assert live_file.read_bytes() == b"original_live"
