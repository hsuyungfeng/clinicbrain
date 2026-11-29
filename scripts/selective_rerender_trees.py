#!/usr/bin/env python3
"""Phase 11: 醫美療程樹 (tree-*) 藍圖不符選擇性重算流水線。

嚴格遵守唯讀紅線：
- 正式 clinic.db 全程以 ?mode=ro 開啟，絕不寫入。
- 所有 IR scenes[0] 重生皆在臨時 DB 複本中執行，且保留 scenes[1..n] 與 edu_json。
- 所有 MP4 影片皆輸出至 data/videos/_restaged/，絕不覆蓋 data/videos/ 線上影片。
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
from typing import Any, Callable, Dict, List, Optional

import openpyxl

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.visual.autodraft import _default_visual_llm, autodraft_from_tree
from src.visual.video_queue import DEFAULT_VIDEO_DIR, render_asset_to_video

DEFAULT_PROD_DB = PROJECT_ROOT / "clinic.db"
DEFAULT_XLSX_PATH = (
    PROJECT_ROOT
    / ".planning"
    / "phases"
    / "57-visual-blueprint-classification-narration-ab"
    / "golden"
    / "physician_labeling_sheet.xlsx"
)
DEFAULT_TB49_PATH = PROJECT_ROOT / "data" / "visual" / "golden" / "tree_blueprints_49.json"
DEFAULT_WORKLIST_PATH = PROJECT_ROOT / "data" / "visual" / "_rerender_worklist.json"
DEFAULT_STAGING_DIR = DEFAULT_VIDEO_DIR / "_restaged"
DEFAULT_REPORT_PATH = (
    PROJECT_ROOT.parent / ".planning" / "phases" / "11-nhi400-selective-rerender" / "11-RERENDER-REPORT.md"
)


def load_physician_labels(
    xlsx_path: Path | str = DEFAULT_XLSX_PATH,
    tb49_path: Path | str = DEFAULT_TB49_PATH,
) -> Dict[str, Dict[str, str]]:
    """讀取醫師標註 xlsx（標註表）並併入 tree_blueprints_49.json（xlsx 優先）。"""
    labels: Dict[str, Dict[str, str]] = {}

    tb_file = Path(tb49_path)
    if tb_file.exists():
        tb_data = json.loads(tb_file.read_text(encoding="utf-8"))
        for item in tb_data:
            doc_id = str(item.get("doc_id") or "").strip()
            bp = str(item.get("blueprint") or "").strip()
            if doc_id and bp:
                labels[f"tree-{doc_id}"] = {
                    "doc_id": doc_id,
                    "correct_blueprint": bp,
                    "label_source": "tree_blueprints_49",
                }

    wb = openpyxl.load_workbook(str(xlsx_path), read_only=True)
    ws = wb["標註"] if "標註" in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if rows:
        hdr = [str(c or "").strip() for c in rows[0]]
        doc_idx = hdr.index("doc_id")
        bp_idx = hdr.index("physician_blueprint")
        for r in rows[1:]:
            doc_id = str(r[doc_idx] or "").strip()
            bp = str(r[bp_idx] or "").strip()
            if doc_id and bp:
                labels[f"tree-{doc_id}"] = {
                    "doc_id": doc_id,
                    "correct_blueprint": bp,
                    "label_source": "physician_labeling_sheet.xlsx",
                }
    return labels


def build_rerender_worklist(
    *,
    prod_db_path: Path | str = DEFAULT_PROD_DB,
    xlsx_path: Path | str = DEFAULT_XLSX_PATH,
    tb49_path: Path | str = DEFAULT_TB49_PATH,
    video_dir: Path | str = DEFAULT_VIDEO_DIR,
    out_path: Path | str = DEFAULT_WORKLIST_PATH,
) -> Dict[str, Any]:
    """T1: 唯讀比對正式 clinic.db visual_assets.ir_json.scenes[0].blueprint，輸出重算清單。"""
    labels = load_physician_labels(xlsx_path=xlsx_path, tb49_path=tb49_path)
    db_file = Path(prod_db_path)
    v_dir = Path(video_dir)

    conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
    try:
        va_rows = conn.execute(
            "SELECT topic_key, clinic_id, title, ir_json FROM visual_assets"
        ).fetchall()
        tree_rows = conn.execute(
            "SELECT id, doc_id, clinic_id FROM page_index_trees"
        ).fetchall()
    finally:
        conn.close()

    tree_id_by_doc: Dict[str, int] = {
        str(doc_id): int(tid) for tid, doc_id, _cid in tree_rows if doc_id
    }

    items: List[Dict[str, Any]] = []
    matched_count = 0
    for tk, clinic_id, title, ir_raw in va_rows:
        if tk not in labels:
            continue
        matched_count += 1
        try:
            ir = json.loads(ir_raw) if ir_raw else {}
        except Exception:
            ir = {}
        scenes = ir.get("scenes") or []
        cur_bp = scenes[0].get("blueprint") if scenes and isinstance(scenes[0], dict) else None
        lbl = labels[tk]
        correct_bp = lbl["correct_blueprint"]
        if cur_bp and cur_bp != correct_bp:
            mp4_file = v_dir / f"{tk}_landscape.mp4"
            items.append({
                "topic_key": tk,
                "doc_id": lbl["doc_id"],
                "tree_id": tree_id_by_doc.get(lbl["doc_id"]),
                "clinic_id": clinic_id,
                "title": title,
                "current_blueprint": cur_bp,
                "correct_blueprint": correct_bp,
                "label_source": lbl["label_source"],
                "has_video": mp4_file.is_file(),
            })

    items.sort(key=lambda x: x["topic_key"])

    bp_dist: Dict[str, int] = {}
    for it in items:
        pair = f"{it['current_blueprint']} -> {it['correct_blueprint']}"
        bp_dist[pair] = bp_dist.get(pair, 0) + 1

    payload = {
        "generated_at": datetime.now().isoformat(),
        "total_labeled_matched_in_db": matched_count,
        "mismatch_count": len(items),
        "transition_distribution": bp_dist,
        "items": items,
    }
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def prepare_temp_db(prod_db_path: Path | str, tmp_db_path: Path | str) -> Path:
    """複製正式 clinic.db 至隔離臨時複本（含 WAL 合併安全複製）。"""
    src = Path(prod_db_path)
    dst = Path(tmp_db_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    # 使用 sqlite3 backup API 確保若正式庫有 WAL 也能完整唯讀快照
    src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return dst


def regenerate_scene0_in_temp_db(
    tmp_conn: sqlite3.Connection,
    item: Dict[str, Any],
    *,
    tmp_db_path: Path | str,
    llm_call: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """T2: 在臨時 DB 複本中以 correct_blueprint 重生 scenes[0]，完整保留 scenes[1..n] 與 edu_json。"""
    tk = item["topic_key"]
    correct_bp = item["correct_blueprint"]
    tree_id = item.get("tree_id")
    if not tree_id:
        row = tmp_conn.execute(
            "SELECT id FROM page_index_trees WHERE doc_id = ?", (item["doc_id"],)
        ).fetchone()
        if not row:
            return {"ok": False, "topic_key": tk, "error": "tree_not_found"}
        tree_id = int(row[0])

    row = tmp_conn.execute(
        "SELECT ir_json FROM visual_assets WHERE topic_key = ?", (tk,)
    ).fetchone()
    if not row:
        return {"ok": False, "topic_key": tk, "error": "visual_asset_not_found"}

    orig_ir = json.loads(row[0])
    orig_scenes = orig_ir.get("scenes") or []
    if not orig_scenes:
        return {"ok": False, "topic_key": tk, "error": "empty_orig_scenes"}

    # 在臨時 DB 設定 template_override，讓 autodraft_from_tree 強制採用醫師正確藍圖
    tmp_conn.execute(
        "UPDATE visual_assets SET template_override = ? WHERE topic_key = ?",
        (correct_bp, tk),
    )
    tmp_conn.commit()

    def _enforced_llm(prompt: str) -> str:
        base_caller = llm_call or _default_visual_llm
        reinforced = (
            f"{prompt}\n\n"
            f"【強制覆寫要求】：第一幕 scenes[0].blueprint 必須嚴格為 \"{correct_bp}\"，"
            "並使用該藍圖對應之合法 params 欄位，嚴禁擅自改用其他藍圖。"
        )
        return base_caller(reinforced)

    res: Dict[str, Any] = {}
    new_scenes: List[Dict[str, Any]] = []
    for _attempt in range(2):
        res = autodraft_from_tree(
            tmp_conn,
            int(tree_id),
            llm_call=_enforced_llm if llm_call is None else llm_call,
            db_path=tmp_db_path,
            commit=False,
        )
        if res.get("status") != "ok":
            continue
        new_scenes = (res.get("ir") or {}).get("scenes") or []
        if new_scenes and new_scenes[0].get("blueprint") == correct_bp:
            break

    if res.get("status") != "ok":
        return {"ok": False, "topic_key": tk, "error": f"autodraft_failed:{res.get('code', res.get('status'))}"}

    if not new_scenes or new_scenes[0].get("blueprint") != correct_bp:
        got_bp = new_scenes[0].get("blueprint") if new_scenes else None
        return {"ok": False, "topic_key": tk, "error": f"blueprint_mismatch_after_autodraft:{got_bp}!={correct_bp}"}

    # 僅替換 scenes[0]，完整保留 scenes[1..n] 與其他 IR 欄位
    updated_ir = dict(orig_ir)
    updated_ir["scenes"] = [new_scenes[0], *orig_scenes[1:]]
    tmp_conn.execute(
        "UPDATE visual_assets SET ir_json = ? WHERE topic_key = ?",
        (json.dumps(updated_ir, ensure_ascii=False), tk),
    )
    tmp_conn.commit()
    return {
        "ok": True,
        "topic_key": tk,
        "new_scene0_blueprint": updated_ir["scenes"][0]["blueprint"],
        "preserved_scene_count": len(updated_ir["scenes"]),
    }


def probe_video_quality(mp4_path: Path) -> Dict[str, Any]:
    """T5: 使用 ffprobe 檢查影片存在性、大小、frames 與 duration 合理性。"""
    if not mp4_path.is_file() or mp4_path.stat().st_size <= 0:
        return {"ok": False, "error": "missing_or_empty_mp4"}
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=nb_read_frames,duration,width,height",
            "-of",
            "json",
            str(mp4_path),
        ],
        text=True,
    )
    st = (json.loads(out).get("streams") or [{}])[0]
    dur = float(st.get("duration") or 0.0)
    frames = int(st.get("nb_read_frames") or 0)
    ok = dur >= 5.0 and frames >= 100
    return {
        "ok": ok,
        "size_bytes": mp4_path.stat().st_size,
        "duration_sec": round(dur, 2),
        "frames": frames,
        "resolution": f"{st.get('width')}x{st.get('height')}",
    }


def generate_rerender_report(
    results: List[Dict[str, Any]],
    *,
    report_path: Path | str = DEFAULT_REPORT_PATH,
    staging_dir: Path | str = DEFAULT_STAGING_DIR,
    live_dir: Path | str = DEFAULT_VIDEO_DIR,
) -> Path:
    """T5: 產出 11-RERENDER-REPORT.md 與 swap 清單（含人工換上線指令，不自動覆蓋）。"""
    ok_items = [r for r in results if r.get("render_ok") and r.get("quality_ok")]
    fail_items = [r for r in results if not (r.get("render_ok") and r.get("quality_ok"))]

    lines = [
        "# 11-RERENDER-REPORT：醫美療程樹選擇性重算報告",
        "",
        f"- **產出時間**：{datetime.now().isoformat(timespec='seconds')}",
        f"- **暫存輸出目錄**：`{staging_dir}`（線上 `{live_dir}` **未改動**）",
        f"- **總筆數**：{len(results)} 支（成功且通過品質閘：{len(ok_items)} 支；失敗：{len(fail_items)} 支）",
        "",
        "## 1. 重算明細與 Swap 清單",
        "",
        "| `topic_key` | 原藍圖 | 正確藍圖 | 重算耗時(s) | 時長(s) / Frames | 品質閘 | 暫存檔 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in results:
        q = r.get("quality") or {}
        status = "✅ PASS" if (r.get("render_ok") and r.get("quality_ok")) else f"❌ FAIL ({r.get('error', 'quality')})"
        dur_f = f"{q.get('duration_sec', '-')}s / {q.get('frames', '-')}" if q else "-"
        lines.append(
            f"| `{r['topic_key']}` | `{r['current_blueprint']}` | `{r['correct_blueprint']}` | {r.get('elapsed_sec', '-')} | {dur_f} | {status} | `{r.get('staged_file', '-')}` |"
        )

    if fail_items:
        lines.extend(["", "## 2. 失敗項目清單", ""])
        for f in fail_items:
            lines.append(f"- `{f['topic_key']}`：{f.get('error')}")

    lines.extend([
        "",
        "## 3. 人工核准後「換上線」步驟（尚未執行）",
        "",
        "請人工審核 `_restaged/` 影片內容無誤後，執行以下備份並替換線上檔案：",
        "",
        "```bash",
        "mkdir -p data/videos/_backup_pre_phase11",
    ])
    for r in ok_items:
        fname = f"{r['topic_key']}_landscape.mp4"
        lines.append(f"cp -n data/videos/{fname} data/videos/_backup_pre_phase11/{fname} 2>/dev/null || true")
        lines.append(f"cp data/videos/_restaged/{fname} data/videos/{fname}")
    lines.extend(["```", ""])

    r_file = Path(report_path)
    r_file.parent.mkdir(parents=True, exist_ok=True)
    r_file.write_text("\n".join(lines), encoding="utf-8")
    return r_file
